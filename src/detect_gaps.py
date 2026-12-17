import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langfuse import get_client
from langfuse.langchain import CallbackHandler
from pydantic import BaseModel, Field

load_dotenv()

REQUIREMENTS_FILE = Path("data/processed/requirements.json")
OUTPUT_FILE = Path("data/processed/assessments.json")
TOP_K = 4


class Assessment(BaseModel):
    status: Literal["covered", "partial", "gap"] = Field(
        description="covered: the policy fully meets the requirement; "
                    "partial: it addresses it but misses something (e.g. a timeline); "
                    "gap: no excerpt addresses it")
    policy_file: str | None = Field(description="File of the best matching excerpt, or null for a gap")
    policy_page: int | None = Field(description="Page of the best matching excerpt, or null for a gap")
    evidence: str = Field(description="Short quote from the policy that supports the decision, or empty")
    reasoning: str = Field(description="One or two sentences explaining the decision; "
                           "for partial, say what is missing")


PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are a compliance auditor. Decide whether the company's policies meet a "
     "regulatory requirement, using ONLY the policy excerpts provided. Be strict: "
     "similar topics are not enough, the policy must actually commit to what the "
     "requirement asks. If no excerpt addresses it, answer gap."),
    ("human", "Requirement ({req_id}, {category}):\n{requirement}\n\n"
              "Policy excerpts:\n{excerpts}"),
])


def format_excerpts(docs) -> str:
    return "\n\n".join(
        f"[{i}] {d.metadata['file_name']}, page {d.metadata['page']}\n{d.page_content}"
        for i, d in enumerate(docs, start=1)
    )


def main(limit: int | None):
    requirements = json.loads(REQUIREMENTS_FILE.read_text())
    if limit:
        requirements = requirements[:limit]

    policies = Chroma(
        collection_name="policies",
        embedding_function=OpenAIEmbeddings(model="text-embedding-3-small"),
        persist_directory="chroma_db",
    )
    llm = ChatOpenAI(model="gpt-4o", temperature=0)
    chain = PROMPT | llm.with_structured_output(Assessment)
    handler = CallbackHandler()
    print(f"Assessing up to {limit} requirements" if limit else "Assessing all requirements")
    results = []
    for i, req in enumerate(requirements, start=1):
        print(f"Assessing requirement {i}/{len(requirements)}: {req['id']}")
        docs = policies.similarity_search(req["text"], k=TOP_K)
        assessment = chain.invoke(
            {
                "req_id": req["id"],
                "category": req["category"],
                "requirement": req["text"],
                "excerpts": format_excerpts(docs),
            },
            config={"callbacks": [handler], "run_name": "detect_gap"},
        )
        results.append({"requirement_id": req["id"], **assessment.model_dump()})
        print(f"{i}/{len(requirements)} | {req['id']} | {assessment.status}")

    OUTPUT_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    counts = Counter(r["status"] for r in results)
    print(f"\nSaved {len(results)} assessments to {OUTPUT_FILE}")
    print(f"Covered: {counts['covered']}  Partial: {counts['partial']}  Gap: {counts['gap']}")
    get_client().flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="Only assess the first N requirements")
    main(parser.parse_args().limit)