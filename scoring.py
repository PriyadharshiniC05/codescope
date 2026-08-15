"""
Turns a list of detected issues into:
  - a 0-100 overall quality score
  - five 0-10 sub-scores (bugs, security, maintainability, readability, performance)

This is a transparent, deterministic heuristic - NOT a trained model. Weights
are documented here so scores are explainable and tunable.
"""

SEVERITY_WEIGHT = {
    "critical": 25,
    "high": 15,
    "medium": 8,
    "low": 3,
    "info": 1,
}


def compute_score(issues: list[dict]) -> tuple[int, dict]:
    """Returns (overall_score, counts_by_severity)."""
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
    score = 100
    for issue in issues:
        sev = issue["severity"]
        counts[sev] = counts.get(sev, 0) + 1
        score -= SEVERITY_WEIGHT.get(sev, 0)
    score = max(0, min(100, round(score)))
    return score, counts


def compute_sub_scores(issues: list[dict], metrics: dict) -> dict:
    cat_counts = {"security": 0, "bug": 0, "quality": 0}
    long_lines = 0
    complexity_hits = 0
    for issue in issues:
        cat_counts[issue["category"]] = cat_counts.get(issue["category"], 0) + 1
        if issue["id"].startswith("long-line"):
            long_lines += 1
        if "complexity" in issue["id"] or "nesting" in issue["id"]:
            complexity_hits += 1

    doc_ratio = metrics.get("doc_ratio", 0)

    sub = {
        "bugs": max(0, 10 - cat_counts["bug"] * 1.2),
        "security": max(0, 10 - cat_counts["security"] * 1.8),
        "maintainability": max(0, 10 - cat_counts["quality"] * 1.0 - (1 if doc_ratio < 5 else 0)),
        "readability": max(0, 10 - long_lines * 0.5),
        "performance": max(0, 10 - complexity_hits * 1.5),
    }
    return {k: round(v, 1) for k, v in sub.items()}
