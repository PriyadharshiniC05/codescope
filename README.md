# CodeScope — AI Code Review & Bug Detection Platform

A working full-stack implementation: a FastAPI backend that does **real**
multi-layer static analysis (regex pattern rules + genuine Python `ast`
parsing + structural/complexity analysis), and a React frontend for editing,
reviewing, and tracking code quality over time.

```
codescope-project/
├── backend/            FastAPI app — the analysis engine + REST API
│   ├── app/
│   │   ├── analyzers/   rules.py, python_ast.py, structural.py, engine.py
│   │   ├── main.py      API routes
│   │   ├── database.py  SQLite persistence
│   │   ├── schemas.py   Pydantic models
│   │   └── scoring.py   0-100 score + sub-score computation
│   ├── ml/              Baseline trainable severity classifier (separate, optional)
│   └── requirements.txt
├── frontend/            Vite + React + Tailwind SPA
│   └── src/
│       ├── App.jsx      Editor / Report / Dashboard / History
│       └── api.js       Backend client
└── docs/
    └── ARCHITECTURE.md
```

## Quickstart

### 1. Backend

```bash
cd backend
python3 -m venv venv && source venv/bin/activate   # optional but recommended
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The API is now live at `http://localhost:8000` (interactive docs at
`http://localhost:8000/docs`). A `codescope.db` SQLite file is created
automatically on first run.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The dev server proxies `/api/*` to
`http://localhost:8000` (see `vite.config.js`) — no CORS setup needed
locally.

### 3. (Optional) Train the ML severity classifier

```bash
cd backend/ml
pip install -r requirements.txt
python train_severity_classifier.py sample_labeled_issues.csv
```

This is a genuinely trained model with real train/test evaluation — see
`ml/README.md` for the honest scope (the shipped dataset is a small demo;
grow it before trusting the accuracy number).

## What's implemented for real

- **Code submission**: paste in-browser, upload a single file, or upload a
  whole project (multiple files at once) via `/api/analyze/batch`.
- **Bug detection**: bare excepts, mutable defaults, unreachable code,
  unused variables, infinite-loop patterns, loose equality, unclosed files,
  and more — via real AST for Python, regex heuristics for JS/Java/C/C++.
- **Security scanning**: SQL injection, command injection, hardcoded
  secrets, XSS, insecure deserialization, weak crypto, unsafe buffer
  functions (C/C++), format-string bugs, and more — each with a
  Critical/High/Medium/Low/Info severity.
- **Quality & complexity**: cyclomatic complexity (real AST-based count for
  Python), nesting depth, duplicate-block detection, long-function/long-line
  flags, docstring coverage.
- **Scoring**: a documented, deterministic 0-100 score plus five sub-scores
  (bugs / security / maintainability / readability / performance) — the
  weights live in `app/scoring.py`, nothing is a black box.
- **Dashboard & history**: every analysis is persisted; the dashboard
  aggregates trend charts (score over time, severity distribution, issues
  per run) from real stored data.
- **Export**: JSON and CSV report download per analysis.
- **ML severity classifier**: a real, trainable TF-IDF + RandomForest
  pipeline with actual computed accuracy/precision/recall/F1/confusion
  matrix — not wired into the live API by default (see `ml/README.md`).

## What's intentionally out of scope / left as extension points

- True parsers for JS/Java/C/C++ (currently regex + brace/indent heuristics
  — documented in `docs/ARCHITECTURE.md`, with a concrete path to add real
  parsers per language).
- The LLM-based "semantic review" pass described in the original brief —
  not faked with a canned string; `docs/ARCHITECTURE.md` explains exactly
  where and how to wire in a real Claude API call.
- PDF export (JSON/CSV are implemented; PDF is a straightforward addition
  with a library like `reportlab` if needed).
- Multi-user auth — the SQLite history is currently single-tenant; adding
  user accounts is a normal FastAPI + JWT addition on top of the existing
  schema.
- Bandit/Semgrep/Radon/Checkstyle integration — the brief's suggested
  tools are mature and worth shelling out to directly for Python/Java
  rather than reimplementing; see `docs/ARCHITECTURE.md`.
