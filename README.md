# Compliance IQ

**GenAI regulatory compliance analysis for insurance companies.**

Compliance IQ reads an insurer's internal policies and checks them against IRDAI and MAS regulations. It extracts every obligation from the regulations, decides whether the company's policies meet each one, scores compliance by regulation and category, and drafts prioritised policy changes to close the gaps, with every decision traceable to a source page and every LLM call traced in Langfuse.

Built as the capstone project for the Interview Kickstart AI programme.

![Overview](docs/screenshots/overview.png)

---

## What it does

| Step | Script | What happens |
|---|---|---|
| 1. Ingest | `ingest.py` | Reads regulation and policy documents (PDF with pdfplumber, Word with python-docx), page by page |
| 2. Embed | `embed.py` | Splits pages into chunks and stores OpenAI embeddings in ChromaDB, in separate `regulations` and `policies` collections |
| 3. Extract requirements | `extract_requirements.py` | GPT-4o turns each regulation chunk into a checklist of obligations, each with a category, a mandatory flag and its source page |
| 4. Detect gaps | `detect_gaps.py` | For each requirement, retrieves the closest policy chunks and has GPT-4o judge it **covered**, **partial** or **gap**, with a quoted piece of evidence and its reasoning |
| 5. Graph and score | `build_graph.py` | Builds a NetworkX knowledge graph (regulation → requirement → policy) and calculates compliance scores overall, by category and by regulation |
| 6. Remediate | `remediate.py` | For each gap or partial, GPT-4o chooses the policy to update and drafts the clause to add; priority is set by a rule in code |
| Dashboard | `app.py` | Gradio dashboard for scores, findings, remediations and the graph |

```mermaid
flowchart LR
    A[Regulations<br/>14 PDFs] --> B[Ingest]
    P[Company policies<br/>8 docs] --> B
    B --> C[Chunk + embed<br/>ChromaDB]
    C --> D[Extract requirements<br/>GPT-4o]
    D --> E[Detect gaps<br/>retrieval + GPT-4o judge]
    C --> E
    E --> F[Knowledge graph<br/>+ scores<br/>NetworkX]
    E --> G[Remediation<br/>GPT-4o]
    C --> G
    F --> H[Gradio dashboard]
    G --> H
    D -. traces .-> L[(Langfuse)]
    E -. traces .-> L
    G -. traces .-> L
```

---

## Results on the sample dataset

The dataset has 22 documents, 620 pages in total: 14 regulations from IRDAI and MAS, and 8 company documents covering corporate governance, risk management and compliance, underwriting, cyber insurance, and four reinsurance agreements.

| Metric | Value |
|---|---|
| Requirements extracted | 2,957 (2,169 mandatory) |
| Covered | 114 |
| Partial | 325 |
| Gaps | 2,518 (1,853 mandatory) |
| **Overall compliance score** | **9.4%** |
| Remediations drafted | 2,843 (1,853 high, 899 medium, 91 low priority) |

Scoring: covered = 1, partial = 0.5, gap = 0, averaged and shown as a percentage.

**Reading the score.** A score this low is mostly a finding about scope, not a verdict on the company:

- Several regulations cover areas that no company document in the dataset addresses at all, so almost all of their requirements are gaps. There is no grievance redressal or investment policy, so the three grievance redressal regulations score 0–1.4% and *Insurer Investments and Financial Management* scores 0%.
- The gap detector is told to be strict: a policy has to actually commit to what the requirement asks, not just mention the topic.
- Overlapping chunks produce near-duplicate requirements, which repeat the same gaps. De-duplication is on the roadmap.

The strongest areas are data privacy (50%), compliance (25%), risk management (16%) and cyber security (15.5%). The best-covered regulations are *Audit Control for Insurance Companies* (26.1%) and *MAS Risk Management Guidelines* (23%).

---

## Dashboard

| Findings | Remediations |
|---|---|
| ![Findings](docs/screenshots/findings.png) | ![Remediations](docs/screenshots/remediations.png) |

| Knowledge graph | Langfuse tracing |
|---|---|
| ![Knowledge graph](docs/screenshots/knowledge-graph.png) | ![Langfuse](docs/screenshots/langfuse.png) |

- **Overview:** overall score, status counts, and scores by category and regulation
- **Findings:** every requirement with its status, matched policy, evidence and reasoning; filter by regulation, category, status and mandatory only
- **Remediations:** drafted clauses with target policy and rationale, sorted by priority
- **Knowledge graph:** one regulation at a time, with requirements coloured by status and linked to the policies that cover them

---

## Getting started

### Prerequisites

- Python 3.12
- An OpenAI API key
- A Langfuse account (the free tier is enough) for tracing

### Setup

```bash
git clone https://github.com/nikhilgarg/compliance-iq.git
cd compliance-iq
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill in your keys
```

`.env` needs:

```
OPENAI_API_KEY=...
LANGFUSE_PUBLIC_KEY=...
LANGFUSE_SECRET_KEY=...
LANGFUSE_HOST=https://cloud.langfuse.com
```

Put the documents in:

```
data/regulations/    # regulation PDFs / Word files
data/policies/       # company policy PDFs / Word files
```

The `data/` folder is git-ignored. The dataset is provided by the course and is not included in this repo.

### Run

```bash
# Check the setup (OpenAI + Langfuse connections)
python src/test_setup.py

# Cheap end-to-end test: only 3 items in each AI step
python src/pipeline.py --limit 3

# Full run
python src/pipeline.py

# Resume from a step after a failure (e.g. step 5)
python src/pipeline.py --from-step 5

# Launch the dashboard
python src/app.py                  # opens on http://127.0.0.1:7860
```

A full run makes one GPT-4o call per regulation chunk, per requirement and per gap, so it takes several hours on this dataset. On macOS, `caffeinate -i python src/pipeline.py` keeps the machine awake.

---

## Project structure

```
compliance-iq/
├── src/
│   ├── ingest.py                # PDF + Word → pages.json
│   ├── embed.py                 # chunks + embeddings → ChromaDB
│   ├── extract_requirements.py  # regulations → requirements.json
│   ├── detect_gaps.py           # requirements + policies → assessments.json
│   ├── build_graph.py           # graph.json + scores.json
│   ├── remediate.py             # gaps → remediations.json
│   ├── pipeline.py              # runs steps 1–6 in order
│   ├── app.py                   # Gradio dashboard
│   └── test_setup.py            # connection check
├── docs/screenshots/
├── data/                        # git-ignored: documents and outputs
├── chroma_db/                   # git-ignored: vector store
├── requirements.txt
└── .env.example
```

---

## Design decisions

- **A workflow, not autonomous agents.** Each LLM step follows a fixed path written in code. For compliance work that is deliberate: it is predictable, reproducible, cheaper and easier to audit than agents choosing their own actions. Agentic behaviour is planned only for the step that would benefit (see the roadmap).
- **Structured outputs everywhere.** Every LLM call returns a Pydantic model, such as a `Literal["covered", "partial", "gap"]` status, so downstream code never parses free text.
- **Retrieve, then judge.** Vector search always returns *something*, even when nothing truly covers a requirement, so similarity alone can't detect a gap. An LLM judge reviews the retrieved excerpts against strict criteria.
- **Business rules in code, not in prompts.** Remediation priority (a mandatory gap is high, and so on) is a plain Python function: deterministic and testable.
- **Traceable decisions.** Every requirement keeps its source file and page, and every assessment quotes its evidence, so any finding can be checked against the original documents.
- **Observability.** Every LLM call is traced in Langfuse with its prompt, output, tokens and cost.
- **Embedded vector store.** ChromaDB runs in-process with no exposed server. This also means its server-side CVEs aren't reachable in this setup; the Dependabot alerts were triaged and documented on that basis.

---

## Limitations and roadmap

**Known limitations**

- Chunks never cross page boundaries, so a clause that runs onto the next page is split.
- Near-duplicate requirements from overlapping chunks inflate the gap counts and run time.
- Requirement categories are free text, so the model created 23 categories, including near-duplicates such as *investment* and *investments*.
- The remediation target policy is also free text. In 264 of the 2,843 remediations (about 9%), the model named a policy that doesn't exist, such as an "Investment Policy Document". That's usually a fair suggestion to create a new policy where none fits, but it isn't marked as one.
- LLM calls run one at a time; gap detection alone took about 2 hours.

**Planned enhancements**

- [ ] Agentic gap detector: tools to search policies with its own queries, read full pages and query the graph
- [ ] GraphRAG: graph-aware gap detection, and Q&A over the compliance graph in the dashboard
- [ ] De-duplicate requirements before gap detection
- [ ] Fixed category list (`Literal`) in requirement extraction
- [ ] Constrain the remediation target to the real policy files, plus an explicit "new policy needed" option
- [ ] Parallel LLM calls (`chain.batch` with `max_concurrency`)
- [ ] Save progress and resume for gap detection and remediation
- [ ] Weight mandatory requirements more heavily in scoring
- [ ] Cross-page chunking
- [ ] Deployment on AWS

---

## Tech stack

Python · LangChain · OpenAI GPT-4o and `text-embedding-3-small` · ChromaDB · NetworkX · pdfplumber · python-docx · pandas · Gradio · Langfuse

## How this was built

I designed the architecture and pipeline, and wrote the core Python (graph building, scoring, the orchestrator, remediation scaffolding and the dashboard data layer) myself. I used AI coding assistants to speed up parts of the implementation and to review my code, and I reviewed and tested every component. Development followed a branch-per-feature workflow with pull requests, CodeQL and Dependabot.
