import gradio as gr
import json
from pathlib import Path
import pandas as pd
from networkx.readwrite import json_graph
import networkx as nx
import matplotlib

matplotlib.use("Agg")  # draw charts in memory, no pop-up windows
import matplotlib.pyplot as plt

PROCESSED = Path("data/processed")
PRIORITY_ORDER = {"high":0, "medium":1, "low":2}
STATUS_COLORS = {"covered": "#1D9E75", "partial": "#EF9F27", "gap": "#E24B4A"}
MAX_GRAPH_REQUIREMENTS = 40

def load_json(file_name):
    file_path = PROCESSED / file_name
    if file_path.exists():
        with open(file_path) as f:
            return json.load(f)
    return None

def load_findings():
    requirements = load_json("requirements.json")
    assessments = load_json("assessments.json")
    if not requirements or not assessments:
        return pd.DataFrame()
    assessments_df = pd.DataFrame(assessments)
    requirements_df = pd.DataFrame(requirements)
    findings = assessments_df.merge(requirements_df, left_on="requirement_id", right_on="id")
    return findings.rename(columns={"source_file": "regulation", "text": "requirement"})

def filter_findings(regulation, category, status, mandatory_only):
    findings = load_findings()
    if findings.empty:
        return pd.DataFrame()
    if regulation != "All":
        findings = findings[findings["regulation"] == regulation]
    if category != "All":
        findings = findings[findings["category"] == category]
    if status != "All":
        findings = findings[findings["status"] == status]
    if mandatory_only:
        findings = findings[findings["mandatory"] == True]
    columns = ["requirement_id","regulation", "category", "mandatory","requirement", "status", "policy_file","policy_page","evidence", "reasoning"]
    return findings[columns]

def load_remediations():
    remediations = load_json("remediations.json")
    findings = load_findings()
    if not remediations or findings.empty:
        return pd.DataFrame()
    remediations_df = pd.DataFrame(remediations)
    return remediations_df.merge(findings[["requirement_id", "regulation","category","requirement"]], on="requirement_id")

def filter_remediations(priority, regulation):
    remediations = load_remediations()
    if remediations.empty:
        return pd.DataFrame()
    if priority != "All":
        remediations = remediations[remediations["priority"] == priority]
    if regulation != "All":
        remediations = remediations[remediations["regulation"] == regulation]
    remediations = remediations.sort_values(by="priority", key=lambda x: x.map(PRIORITY_ORDER))
    columns = ["requirement_id", "priority", "status","regulation", "requirement", "target_policy", "recommended_change",  "rationale"]
    return remediations[columns]

def overview():
    findings = load_findings()
    scores = load_json("scores.json") or {}
    if findings.empty:
        return "No results yet. Run `python src/pipeline.py` first.", None, None
    
    counts = findings["status"].value_counts()
    mandatory_gaps = len(findings[(findings["status"] == "gap") & (findings["mandatory"] == True)])

    summary_text = (
        f"## Overall compliance score: {scores.get('overall', 'n/a')}%\n\n"
        f"**{len(findings)}** requirements assessed: "
        f"**{counts.get('covered', 0)}** covered, **{counts.get('partial', 0)}** partial, "
        f"**{counts.get('gap', 0)}** gaps (**{mandatory_gaps}** mandatory)"
    )
    by_category = pd.DataFrame(sorted(scores.get("by_category", {}).items()),
                               columns=["Category", "Score %"])
    by_regulation = pd.DataFrame(sorted(scores.get("by_regulation", {}).items()),
                                 columns=["Regulation", "Score %"])
    return summary_text, by_category, by_regulation

def load_graph():
    graph = load_json("graph.json")
    return json_graph.node_link_graph(graph, edges="links") if graph else nx.DiGraph()

def draw_regulation(regulation, status):
    """Draw one regulation, its requirements and the policies that cover them."""
    graph = load_graph()
    if not regulation or regulation not in graph:
        fig, ax = plt.subplots(figsize=(8, 2))
        ax.axis("off")
        ax.text(0.5, 0.5, "Pick a regulation to draw its graph", ha="center", va="center")
        return fig

    reqs = sorted(r for r in graph.successors(regulation)
                  if status == "All" or graph.nodes[r].get("status") == status)
    total = len(reqs)
    reqs = reqs[:MAX_GRAPH_REQUIREMENTS]
    policies = sorted({p for r in reqs for p in graph.successors(r)})
    height = max(len(reqs), len(policies), 1)

    pos = {regulation: (0, -(height - 1) / 2)}
    for i, r in enumerate(reqs):
        pos[r] = (1, -i * (height - 1) / max(len(reqs) - 1, 1))
    for i, p in enumerate(policies):
        pos[p] = (2, -i * (height - 1) / max(len(policies) - 1, 1))

    sub = graph.subgraph([regulation, *reqs, *policies])
    colors, labels = [], {}
    for node in sub.nodes:
        node_type = sub.nodes[node].get("type")
        if node_type == "requirement":
            colors.append(STATUS_COLORS.get(sub.nodes[node].get("status"), "#B3B3B3"))
            labels[node] = node
        elif node_type == "policy":
            colors.append("#85B7EB")
            labels[node] = Path(node).stem[:25]
        else:
            colors.append("#AFA9EC")
            labels[node] = Path(node).stem[:25]

    fig, ax = plt.subplots(figsize=(11, max(4, height * 0.35)))
    ax.axis("off")
    nx.draw_networkx(sub, pos, ax=ax, node_color=colors, labels=labels,
                     node_size=500, font_size=7, arrows=True, edge_color="#999999")
    shown = f"showing {len(reqs)} of {total} requirements" if total > len(reqs) \
        else f"{total} requirements"
    ax.set_title(f"{Path(regulation).stem}: {shown}\n"
                 "Purple: regulation, blue: policy, green: covered, amber: partial, red: gap",
                 fontsize=9)
    return fig

def build_ui():
    """Build the Gradio dashboard and return it, without starting it."""
    gr.Markdown("# Compliance IQ\nMulti-step LLM compliance analysis "
                "of insurance policies against IRDAI and MAS regulations")

    findings = load_findings()
    regulations = ["All"] +(sorted(findings["regulation"].unique()) if not findings.empty else [])
    categories = ["All"] +(sorted(findings["category"].unique()) if not findings.empty else [])
    graph = load_graph()
    regulations_graph = sorted([n for n, d in graph.nodes(data=True) if d.get("type") == "regulation"])
    with gr.Blocks(title="Compliance IQ") as demo:
        
        # --- Layout: what appears on the page ---
        with gr.Tab("Overview"):
            summary = gr.Markdown()
            with gr.Row():
                by_category = gr.Dataframe(label="Score by Category")
                by_regulation = gr.Dataframe(label="Score by Regulation")

        with gr.Tab("Findings"):
            with gr.Row():
                f_regulation = gr.Dropdown(regulations, value="All", label="Regulation")
                f_category = gr.Dropdown(categories, value="All", label="Category")
                f_status = gr.Dropdown(["All", "covered", "partial", "gap"], value="All", label="Status")
                f_mandatory = gr.Checkbox(label="Mandatory only")
            findings_table = gr.DataFrame(wrap=True)

        with gr.Tab("Remediations"):
            with gr.Row():
                r_priority = gr.Dropdown(["All", "high", "medium", "low"], value="high", label="Priority")
                r_regulation = gr.Dropdown(regulations, value="All", label="Regulation")
            remediations_table = gr.DataFrame(wrap=True)

        with gr.Tab("Knowledge graph"):
            with gr.Row():
                g_regulation = gr.Dropdown(regulations_graph, label="Regulation")
                g_status = gr.Dropdown(["All", "covered", "partial", "gap"], value="gap", label="Status")
            graph_plot = gr.Plot()

        # --- Event handlers ---
        finding_inputs = [f_regulation, f_category, f_status, f_mandatory]
        remediation_inputs = [r_priority, r_regulation]
        graph_inputs = [g_regulation, g_status]
        
        # When the page opens, fill all three tabs
        demo.load(overview, outputs=[summary, by_category, by_regulation])
        demo.load(filter_findings, inputs=finding_inputs, outputs=findings_table)
        demo.load(filter_remediations, inputs=remediation_inputs, outputs=remediations_table)

        # When any of the finding filters change, update the findings table
        for input_component in finding_inputs:
            input_component.change(filter_findings, inputs=finding_inputs, outputs=findings_table)

        # When any of the remediation filters change, update the remediations table
        for input_component in remediation_inputs:
            input_component.change(filter_remediations, inputs=remediation_inputs, outputs=remediations_table)

        for control in graph_inputs:
            control.change(draw_regulation, inputs=graph_inputs, outputs=graph_plot)

    return demo

def main():
    demo = build_ui()
    demo.launch()

if __name__ == "__main__":
    main()