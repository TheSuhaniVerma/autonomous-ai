cat > README.md <<'EOF'
# Autonomous AI Product & Engineering Agent

An AI-powered product and engineering assistant that understands user requests, gathers missing requirements, classifies issues, generates Product Requirement Documents (PRDs), investigates bugs in a controlled sandbox, and supports human decision-making.

## 1. Project Overview

The system uses a conversational AI workflow to manage product and engineering requests.

It supports:
- Natural-language issue intake.
- Intelligent issue classification.
- Contextual requirement gathering.
- Bug investigation and test simulation.
- PRD generation.
- Human PRD review.
- Stakeholder conflict detection and resolution.
- Historical issue search.
- Issue lifecycle management.
- Persistent conversation state and audit history.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Local LLM | Ollama – Qwen3 1.7B |
| Agent orchestration | LangGraph |
| Backend | FastAPI |
| Frontend | Streamlit |
| Database | SQLite |
| ORM | SQLAlchemy |
| Data validation | Pydantic |
| Testing | Pytest |
| Checkpoint persistence | LangGraph SQLite Checkpointer |

## 3. Architecture

The application follows a modular architecture:

1. Streamlit frontend collects user requests.
2. FastAPI handles API requests and database operations.
3. The classification service identifies the request category.
4. LangGraph manages the agent workflow.
5. Requirement gathering identifies missing information.
6. The workflow routes requests according to completeness and category.
7. Product requests proceed to PRD generation.
8. Bug requests proceed to controlled bug investigation.
9. Human decisions are recorded in the audit history.

Conversation state is persisted using LangGraph checkpoints.

## 4. Issue Categories

The system supports:

- Bug
- New feature
- Enhancement
- Configuration / operational issue
- Duplicate
- Unclassified

Classification can be reassessed using the issue's conversation history.

## 5. Key Features

### Requirement Gathering
- Extracts information from conversations.
- Identifies missing requirements.
- Separates blocking and optional information.
- Asks contextual follow-up questions.
- Preserves conversation history.

### Bug Investigation
- Demonstrates investigation using a collection dashboard sandbox.
- Compares expected and actual results.
- Identifies an aggregation error.
- Simulates a candidate fix.
- Runs validation tests.
- Supports simulated test failure.
- Does not modify production systems.

### Product Requirements
- Generates structured PRDs.
- Captures business problems and target users.
- Defines functional and non-functional requirements.
- Includes acceptance criteria, success metrics, assumptions and open questions.
- Supports human review and approval.

### Stakeholder Conflict Management
- Detects conflicting collection-dashboard requirements.
- Preserves both conflicting values.
- Requests human clarification.
- Records the selected requirement.
- Updates persistent agent state.
- Records the decision in the audit history.

Note: The current conflict detector includes a targeted rule-based implementation for the collection-dashboard scenario. It is not a general-purpose contradiction detection engine.

### Knowledge and Issue Management
- Searches historical issues using keyword matching.
- Retrieves related audit history.
- Supports issue resolution and reopening.
- Records important workflow actions.

### Audit and Persistence
- Stores issues and messages in SQLite.
- Persists agent conversations through LangGraph checkpoints.
- Records human decisions and workflow events.

## 6. Project Structure

```text
autonomous-ai-agent/
├── backend/
│   ├── agent/
│   │   ├── graph.py
│   │   ├── nodes.py
│   │   ├── routing.py
│   │   └── state.py
│   ├── api/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   ├── database.py
│   └── main.py
├── frontend/
│   └── app.py
├── tests/
├── data/
├── docs/
│   ├── architecture.md
│   └── decision-log.md
├── evaluation/
│   └── evaluation.md
├── screenshots/
├── requirements.txt
├── .env.example
└── README.md
