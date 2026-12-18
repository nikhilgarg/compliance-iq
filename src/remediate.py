import json
import argparse
from collections import Counter

def priority(status, mandatory):
    if status == "gap" and mandatory:
        return "high"
    elif status == "gap" or mandatory:
        return "medium"
    else:
        return "low"

def main(limit):
    
    requirements = {}
    with open("data/processed/requirements.json") as f:
        requirements = json.load(f)
        requirements = {req["id"]: req for req in requirements} # Re-key the dictionary by requirement id

    to_fix = [] # Load assessment data from JSON file into a list, keep with status as gap or partial
    with open("data/processed/assessments.json") as f:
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

if __name__ == "__main__":
    # Need to check limit
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="Limit the number of items to process")
    args = parser.parse_args()
    main(args.limit)
