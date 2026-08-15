from pydantic import BaseModel
from typing import Optional, List, Dict


class AnalyzeRequest(BaseModel):
    code: str
    language: str
    filename: Optional[str] = "untitled"


class Issue(BaseModel):
    id: str
    category: str          # security | bug | quality
    severity: str           # critical | high | medium | low | info
    confidence: int         # 0-100, rule precision estimate (not an ML score)
    line: int
    title: str
    description: str
    reason: str
    risk: Optional[str] = None
    fix: str
    code_line: Optional[str] = None
    source: str = "rule"    # rule | ast | structural


class Metrics(BaseModel):
    loc: int
    fn_count: int
    doc_ratio: int
    max_line_length: int


class SubScores(BaseModel):
    bugs: float
    security: float
    maintainability: float
    readability: float
    performance: float


class AnalyzeResponse(BaseModel):
    id: Optional[int] = None
    language: str
    filename: str
    score: int
    counts: Dict[str, int]
    sub_scores: SubScores
    metrics: Metrics
    issues: List[Issue]


class HistoryEntry(BaseModel):
    id: int
    timestamp: str
    filename: str
    language: str
    score: float
    loc: int
    counts: Dict[str, int]
