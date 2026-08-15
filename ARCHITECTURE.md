# Architecture

```
Browser (React + Vite)
   │  fetch /api/*
   ▼
FastAPI backend
   │
   ├── app/analyzers/rules.py       Layer 1: portable regex pattern rules
   │                                (security + bug + quality, all 5 languages)
   │
   ├── app/analyzers/python_ast.py  Layer 2 (Python only): real `ast` module
   │                                parsing — genuine syntax errors, real
   │                                scoping for unused-var detection, real
   │                                block boundaries for unreachable code,
   │                                real cyclomatic complexity
   │
   ├── app/analyzers/structural.py  Layer 3: indentation/brace-aware pass —
   │                                nesting depth & duplicate-block detection
   │                                for all languages; also the sole source
   │                                of complexity/unused-var/unreachable-code
   │                                checks for JS/Java/C/C++ (no parser
   │                                available for those here)
   │
   ├── app/analyzers/engine.py      Orchestrates the layers above, de-dupes
   │                                overlapping findings, computes metrics
   │
   ├── app/scoring.py               Turns issues into a 0-100 score + 5
   │                                sub-scores (bugs/security/maintainability/
   │                                readability/performance) — documented,
   │                                deterministic weights, not a black box
   │
   └── app/database.py              SQLite (swap for Postgres in prod) —
                                     persists every analysis run for history/
                                     trend tracking

ml/                                 Separate, optional: trains a TF-IDF +
                                     RandomForest severity classifier on
                                     labeled issue text, with real train/test
                                     evaluation. Not wired into the API by
                                     default — see ml/README.md.
```

## Why this design

The project brief calls for combining **static analysis + AST analysis +
security rules + complexity analysis + AI/semantic review** rather than
piping code straight into a language model and displaying its opinion. This
implementation follows that layering literally:

- Layers 1 and 3 give you fast, deterministic, explainable coverage across
  all five target languages immediately, with no training data required.
- Layer 2 (Python AST) is where "AST analysis" becomes real rather than
  aspirational: it's the actual `ast` module walking a real parse tree, not
  a regex pretending to understand scope.
- The `ml/` folder is where a genuine trained classifier lives, kept
  separate and honestly scoped — it prints its real accuracy on every run
  instead of a number baked into the UI copy.

## Where an LLM would plug in ("AI semantic review")

The brief's Feature 4 (AI-based semantic code review) is intentionally not
faked with a canned string. To add it for real:

1. Add an `ai_review.py` module that sends the code (or just the flagged
   lines + surrounding context, to save tokens) to the Claude API with a
   prompt asking for a semantic explanation and, where appropriate, a
   suggested rewrite.
2. Call it from `engine.analyze()` as an additional pass, tagging its
   output `source="ai"` so the UI can show provenance (as it already does
   for `rule` / `ast` / `structural`).
3. Treat its output as a *third opinion* alongside the deterministic
   layers, not a replacement for them — this is what keeps the platform
   auditable and keeps false positives from an LLM from silently becoming
   "the truth."

## Extending language support

- JS/Java/C/C++ currently share one regex+structural pipeline. The highest-
  leverage next step is giving each language its own real parser (e.g. a
  Java AST via `javalang`, a JS AST via an `esprima`/`acorn`-equivalent
  Python binding, or shelling out to each language's native tools) the same
  way `python_ast.py` does for Python.
- Bandit/Semgrep/Pylint/Radon integration (mentioned in the original brief)
  can be added as additional passes in the `analyzers/` package for Python
  specifically, since they're mature and battle-tested — reimplementing
  their coverage from scratch is not a good use of time.
