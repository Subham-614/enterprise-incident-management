# Enterprise Incident Management System

A professional-grade, maintainable REST API and interactive dashboard for managing IT and enterprise software incidents. Built using Python, FastAPI, SQLAlchemy, SQLite, Pydantic, Pytest, and Streamlit.

Designed following strict **Clean Architecture** and **Layered Software Design** principles (Routers → Services → Repositories → Data Store).

---

## 📸 Key Features

- **Full Incident Lifecycle**: Create, view, filter, search, update, assign, transition status, resolve, and delete incidents.
- **Automated SLA Tracking**: Calculates SLA target deadlines based on incident priority (Critical = 4h, High = 8h, Medium = 24h, Low = 72h). Provides dedicated endpoints and UI filters for breached SLAs.
- **Strict Status Workflow Rules**: Enforces realistic status state machines (e.g. `OPEN` → `IN_PROGRESS` → `RESOLVED` → `CLOSED`), rejecting illegal state transitions with descriptive 400 Bad Request errors.
- **Support Engineer & Team Management**: Assign engineers from specific teams (Platform, DevOps, DBA, etc.) to incidents.
- **Incident Comments Audit Trail**: Log timestamped comments and progress notes from engineers attached to incidents.
- **Real-Time Analytics Dashboard**: Displays high-level KPIs, status breakdowns, priority distributions, and active SLA breach counts.
- **Comprehensive Test Suite**: Includes 62 automated unit and integration tests using `pytest` and an isolated in-memory SQLite database (`StaticPool`).

---

## 🏗 Architecture & Design Patterns

The project enforces strict separation of concerns across distinct layers:

```
                  ┌───────────────────────────────┐
                  │      Streamlit Frontend       │
                  │   (API Client / Dashboard)    │
                  └──────────────┬────────────────┘
                                 │ HTTP (REST)
                                 ▼
┌───────────────────────────────────────────────────────────────────┐
│ FastAPI Application                                               │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │ Routers Layer (HTTP Handlers, Validation, Routing)          │  │
│  └──────────────────────────────┬──────────────────────────────┘  │
│                                 │                                 │
│  ┌──────────────────────────────▼──────────────────────────────┐  │
│  │ Service Layer (SLA Rules, Workflows, Core Business Logic)   │  │
│  └──────────────────────────────┬──────────────────────────────┘  │
│                                 │                                 │
│  ┌──────────────────────────────▼──────────────────────────────┐  │
│  │ Repository Layer (SQLAlchemy ORM Queries & Abstraction)     │  │
│  └──────────────────────────────┬──────────────────────────────┘  │
└─────────────────────────────────┼─────────────────────────────────┘
                                  │ ORM / SQL
                                  ▼
                     ┌──────────────────────────┐
                     │   SQLite Database File   │
                     └──────────────────────────┘
```

- **`app/models.py`**: SQLAlchemy ORM definitions (`Incident`, `Engineer`, `Comment`).
- **`app/schemas.py`**: Pydantic v2 schemas for request validation and API serialization.
- **`app/repositories/`**: Database abstraction layer isolating raw SQL/ORM calls from business logic.
- **`app/services/`**: Business logic, workflow rules, SLA calculation, and error validation.
- **`app/routers/`**: Thin FastAPI route controllers managing endpoints, parameters, and HTTP statuses.
- **`frontend/` & `streamlit_app.py`**: Clean UI consuming backend endpoints exclusively via HTTP `requests`.

---

## 🛠 Tech Stack

- **Backend Framework**: Python 3.10+, FastAPI, Uvicorn
- **ORM & Database**: SQLAlchemy 2.0+, SQLite
- **Validation**: Pydantic v2
- **Testing**: Pytest, HTTPX TestClient
- **Frontend Dashboard**: Streamlit
- **HTTP Client**: Requests

---

## 🚀 Quick Start Guide

### 1. Prerequisites & Virtual Environment

```bash
# Clone the repository
cd enterprise-incident-management

# Create and activate a virtual environment
python -m venv venv

# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Seed Database with Initial Data

Populate the local SQLite database with realistic IT incident scenarios, support engineers, and comment history:

```bash
python seed_data.py
```

### 3. Run Backend API Server

Start the FastAPI development server:

```bash
uvicorn app.main:app --reload
```

- API Base URL: `http://127.0.0.1:8000`
- Interactive OpenAPI Docs (Swagger): `http://127.0.0.1:8000/docs`
- ReDoc Documentation: `http://127.0.0.1:8000/redoc`

### 4. Run Frontend Streamlit Dashboard

In a separate terminal (with virtual environment activated):

```bash
streamlit run streamlit_app.py
```

- Streamlit Dashboard URL: `http://localhost:8501`

---

## 🧪 Running Automated Tests

Run the complete test suite (62 test cases covering endpoints, workflow rules, SLA checks, and CRUD operations):

```bash
python -m pytest tests/ -v
```

All test cases run against an isolated, in-memory SQLite database and do not mutate your local `incident_management.db` file.

---

## 📋 API Reference Summary

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/dashboard` | High-level metrics for dashboard cards |
| `GET` | `/api/incidents` | List & filter incidents (status, priority, category, search) |
| `POST` | `/api/incidents` | Create a new incident (calculates SLA automatically) |
| `GET` | `/api/incidents/{id}` | Get detailed view of an incident |
| `PUT` | `/api/incidents/{id}` | Update incident details |
| `DELETE`| `/api/incidents/{id}` | Delete an incident |
| `POST` | `/api/incidents/{id}/assign` | Assign an engineer to an incident |
| `POST` | `/api/incidents/{id}/status` | Validate and transition status |
| `POST` | `/api/incidents/{id}/resolve` | Resolve an incident |
| `GET` | `/api/incidents/sla-breached` | Retrieve active SLA breached incidents |
| `POST` | `/api/incidents/{id}/comments`| Add a comment to an incident |
| `GET` | `/api/incidents/{id}/comments`| List comments for an incident |
| `GET` | `/api/engineers` | List support engineers |
| `POST` | `/api/engineers` | Register a new support engineer |

---

## 📄 License
Distributed under the MIT License.
