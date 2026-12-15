import argparse
import json
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langfuse import get_client
from langfuse.langchain import CallbackHandler
from pydantic import BaseModel, Field

load_dotenv()

OUTPUT_FILE = Path("data/processed/requirements.json")


class Requirement(BaseModel):
    text: str = Field(description="The obligation restated as one clear sentence")
    category: str = Field(description="One of: governance, risk management, "
                          "cyber security, reinsurance, reporting, other")
    mandatory: bool = Field(description="True if the text says must or shall")


class RequirementList(BaseModel):
    requirements: list[Requirement]


PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are a regulatory compliance analyst. Extract every obligation that a "
     "regulated insurance company must meet from the regulation text. Ignore "
     "definitions, background and examples. Return an empty list if there are none."),
    ("human", "Regulation: {file_name}, page {page}\n\n{text}"),
])


def main(limit: int | None):
    store = Chroma(
        collection_name="regulations",
        embedding_function=OpenAIEmbeddings(model="text-embedding-3-small"),
        persist_directory="chroma_db",
    )
    data = store.get(include=["documents", "metadatas"])
    chunks = list(zip(data["documents"], data["metadatas"]))
    if limit:
        chunks = chunks[:limit]

    llm = ChatOpenAI(model="gpt-4o", temperature=0)
    chain = PROMPT | llm.with_structured_output(RequirementList)
    handler = CallbackHandler()

    results = []
    for i, (text, meta) in enumerate(chunks, start=1):
        output = chain.invoke(
            {"file_name": meta["file_name"], "page": meta["page"], "text": text},
            config={"callbacks": [handler], "run_name": "extract_requirements"},
        )
        for req in output.requirements:
            results.append({
                "id": f"REQ-{len(results) + 1:04d}",
                **req.model_dump(),
                "source_file": meta["file_name"],
                "page": meta["page"],
            })
        print(f"{i}/{len(chunks)} | {meta['file_name'][:40]} p.{meta['page']} | "
              f"{len(output.requirements)} found")

    OUTPUT_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"\nSaved {len(results)} requirements to {OUTPUT_FILE}")
    get_client().flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="Only process the first N chunks")
    main(parser.parse_args().limit)


# Command to run the code with limit of 5
# python src/extract_requirements.py --limit 5