# Autonomous AI Product & Engineering Agent

An AI-powered product and engineering assistant that accepts natural-language requests, classifies issues, gathers missing requirements, generates Product Requirement Documents (PRDs), investigates bugs in a controlled sandbox, and maintains human approval and audit workflows.

## Features

- **Intelligent Request Intake:** Accepts natural-language bug reports, feature requests, enhancements and operational issues.
- **Issue Classification:** Uses an Ollama-powered language model and structured Pydantic output to classify requests.
- **Requirement Gathering:** Identifies missing information and asks contextual follow-up questions.
- **Conversation Context:** Uses LangGraph state and SQLite checkpointing to preserve workflow context.
- **PRD Generation:** Generates structured PRDs containing business problems, target users, proposed solutions, requirements, acceptance criteria, metrics and open questions.
- **Bug Investigation:** Investigates a predefined collection dashboard bug using sandbox data, logs and API evidence.
- **Test Verification:** Checks proposed fixes against sandbox test cases and supports a controlled failed-fix simulation.
- **Human-in-the-Loop:** Supports PRD approval and change requests.
- **Audit History:** Records important workflow and review actions.
- **Interactive Interface:** Provides a Streamlit frontend and FastAPI backend.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend | FastAPI |
| Frontend | Streamlit |
| LLM | Ollama - Qwen3 1.7B |
| Agent Workflow | LangGraph |
| Structured Output | Pydantic |
| Database | SQLite |
| ORM | SQLAlchemy |
| Testing | Pytest |
| API Documentation | FastAPI Swagger UI |

## Architecture

The application follows a modular architecture:

1. Streamlit receives user requests.
2. FastAPI manages API requests and database operations.
3. The classification service identifies the request category.
4. LangGraph coordinates classification, requirement gathering and workflow routing.
5. Ollama generates structured assessments and PRDs.
6. SQLite stores issues, messages and audit records.
7. Human reviewers approve or request changes to generated PRDs.
8. The bug investigation service performs controlled sandbox analysis and test verification.

See [Architecture Documentation](docs/architecture.md).

## Project Structure

```text
autonomous-ai-agent/
├── backend/
│   ├── agent/
│   │   ├── state.py
│   │   ├── nodes.py
│   │   ├── routing.py
│   │   └── graph.py
│   ├── api/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   │   ├── classification.py
│   │   ├── ollama_service.py
│   │   └── bug_investigator.py
│   ├── database.py
│   └── main.py
├── frontend/
│   └── app.py
├── tests/
├── evaluation/
│   └── evaluation.md
├── docs/
│   ├── architecture.md
│   └── decision-log.md
├── screenshots/
├── data/
├── requirements.txt
├── .env.example
└── README.md
```

## Prerequisites

- Python 3.11
- Ollama installed
- Git
- A machine capable of running the selected local LLM

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/TheSuhaniVerma/autonomous-ai.git
cd autonomous-ai
```

### 2. Create a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Download the LLM

```bash
ollama pull qwen3:1.7b
```

### 5. Configure environment variables

Create a `.env` file in the project root:

```env
LLM_PROVIDER=ollama
OLLAMA_MODEL=qwen3:1.7b
OLLAMA_BASE_URL=http://localhost:11434
DATABASE_URL=sqlite:///./data/agent.db
```

Do not commit your `.env` file or other secrets.

### 6. Start Ollama

```bash
ollama serve
```

Keep the service running.

### 7. Start the FastAPI backend

Open another terminal:

```bash
source venv/bin/activate
uvicorn backend.main:app --reload
```

Backend URL:

http://127.0.0.1:8000

Swagger API documentation:

http://127.0.0.1:8000/docs

### 8. Start the Streamlit frontend

Open another terminal:

```bash
source venv/bin/activate
streamlit run frontend/app.py
```

## Evaluation

The prototype was evaluated using five mandatory demonstration scenarios:

| Scenario | Observed Result |
|---|---|
| Collection dashboard aggregation bug | Sandbox root cause identified and tests passed |
| Vague AI productivity feature | Missing requirements identified and follow-up questions generated |
| Promotional calling restriction after 7 PM | Classified as configuration/operational policy enforcement |
| Conflicting stakeholder requirements | Conflict surfaced; clarification questions were generic |
| Deliberately incorrect candidate fix | Failed test detected and recorded |

Detailed results are available in [Evaluation Report](evaluation/evaluation.md).

## Safety and Human Oversight

- Generated PRDs are drafts and require human review.
- The bug investigator operates on predefined sandbox data.
- The prototype does not modify production systems.
- Failed candidate fixes are not automatically approved.
- Important actions are recorded in an audit history.

## Current Limitations

- Bug investigation is demonstrated using a predefined sandbox rather than arbitrary source repositories.
- Autonomous production code modification and deployment are not implemented.
- Stakeholder conflict resolution requires more precise follow-up questions.
- Reviewer identity is not authenticated.
- LLM classification confidence is not independently calibrated.
- External issue trackers and enterprise integrations are not connected.

## Future Improvements

- Integration with GitHub, Jira and other development tools.
- Repository-aware debugging and automated test execution.
- More robust stakeholder conflict resolution.
- Role-based access control and authenticated approvals.
- Improved evaluation datasets and confidence calibration.
- Production deployment and observability.

## Author

Suhani Verma

B.Tech - Computer Science and Engineering

National Institute of Technology Patna
