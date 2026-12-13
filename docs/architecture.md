# System Architecture

## 1. Overview

The Autonomous AI Product and Engineering Agent uses a modular architecture consisting of a user interface, API layer, workflow orchestration, LLM services, database and controlled bug investigation service.

## 2. High-Level Architecture

```text
              User
                |
                v
        Streamlit Frontend
                |
                v
          FastAPI Backend
                |
       +--------+---------+
       |                  |
       v                  v
  LangGraph Workflow   SQLite Database
       |
       v
  Classification Node
       |
       v
 Requirement Gathering
       |
       v
 Conditional Routing
       |
  +----+---------+-------------+
  |              |             |
  v              v             v
 Bug Ready    Product PRD    Other Review
  |              |
  v              v
Sandbox       PRD Generation
Investigation     |
  |               v
  v           Human Review
Test Results       |
                  v
             Audit History
```

## 3. Main Components

### Frontend
Streamlit provides the interface for:
- Creating and viewing issues.
- Continuing conversations.
- Viewing generated PRDs.
- Approving or requesting changes.
- Viewing audit history.
- Triggering sandbox bug investigations.

### Backend
FastAPI provides endpoints for issue management, conversation handling, PRD retrieval, human review, bug investigation and audit history.

### Agent Workflow
LangGraph coordinates workflow execution.

Main nodes:
- Classification Node: identifies the issue category.
- Requirement Gathering Node: extracts information and identifies missing requirements.
- Product Definition Node: generates a structured PRD.
- Routing Logic: directs requests based on category and completeness.

### LLM Service
Ollama runs Qwen3 1.7B locally. Pydantic schemas are used to validate structured model responses.

### Persistence
SQLite and SQLAlchemy store:
- Issues
- Conversation messages
- Audit records

LangGraph SQLite checkpointing preserves workflow state between interactions.

### Bug Investigation
The sandbox investigator analyzes predefined database records, logs and API results. It calculates expected collection totals, compares them with actual results, proposes a correction and executes verification tests.

## 4. Workflow Lifecycle

1. A user submits a natural-language request.
2. The backend stores the issue and initial message.
3. The classification node determines its category.
4. Requirement gathering extracts known information.
5. Missing blocking information triggers follow-up questions.
6. Complete bug reports are routed for investigation readiness.
7. Complete feature requests are routed to PRD generation.
8. PRDs enter human review.
9. Review decisions and investigation results are recorded in the audit history.

## 5. Human-in-the-Loop

Generated PRDs are not automatically treated as approved requirements. A reviewer can approve a PRD or request changes. Review actions are stored in the audit history.

## 6. Safety and Failure Handling

- Structured outputs are validated using Pydantic.
- Incomplete requests remain in the requirement-gathering workflow.
- Bug investigation is restricted to sandbox data.
- Failed tests are reported rather than treated as successful.
- Production modifications are not performed.
- Workflow errors are exposed through API error responses and issue status.

## 7. Design Decisions

- Local Ollama inference avoids dependence on paid hosted LLM APIs.
- LangGraph provides explicit workflow nodes and conditional routing.
- SQLite simplifies local setup and persistent storage.
- FastAPI provides an accessible REST API.
- Streamlit enables rapid demonstration of the end-to-end workflow.

## 8. Limitations

This is a functional prototype. It does not yet provide arbitrary repository investigation, production code modification, deployment, authenticated reviewer identities or enterprise integrations.
