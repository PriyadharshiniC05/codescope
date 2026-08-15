import re
from . import rules as rule_engine
from . import structural
from . import python_ast
from ..scoring import compute_score, compute_sub_scores

SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}

FN_COUNT_RE = re.compile(r"\bdef\s+\w+\s*\(|\bfunction\s+\w+\s*\(|\b\w+\s*\([^;{]*\)\s*\{")
COMMENT_RE = re.compile(r"^\s*(#|//|/\*|\*)")


def _metrics(lines: list[str], code: str) -> dict:
    loc = sum(1 for l in lines if l.strip())
    fn_count = len(FN_COUNT_RE.findall(code))
    comment_lines = sum(1 for l in lines if COMMENT_RE.match(l))
    doc_ratio = round((comment_lines / loc) * 100) if loc else 0
    max_line = max((len(l) for l in lines), default=0)
    return dict(loc=loc, fn_count=fn_count, doc_ratio=doc_ratio, max_line_length=max_line)


def analyze(code: str, language: str, filename: str = "untitled") -> dict:
    lines = code.split("\n")
    issues: list[dict] = []

    if language == "python":
        issues += python_ast.analyze(code, lines)
        # if there was a hard syntax error, AST layer already returned early;
        # regex/structural rules can still run for extra surface-level signal.
        issues += rule_engine.run_line_rules(lines, language)
        issues += structural.analyze_structure(lines, language, skip_python_exclusive=True)
    else:
        issues += rule_engine.run_line_rules(lines, language)
        issues += structural.analyze_structure(lines, language, skip_python_exclusive=False)

    # de-dupe by (line, title) in case AST + regex both caught the same thing
    seen = set()
    deduped = []
    for iss in issues:
        key = (iss["line"], iss["title"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(iss)
    issues = deduped

    issues.sort(key=lambda i: (-SEVERITY_ORDER.get(i["severity"], 0), i["line"]))

    metrics = _metrics(lines, code)
    score, counts = compute_score(issues)
    sub_scores = compute_sub_scores(issues, metrics)

    return dict(
        filename=filename,
        language=language,
        score=score,
        counts=counts,
        sub_scores=sub_scores,
        metrics=metrics,
        issues=issues,
    )
