---
SECTION_ID: facts.how_to_run_backend_and_tests
TYPE: note
---

# How to run the TruthLens backend and its tests

All commands run from the `backend/` directory. Venv lives in `backend/.venv`.

## One-time setup

```bash
cd backend
python -m venv .venv
# Windows:  .venv\Scripts\pip install -r requirements.txt
# Linux/Mac: .venv/bin/pip install -r requirements.txt
```

## Run tests (log to .temp/test_logs/ per dev_run_tests)

```bash
cd backend
# Windows:  .venv\Scripts\python -m pytest -v 2>&1 | tee ../.temp/test_logs/backend_foundation.log
# Linux/Mac: .venv/bin/python -m pytest -v 2>&1 | tee ../.temp/test_logs/backend_foundation.log
```

## Run the backend locally

```bash
cd backend
# Windows:  .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
# Linux/Mac: .venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

Endpoints: GET /api/health, POST /api/analyze — interactive docs at http://localhost:8000/docs
