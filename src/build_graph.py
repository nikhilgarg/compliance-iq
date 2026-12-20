# This file contains the logic to build the compliance graph for the application.
# It defines the nodes and edges representing compliance rules and their dependencies.
# The graph is used to evaluate compliance status and enforce rules within the application.
# The graph will have Regulation, Requirements and Policy Document as nodes
# Regulation will point to Requirements and Requirements will point to Policy Documents

# import from networkx to build the graph
import argparse

import networkx as nx
import json
import matplotlib.pyplot as plt
from collections import defaultdict
from networkx.readwrite import json_graph

WEIGHTS = {"covered": 1, "partial": 0.5, "gap": 0}


def build_graph():
    # create a directed graph
    compliance_graph = nx.DiGraph()

    # load data/processed/assessments.json
    with open("data/processed/assessments.json") as f: 
        assessments = json.load(f)

    with open("data/processed/requirements.json") as f_req:
        requirements = {r["id"]: r for r in json.load(f_req)}

    # Every node has requirement_id so that will be the label of the node. That node has the status covered, partial, gap. covered will have score 1, partial 0.5 and gap will not have any relation.
    # Node will have relation with the policy document which is with the key policy_file.
    for assessment in assessments:
        requirement_id = assessment.get("requirement_id")
        status = assessment.get("status")
        if status in WEIGHTS:
            req = requirements[requirement_id]
            compliance_graph.add_node(
                requirement_id,
                score=WEIGHTS[status],
                status=status,
                type="requirement",
                category=req["category"],
                mandatory=req["mandatory"],
            )
        policy_file = assessment.get("policy_file")
        if status!="gap" and policy_file:
            # NetworkX will not create duplicate nodes, so this is implicitly handled by add_node
            compliance_graph.add_node(policy_file, type="policy")
            compliance_graph.add_edge(requirement_id, policy_file)

        # If there is a regulation associated with this requirement, add an edge from the regulation to the requirement
        # requirements.json has all the requirements and their associated regulations. In it's structure id is requirement_id and source_file is regulation.
        regulation_id = requirements[requirement_id]["source_file"]
        if regulation_id:
            compliance_graph.add_node(regulation_id, type="regulation")
            compliance_graph.add_edge(regulation_id, requirement_id)
    return compliance_graph

def average(scores):
    if not scores:
        return 0
    return round(100 * sum(scores) / len(scores), 1)

def compute_score(compliance_graph):
    all_scores = []
    for node, data in compliance_graph.nodes(data=True):
        if data.get("type") == "requirement":
            all_scores.append(data.get("score", 0))
    overall = average(all_scores)

    categories = defaultdict(list)
    for node, data in compliance_graph.nodes(data=True):
        if data.get("type") == "requirement":
            category = data.get("category")
            categories[category].append(data.get("score", 0))
    by_category = {cat: average(scores) for cat, scores in categories.items()}

    regulations = defaultdict(list)
    for node, data in compliance_graph.nodes(data=True):
        if data.get("type") == "requirement":
            for pred in compliance_graph.predecessors(node):
                if compliance_graph.nodes[pred].get("type") == "regulation":
                    regulations[pred].append(data.get("score", 0))
    by_regulation = {reg: average(scores) for reg, scores in regulations.items()}
    return {
        "overall": overall,
        "by_category": by_category,
        "by_regulation": by_regulation
    }

def main():
    compliance_graph = build_graph()
    # print("Nodes in the compliance graph:")
    # print(compliance_graph.nodes(data=True))
    # print("\nEdges in the compliance graph:")
    # print(compliance_graph.edges())
    # print("\nCompliance graph visualization:")
    # nx.draw(compliance_graph, with_labels=True, node_size=2000, node_color="lightblue", font_size=10)

    scores = compute_score(compliance_graph)
    print(f"\nTotal overall score: {scores['overall']}")
    print(f"Score by category: {scores['by_category']}")
    print(f"Score by regulation: {scores['by_regulation']}")

    # Show how many gaps and then how many mandatory requirements from those gaps are there
    gaps = [n for n, d in compliance_graph.nodes(data=True) if d.get("type") == "requirement" and d.get("status") == "gap"]
    mandatory = [n for n in gaps if compliance_graph.nodes[n].get("mandatory")]

    with open("data/processed/scores.json", "w") as f:
        json.dump(scores, f, indent=2)
    with open("data/processed/graph.json", "w") as f:
        json.dump(json_graph.node_link_data(compliance_graph, edges="links"), f, indent=2)

    print(f"Number of gaps: {len(gaps)}")
    print(f"Number of mandatory requirements from gaps: {len(mandatory)}") 
    # plt.show()
if __name__ == "__main__":
    main()
