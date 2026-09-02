# 🎯 Enterprise Incident Management System — Comprehensive Interview Master Guide

> This document contains a complete compilation of technical, architectural, design, database, testing, and behavioral interview questions with in-depth answers based on the **Enterprise Incident Management System** codebase.

---

## 📑 Table of Contents
1. [Project Overview & Domain Knowledge](#1-project-overview--domain-knowledge)
2. [Clean Architecture & System Design](#2-clean-architecture--system-design)
3. [FastAPI & Python Deep Dive](#3-fastapi--python-deep-dive)
4. [Database & SQLAlchemy ORM](#4-database--sqlalchemy-orm)
5. [Business Logic, SLA Tracking & State Machine](#5-business-logic-sla-tracking--state-machine)
6. [Testing Strategy & Pytest Fixtures](#6-testing-strategy--pytest-fixtures)
7. [Frontend Decoupling & API Communication](#7-frontend-decoupling--api-communication)
8. [Production Readiness, Scaling & Edge Cases](#8-production-readiness-scaling--edge-cases)
9. [Behavioral & "Tell Me About Your Project" Scripts](#9-behavioral--tell-me-about-your-project-scripts)

---

## 1. Project Overview & Domain Knowledge

### Q1: What is an Enterprise Incident Management System (EIMS) and what problem does it solve?
**Answer:**
An Enterprise Incident Management System is a mission-critical operational platform used by IT, DevOps, SRE, and Support teams to:
1. **Detect & Log Unplanned Disruptions**: Track system outages, performance degradations, data corruption, or payment gateway failures.
2. **Enforce Service Level Agreements (SLAs)**: Automatically calculate target resolution deadlines based on incident severity/urgency and flag breaches before contractual penalties or customer dissatisfaction occur.
3. **Streamline Incident Lifecycle Workflows**: Ensure strict state progression (`OPEN` → `IN_PROGRESS` → `RESOLVED` → `CLOSED`) and prevent unauthorized or premature status jumps.
4. **Facilitate Engineer Collaboration & Accountability**: Assign specialized engineers (DBA, DevOps, Platform, App Support) and maintain an immutable chronological audit trail of notes and triage findings.
5. **Provide Real-Time Visibility**: Deliver executive KPIs and operational metrics via interactive dashboards.

---

### Q2: Walk me through the high-level architecture of this application.
**Answer:**
The project follows **Clean Layered Architecture (Separation of Concerns)** with five distinct layers:
```
[Streamlit Frontend Dashboard (Port 8501)]
                    │  HTTP REST (JSON)
                    ▼
[FastAPI Routers Layer (`app/routers/`)]
                    │  DTO / Pydantic Schemas
                    ▼
[Service Business Logic Layer (`app/services/`)]
                    │  Domain Methods
                    ▼
[Repository Data Access Layer (`app/repositories/`)]
                    │  SQLAlchemy ORM Sessions
                    ▼
[Database (`incident_management.db` / SQLite)]
```
- **Presentation Layer**: Streamlit app (`streamlit_app.py`) communicating solely via HTTP requests (`api_client.py`).
- **Controller/Router Layer**: Thin route handlers handling HTTP headers, query parameters, status codes, and routing.
- **Service Layer**: Pure business logic (SLA deadline calculation, status state-machine validation, audit orchestration).
- **Repository Layer**: Encapsulated database queries; prevents ORM/SQL logic from leaking into business services.
- **Persistence Layer**: SQLAlchemy 2.0 models mapped to SQLite.

---

## 2. Clean Architecture & System Design

### Q3: Why did you separate the Repository layer from the Service layer?
**Answer:**
1. **Single Responsibility Principle (SRP)**: The Service layer focuses exclusively on *business rules* (e.g., "Critical incidents must have a 4h SLA", "Cannot resolve an incident directly from OPEN"). The Repository layer focuses on *how data is stored and retrieved* (e.g., executing `.filter()`, `.order_by()`, handling pagination).
2. **Decoupling & Interchangeability**: If we decide to migrate from SQLite/SQLAlchemy to PostgreSQL, DynamoDB, or MongoDB, we only need to rewrite repository query implementations without touching any business logic in `IncidentService`.
3. **Testability**: Services can be easily tested with mock repositories without requiring live database connections.

---

### Q4: Why are Pydantic Schemas (`app/schemas.py`) separated from SQLAlchemy Models (`app/models.py`)?
**Answer:**
- **SQLAlchemy Models (`app/models.py`)**: Define the *database schema* (tables, columns, foreign keys, relationships, primary keys). They represent internal persistence structures.
- **Pydantic Schemas (`app/schemas.py`)**: Define the *public API contract* (data validation, serialization, response filtering, field validation, and request parsing).
- **Benefits**:
  - Security: Prevents internal sensitive fields (e.g., internal flags, raw IDs) from leaking to client responses.
  - Validation: Pydantic validates input types, regex, minimum string lengths, and email formatting before any data reaches the database.
  - Flexibility: Request schemas (`IncidentCreate`, `IncidentUpdate`) differ from response schemas (`IncidentResponse`, `SLABreachedIncident`).

---

## 3. FastAPI & Python Deep Dive

### Q5: How does Dependency Injection work in your FastAPI backend?
**Answer:**
FastAPI uses `Depends()` to inject reusable dependencies. In this project:
1. `get_db()` (`app/database.py`) generates a `SessionLocal()` using Python generator syntax:
   ```python
   def get_db():
       db = SessionLocal()
       try:
           yield db
       finally:
           db.close()
   ```
2. `get_service()` in `app/routers/incidents.py` depends on `get_db`:
   ```python
   def get_service(db: Session = Depends(get_db)) -> IncidentService:
       return IncidentService(db)
   ```
3. Route handlers declare `service: IncidentService = Depends(get_service)`:
   ```python
   @router.post("", response_model=IncidentResponse, status_code=201)
   def create_incident(payload: IncidentCreate, service: IncidentService = Depends(get_service)):
       return service.create_incident(payload)
   ```
**Why this is powerful:** In automated tests (`tests/conftest.py`), we override `app.dependency_overrides[get_db]` with an in-memory SQLite session without modifying a single line of router code.

---

### Q6: What is the modern Lifespan handler in FastAPI, and why is it preferred over `@app.on_event("startup")`?
**Answer:**
FastAPI / Starlette deprecated `@app.on_event("startup")` and `@app.on_event("shutdown")` in favor of `@asynccontextmanager` lifespans.
In `app/main.py`:
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # Code before yield runs on startup
    yield      # App serves requests
    # Code after yield would run on graceful shutdown
```
**Advantages**:
1. Groups startup and teardown logic cleanly into a single context manager.
2. Better async state sharing and predictable exception propagation.
3. Clean integration with ASGI servers like Uvicorn.

---

### Q7: How does Global Exception Handling work in your application?
**Answer:**
In `app/main.py`, a catch-all exception handler is registered:
```python
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception on %s %s: %s", request.method, request.url, str(exc))
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )
```
- **Security**: Prevents raw Python stack traces, SQL syntax, or internal file paths from being exposed to the client.
- **Consistency**: Guarantees all error responses return uniform JSON payloads with a `detail` key.

---

## 4. Database & SQLAlchemy ORM

### Q8: Explain the database relationship mapping in `app/models.py`.
**Answer:**
The schema consists of 3 relational models:
1. **`Engineer` (1) ↔ (N) `Incident`**:
   - `Engineer.incidents = relationship("Incident", back_populates="assigned_to")`
   - `Incident.assigned_to_id = Column(Integer, ForeignKey("engineers.id"))`
2. **`Incident` (1) ↔ (N) `Comment`**:
   - `Incident.comments = relationship("Comment", back_populates="incident", cascade="all, delete-orphan")`
   - If an incident is deleted, all associated comments are automatically cascade-deleted.
3. **`Engineer` (1) ↔ (N) `Comment`**:
   - `Engineer.comments = relationship("Comment", back_populates="engineer")`

---

### Q9: What is `check_same_thread: False` in SQLite and why is it needed?
**Answer:**
By default, SQLite in Python allows access only from the thread that created the connection. FastAPI runs route handlers across a thread pool for synchronous functions or in the async event loop.
Setting `connect_args={"check_same_thread": False}` instructs SQLite to allow concurrent requests across multiple threads, with SQLAlchemy managing transaction safety and isolation.

---

### Q10: How do you handle partial updates (PUT/PATCH) safely in SQLAlchemy?
**Answer:**
In `IncidentService.update_incident`:
```python
update_data = payload.model_dump(exclude_unset=True)
updated = self.incident_repo.update(incident, update_data)
```
Using `exclude_unset=True` ensures only fields explicitly provided by the user are updated, leaving untouched fields intact. In `IncidentRepository.update`, we iterate over keys with `setattr()`, refresh `updated_at` with UTC timestamp, call `self.db.commit()`, and call `self.db.expire(incident, ["assigned_to"])` to invalidate stale relationship cache.

---

## 5. Business Logic, SLA Tracking & State Machine

### Q11: How is SLA calculated and how are breached incidents detected?
**Answer:**
1. **Dynamic Deadline Calculation**: Upon incident creation, `_calculate_sla_deadline` evaluates the priority:
   - `CRITICAL` → Now + 4 Hours
   - `HIGH` → Now + 8 Hours
   - `MEDIUM` → Now + 24 Hours
   - `LOW` → Now + 72 Hours
2. **Breach Determination**:
   An incident is breached if:
   $$\text{Current UTC Time} > \text{sla\_deadline} \quad \text{AND} \quad \text{status} \notin \{\text{"RESOLVED"}, \text{"CLOSED"}\}$$
3. **Database Query for Breaches** (`IncidentRepository.get_sla_breached`):
   ```python
   self.db.query(Incident).filter(
       Incident.sla_deadline < now,
       Incident.status.notin_(["RESOLVED", "CLOSED"])
   ).order_by(Incident.sla_deadline.asc()).all()
   ```

---

### Q12: How does the Finite State Machine (Workflow) work?
**Answer:**
The system enforces strict state transition rules using a transition dictionary:
```python
VALID_TRANSITIONS: dict[str, set] = {
    Status.OPEN: {Status.IN_PROGRESS},
    Status.IN_PROGRESS: {Status.RESOLVED},
    Status.RESOLVED: {Status.CLOSED, Status.OPEN},
    Status.CLOSED: set(),  # Terminal state
}
```
- An incident in `OPEN` cannot jump directly to `RESOLVED` or `CLOSED` without being worked on (`IN_PROGRESS`).
- A `CLOSED` incident cannot be transitioned (terminal state).
- A `RESOLVED` incident can be reopened to `OPEN` if the issue recurs, or moved to `CLOSED` after customer signoff.
- Any illegal transition throws an `HTTP 400 Bad Request` with a descriptive message of allowed states.

---

## 6. Testing Strategy & Pytest Fixtures

### Q13: Why did you use `StaticPool` in your Pytest fixtures?
**Answer:**
When using SQLite in-memory databases (`sqlite:///:memory:`), SQLite creates an isolated, new database per connection.
In FastAPI testing:
- The TestClient/app opens one connection to run migration/table setup.
- The route handler opens another connection to handle the HTTP request.
- Without `StaticPool`, the route handler encounters `"no such table: incidents"` because it connects to an empty new in-memory instance.
`StaticPool` forces all connections in the test process to share the exact same in-memory database instance.

---

### Q14: How do you achieve complete test isolation between test cases?
**Answer:**
In `tests/conftest.py`:
```python
@pytest.fixture(scope="function")
def db_session():
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
```
1. `scope="function"` executes before and after every individual test function.
2. Tables are created cleanly before the test.
3. Tables are completely dropped (`drop_all`) after the test finishes.
4. Zero state leak occurs across test cases, guaranteeing deterministic test runs.

---

## 7. Frontend Decoupling & API Communication

### Q15: Why is Streamlit decoupled from the database, and how does it communicate?
**Answer:**
- **Zero Direct DB Access**: Streamlit never imports `app.models` or `app.database`.
- **API Client Layer (`frontend/api_client.py`)**: All Streamlit UI pages invoke functions like `api.get_incidents()`, `api.create_incident()`, `api.assign_incident()`.
- **Benefits**:
  1. Frontend and Backend can run on separate servers/containers.
  2. All validation and security policies are enforced strictly by FastAPI.
  3. The Streamlit UI can be swapped for React, Vue, or Next.js without altering backend code.

---

## 8. Production Readiness, Scaling & Edge Cases

### Q16: How would you scale this system from 100 incidents/day to 100,000 incidents/day?
**Answer:**
1. **Database Migration**: Switch SQLite to **PostgreSQL** with connection pooling (e.g., PgBouncer or SQLAlchemy Async Engine).
2. **Asynchronous Framework**: Use `async def` route handlers with `asyncpg` or `SQLAlchemy[asyncio]`.
3. **Caching**: Place Redis in front of `/api/dashboard` and `/api/engineers` with short TTLs or cache invalidation on mutations.
4. **Asynchronous Background Workers**: Offload email/Slack notifications, SLA escalation alerts, and webhook triggers to **Celery** or **Arq** backed by Redis/RabbitMQ.
5. **Horizontal Scaling**: Run multiple Uvicorn instances behind Nginx or AWS ALB in Kubernetes/Docker containers.

---

### Q17: What security enhancements would you add before deploying to public production?
**Answer:**
1. **Authentication & RBAC**: Integrate OAuth2 / JWT (JSON Web Tokens) with role-based access control (Admin, Engineer, Reporter).
2. **Rate Limiting**: Add `slowapi` or Redis token-bucket rate limiting to prevent DoS attacks on `/api/incidents`.
3. **Database Migrations**: Add **Alembic** to manage database schema migrations without data loss.
4. **Structured JSON Logging & Tracing**: Integrate OpenTelemetry / Prometheus metrics for latency and error monitoring.

---

## 9. Behavioral & "Tell Me About Your Project" Scripts

### 🎙️ 60-Second Elevator Pitch:
> "I built an **Enterprise Incident Management System** featuring a high-performance **FastAPI** backend and an interactive **Streamlit** dashboard, designed with strict **Clean Layered Architecture**. The system automates IT incident lifecycles, tracks priority-driven SLA deadlines, enforces a finite state machine for status transitions, and maintains full audit logging. The project includes 57 automated unit and integration tests with 100% pass rate using in-memory SQLite with static connection pooling."

### 🎙️ How to answer: "What was the most challenging technical challenge in this project?"
> "The most critical architectural decision was designing the **SLA tracking and status workflow engine**. Ensuring that SLA deadlines were accurately computed in UTC across timezones and that illegal state transitions were rejected before database writes required encapsulating validation in the service layer rather than the controller. Furthermore, achieving isolated in-memory test suites without table collision required configuring SQLAlchemy `StaticPool` and overriding FastAPI dependency injection containers."
