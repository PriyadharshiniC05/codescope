import json
import csv
import io
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from .database import init_db, get_db, AnalysisRun
from .schemas import AnalyzeRequest, AnalyzeResponse, HistoryEntry
from .analyzers.engine import analyze

app = FastAPI(
    title="CodeScope API",
    description="AI-assisted code review & bug/vulnerability detection engine.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this in production
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()

LANG_EXT_MAP = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript",
    ".java": "java", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".hpp": "cpp",
}


def guess_language(filename: str) -> str:
    for ext, lang in LANG_EXT_MAP.items():
        if filename.endswith(ext):
            return lang
    return "python"


def _persist(db: Session, result: dict, code: str) -> int:
    run = AnalysisRun(
        filename=result["filename"],
        language=result["language"],
        score=result["score"],
        loc=result["metrics"]["loc"],
        counts_json=json.dumps(result["counts"]),
        sub_scores_json=json.dumps(result["sub_scores"]),
        issues_json=json.dumps(result["issues"]),
        code_snapshot=code,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run.id


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "codescope-api"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze_code(req: AnalyzeRequest, db: Session = Depends(get_db)):
    if req.language not in LANG_EXT_MAP.values():
        raise HTTPException(400, f"Unsupported language: {req.language}")
    result = analyze(req.code, req.language, req.filename or "untitled")
    run_id = _persist(db, result, req.code)
    result["id"] = run_id
    return result


@app.post("/api/analyze/batch")
async def analyze_batch(files: List[UploadFile] = File(...), db: Session = Depends(get_db)):
    """Analyze multiple uploaded files (a whole project) in one call."""
    results = []
    for f in files:
        content = (await f.read()).decode("utf-8", errors="replace")
        language = guess_language(f.filename)
        result = analyze(content, language, f.filename)
        run_id = _persist(db, result, content)
        result["id"] = run_id
        results.append(result)
    avg_score = round(sum(r["score"] for r in results) / len(results)) if results else 0
    return {"files": results, "summary": {"file_count": len(results), "average_score": avg_score}}


@app.get("/api/history", response_model=List[HistoryEntry])
def get_history(db: Session = Depends(get_db), limit: int = 100):
    runs = db.query(AnalysisRun).order_by(AnalysisRun.id.desc()).limit(limit).all()
    return [
        HistoryEntry(
            id=r.id, timestamp=r.timestamp.isoformat(), filename=r.filename,
            language=r.language, score=r.score, loc=r.loc,
            counts=json.loads(r.counts_json),
        )
        for r in reversed(runs)
    ]


@app.get("/api/history/{run_id}", response_model=AnalyzeResponse)
def get_history_detail(run_id: int, db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
    if not run:
        raise HTTPException(404, "Analysis run not found")
    return AnalyzeResponse(
        id=run.id, language=run.language, filename=run.filename, score=int(run.score),
        counts=json.loads(run.counts_json), sub_scores=json.loads(run.sub_scores_json),
        metrics=dict(loc=run.loc, fn_count=0, doc_ratio=0, max_line_length=0),
        issues=json.loads(run.issues_json),
    )


@app.delete("/api/history")
def clear_history(db: Session = Depends(get_db)):
    db.query(AnalysisRun).delete()
    db.commit()
    return {"cleared": True}


@app.get("/api/export/{run_id}/json")
def export_json(run_id: int, db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
    if not run:
        raise HTTPException(404, "Analysis run not found")
    payload = {
        "filename": run.filename, "language": run.language, "score": run.score,
        "loc": run.loc, "counts": json.loads(run.counts_json),
        "sub_scores": json.loads(run.sub_scores_json), "issues": json.loads(run.issues_json),
        "timestamp": run.timestamp.isoformat(),
    }
    buf = io.BytesIO(json.dumps(payload, indent=2).encode())
    return StreamingResponse(buf, media_type="application/json", headers={
        "Content-Disposition": f'attachment; filename="codescope-report-{run_id}.json"'
    })


@app.get("/api/export/{run_id}/csv")
def export_csv(run_id: int, db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
    if not run:
        raise HTTPException(404, "Analysis run not found")
    issues = json.loads(run.issues_json)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["line", "severity", "category", "title", "confidence", "reason", "fix"])
    for i in issues:
        writer.writerow([i["line"], i["severity"], i["category"], i["title"], f'{i["confidence"]}%', i["reason"], i["fix"]])
    mem = io.BytesIO(buf.getvalue().encode())
    return StreamingResponse(mem, media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="codescope-issues-{run_id}.csv"'
    })
