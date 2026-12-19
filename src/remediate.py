import json
import argparse
from collections import Counter
from pydantic import BaseModel, Field

from langchain_chroma import Chroma
from pydantic import BaseModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from langfuse import get_client
from langfuse.langchain import CallbackHandler
from dotenv import load_dotenv

load_dotenv()
TOP_K = 3
PROCESSED = "data/processed"
PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are a compliance consultant for an insurance company. A regulatory requirement "
     "is not fully met by the company's policies. Choose the most suitable policy to update "
     "from the excerpts, and draft a specific clause that would close the gap. Keep the "
     "clause short, concrete and in the style of a policy document. Do not invent facts "
     "about the company beyond what the requirement asks."),
    ("human", "Requirement ({req_id}, {category}):\n{requirement}\n\n"
              "Current status: {status}\nAuditor's reasoning: {reasoning}\n\n"
              "Closest policy excerpts:\n{excerpts}"),
])

class Remediation(BaseModel):
    target_policy: str = Field(description="The policy file that should be updated")
    recommended_change: str = Field(description="Draft clause to add or change in the policy, "
                                    "written as policy text the company could adopt")
    rationale: str = Field(description="One or two sentences on why this closes the gap")
    

def priority(status: str, mandatory: bool) -> str:
    if status == "gap" and mandatory:
        return "high"
    elif status == "gap" or mandatory:
        return "medium"
    else:
        return "low"

def format_excerpts(docs) -> str:
    return "\n\n".join(
        f"[{i}] {d.metadata['file_name']}, page {d.metadata['page']}\n{d.page_content}"
        for i, d in enumerate(docs, start=1)
    )

def main(limit: int | None):
    requirements = {}
    with open(f"{PROCESSED}/requirements.json") as f:
        requirements = json.load(f)
        requirements = {req["id"]: req for req in requirements} # Re-key the dictionary by requirement id

    to_fix = [] # Load assessment data from JSON file into a list, keep with status as gap or partial
    with open(f"{PROCESSED}/assessments.json") as f:
        to_fix = [item for item in json.load(f) if item["status"] in ["gap", "partial"]] # limit applied below
        if limit is not None:
            to_fix = to_fix[:limit]
    print(len(to_fix))
    # print(priority("gap", True))       # high
    # print(priority("gap", False))      # medium
    # print(priority("partial", True))   # medium
    # print(priority("partial", False))  # low

    for item in to_fix:
        req_id = item["requirement_id"]
        req = requirements[req_id]
        mandatory = req["mandatory"]
        item["priority"] = priority(item["status"], mandatory)
        print(f"{item['requirement_id']}: {item['status']} - Mandatory: {mandatory} - Priority: {item['priority']}")

    counts = Counter(item["priority"] for item in to_fix)
    print(counts)

    policies = Chroma(
        collection_name="policies",
        embedding_function=OpenAIEmbeddings(model="text-embedding-3-small"),
        persist_directory="chroma_db"
    )
    llm = ChatOpenAI(model="gpt-4o", temperature=0)
    chain = PROMPT | llm.with_structured_output(Remediation)
    handler =  CallbackHandler()
    results = []
    for i, a in enumerate(to_fix, start=1):
        req_id = a["requirement_id"]
        req = requirements[req_id]
        docs = policies.similarity_search(req["text"], k=TOP_K)
        fix = chain.invoke(
            {
                "req_id": req_id,
                "category": req["category"],
                "requirement": req["text"],
                "status": a["status"],
                "reasoning": a["reasoning"],
                "excerpts": format_excerpts(docs),
            },
            config={"callbacks": [handler], "run_name": f"remediation_{i}"}
        )

        results.append({
            "requirement_id": req["id"],
            "status": a["status"],
            "priority": priority(a["status"], req["mandatory"]),
            **fix.model_dump(),
        })
        print(f"{i}/{len(to_fix)} | {req['id']} | {a['status']} | "
              f"{results[-1]['priority']} -> {fix.target_policy}")

    with open(f"{PROCESSED}/remediations.json", "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {len(results)} remediations")
    get_client().flush()

if __name__ == "__main__":
    # Need to check limit
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="Limit the number of items to process")
    args = parser.parse_args()
    main(args.limit)
