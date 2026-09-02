# 📖 Enterprise Incident Management System — Complete Architecture & Developer Deep Dive

This comprehensive developer guide explains every component of the **Enterprise Incident Management System**: what it is, how it works, why every line of code was written, how the database connects, how the backend is structured, and how the entire lifecycle operates.

---

## 📑 Table of Contents
1. [What is an Enterprise Incident Management System?](#1-what-is-an-enterprise-incident-management-system)
2. [High-Level Architecture & Layered Design](#2-high-level-architecture--layered-design)
3. [Database Connection & ORM Implementation (`app/database.py` & `app/models.py`)](#3-database-connection--orm-implementation)
4. [Data Validation & API Contracts (`app/schemas.py`)](#4-data-validation--api-contracts)
5. [Data Access Layer (`app/repositories/`)](#5-data-access-layer)
6. [Business Logic & Workflow Engine (`app/services/`)](#6-business-logic--workflow-engine)
7. [API Controllers & Routers (`app/routers/` & `app/main.py`)](#7-api-controllers--routers)
8. [Streamlit Frontend UI & Decoupling (`frontend/` & `streamlit_app.py`)](#8-streamlit-frontend-ui--decoupling)
9. [Automated Testing Strategy (`tests/`)](#9-automated-testing-strategy)
10. [End-to-End Execution Flow Walkthrough](#10-end-to-end-execution-flow-walkthrough)

---

## 1. What is an Enterprise Incident Management System?

An **Incident** in IT/enterprise systems is an unplanned interruption to or reduction in the quality of an IT service (e.g., API gateway down, payment processing failures, database lock contention, authentication outages).

An **Enterprise Incident Management System** provides:
- **Triage & Logging**: Structured incident intake with priority categorization.
- **SLA (Service Level Agreement) Tracking**: Automated deadline calculation based on severity.
- **Workflow Enforcement**: Preventing incorrect status jumps (e.g. going from `OPEN` straight to `RESOLVED`).
- **Team Assignment**: Direct routing of incidents to specialized engineering teams.
- **Audit Trails**: Timestamped notes and collaboration history.
- **Analytics & Observability**: Real-time KPI dashboard.

---

## 2. High-Level Architecture & Layered Design

The system adheres strictly to **Clean Architecture** and **Separation of Concerns**:

```
┌───────────────────────────────────────────────────────────┐
│                    Streamlit Frontend                     │
│                (streamlit_app.py / UI)                    │
└─────────────────────────────┬─────────────────────────────┘
                              │ HTTP REST Requests
                              ▼
┌───────────────────────────────────────────────────────────┐
│                    FastAPI Routers Layer                  │
│       (app/routers/incidents.py, engineers.py, etc.)      │
│  - Receives HTTP Requests, Validates DTOs, Maps Statuses  │
└─────────────────────────────┬─────────────────────────────┘
                              │ Pydantic Schemas / DTOs
                              ▼
┌───────────────────────────────────────────────────────────┐
│                    Service Business Layer                 │
│               (app/services/incident_service.py)          │
│  - SLA Calculations, State Machine Rules, Error Handling │
└─────────────────────────────┬─────────────────────────────┘
                              │ Clean Method Calls
                              ▼
┌───────────────────────────────────────────────────────────┐
│                   Repository Layer (ORM)                  │
│           (app/repositories/incident_repository.py)       │
│  - SQLAlchemy Queries, Filters, DB Transactions, Commits  │
└─────────────────────────────┬─────────────────────────────┘
                              │ SQL / Engine
                              ▼
┌───────────────────────────────────────────────────────────┐
│                     SQLite Database                       │
│               (incident_management.db)                    │
└───────────────────────────────────────────────────────────┘
```

---

## 3. Database Connection & ORM Implementation

### 3.1 Database Setup (`app/database.py`)
```python
DATABASE_URL = "sqlite:///./incident_management.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass
```

- **`engine`**: The central connection pool and dialect manager for SQLite.
- **`connect_args={"check_same_thread": False}`**: Essential for SQLite with multi-threaded frameworks like FastAPI so multiple worker threads can share connections safely.
- **`SessionLocal`**: Factory producing fresh `Session` objects for each request.
- **`get_db()` Generator**:
  ```python
  def get_db():
      db = SessionLocal()
      try:
          yield db
      finally:
          db.close()
  ```
  Provides automatic session cleanup after every API request is served.

### 3.2 SQLAlchemy Relational Models (`app/models.py`)
1. **`Engineer`**: Stores engineer name, email (unique index), and team.
2. **`Incident`**: Tracks `incident_code` (e.g. `INC-0001`), title, description, priority, category, status, timestamps, and foreign key `assigned_to_id`.
3. **`Comment`**: Stores internal collaboration notes with foreign keys to both `incidents.id` and `engineers.id`.

---

## 4. Data Validation & API Contracts (`app/schemas.py`)

Pydantic schemas enforce type safety and data boundaries:
- **Enums**: `Priority` (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), `Status` (`OPEN`, `IN_PROGRESS`, `RESOLVED`, `CLOSED`), `Category`.
- **Validation Constraints**: `Field(..., min_length=5, max_length=200)` prevents empty or malformed strings.
- **Serialization Mapping**: `model_config = {"from_attributes": True}` allows automatic conversion from SQLAlchemy ORM models into clean JSON schemas.

---

## 5. Data Access Layer (`app/repositories/incident_repository.py`)

Encapsulates all database query logic:
- `get_next_incident_code()`: Computes sequential `INC-0001` identifiers.
- `get_all(...)`: Performs dynamic multi-criteria filtering with case-insensitive `or_(Incident.title.ilike(...), Incident.description.ilike(...))` searching.
- `get_sla_breached()`: Filters incidents where `sla_deadline < now` and status is not `RESOLVED` or `CLOSED`.

---

## 6. Business Logic & Workflow Engine (`app/services/incident_service.py`)

### 6.1 SLA Calculation Matrix
```python
SLA_HOURS = {
    Priority.CRITICAL: 4,
    Priority.HIGH: 8,
    Priority.MEDIUM: 24,
    Priority.LOW: 72,
}
```
Whenever an incident is created, `_calculate_sla_deadline` sets `sla_deadline = datetime.now(timezone.utc) + timedelta(hours=SLA_HOURS[priority])`.

### 6.2 Finite State Machine Workflow
```python
VALID_TRANSITIONS = {
    Status.OPEN: {Status.IN_PROGRESS},
    Status.IN_PROGRESS: {Status.RESOLVED},
    Status.RESOLVED: {Status.CLOSED, Status.OPEN},
    Status.CLOSED: set(),
}
```
If an illegal transition is attempted (e.g. `OPEN` → `RESOLVED`), `_validate_transition()` raises an `HTTPException(400, "Invalid status transition...")`.

---

## 7. API Controllers & Routers (`app/routers/` & `app/main.py`)

- **`app/main.py`**:
  - Sets up CORS middleware allowing `http://localhost:8501`.
  - Configures `lifespan` context manager.
  - Registers global exception handling for uniform 500 error envelopes.
- **Routers**:
  - `incidents.py`: CRUD, status transitions, engineer assignment, comments.
  - `engineers.py`: Engineer registration and lookup.
  - `dashboard.py`: Aggregated metrics.

---

## 8. Streamlit Frontend UI & Decoupling

- **`frontend/api_client.py`**: Contains HTTP helper functions (`_get`, `_post`, `_put`, `_delete`) with connection timeouts and human-readable error formatting.
- **`streamlit_app.py`**:
  - Multi-page layout: Dashboard, Incident List with search/filters, Create Incident Form, Incident Details with status transition controls and comment thread, Engineer directory.
  - Zero direct SQL queries: The UI can be completely replaced by React/Angular without changing the backend.

---

## 9. Automated Testing Strategy (`tests/`)

- **In-Memory SQLite with `StaticPool`** (`tests/conftest.py`):
  - Guarantees complete test isolation without writing to production SQLite database.
  - All 57 tests run in under 2 seconds.
- **Coverage**:
  - `test_incidents.py`: CRUD validation, illegal status transitions, resolution timestamps, comment additions.
  - `test_engineers.py`: Duplicate email validation, team assignments.
  - `test_dashboard.py`: KPI counts and SLA breach detection.

---

## 10. End-to-End Execution Flow Walkthrough

```
1. User creates incident on Streamlit UI (Priority: Critical)
2. Streamlit calls `api.create_incident()` → POST http://127.0.0.1:8000/api/incidents
3. Router parses request with Pydantic `IncidentCreate`
4. `IncidentService.create_incident()` assigns code 'INC-0001', sets SLA = Now + 4 Hours, status = OPEN
5. `IncidentRepository.create()` commits to SQLite
6. Engineer assigned → status moved to IN_PROGRESS
7. Fix applied → Incident resolved (resolved_at recorded)
8. Closed → Incident enters terminal status
```
