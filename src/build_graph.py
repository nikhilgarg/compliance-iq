# This file contains the logic to build the compliance graph for the application.
# It defines the nodes and edges representing compliance rules and their dependencies.
# The graph is used to evaluate compliance status and enforce rules within the application.
# The graph will have Regulation, Requirements and Policy Document as nodes
# Regulation will point to Requirements and Requirements will point to Policy Documents

# import from networkx to build the graph
import networkx as nx
import json
import matplotlib.pyplot as plt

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
            compliance_graph.add_node(requirement_id, score=WEIGHTS[status], status=status, type="requirement")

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

if __name__ == "__main__":
    compliance_graph = build_graph()
    print("Nodes in the compliance graph:")
    print(compliance_graph.nodes(data=True))
    print("\nEdges in the compliance graph:")
    print(compliance_graph.edges())
    print("\nCompliance graph visualization:")
    nx.draw(compliance_graph, with_labels=True, node_size=2000, node_color="lightblue", font_size=10)
    plt.show()