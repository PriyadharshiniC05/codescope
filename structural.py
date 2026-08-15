"""
Layer 2 of the pipeline: whole-file structural analysis.

For Python, the stronger checks (unused vars, unreachable code, cyclomatic
complexity, mutable defaults) are done with the real `ast` module in
python_ast.py instead - this module only contributes nesting depth and
duplicate-code detection for Python. For JS/Java/C/C++, this module is the
sole source of those structural checks, using indentation/brace heuristics
since no parser is available for those languages here.
"""
import re

FN_START_RE = {
    "python": re.compile(r"^\s*def\s+(\w+)\s*\("),
    "default": re.compile(r"\b(?:function\s+(\w+)|(\w+)\s*\([^;{]*\)\s*\{)"),
}
FN_SIGNATURE_HINT = re.compile(
    r"def |function |void |int |String |public |private |static |double |float |boolean |char \*?"
)
DECISION_RE = re.compile(r"\b(if|elif|else if|for|while|case|catch|except)\b|&&|\|\|")


def _indent_of(line: str) -> int:
    stripped = line.lstrip(" \t")
    prefix = line[: len(line) - len(stripped)]
    return len(prefix.replace("\t", "    "))


def _max_nesting_depth(lines: list[str], language: str) -> int:
    max_depth = 0
    if language == "python":
        stack = [0]
        for line in lines:
            if not line.strip() or line.strip().startswith("#"):
                continue
            ind = _indent_of(line)
            while len(stack) > 1 and ind < stack[-1]:
                stack.pop()
            if ind > stack[-1]:
                stack.append(ind)
            max_depth = max(max_depth, len(stack) - 1)
    else:
        depth = 0
        for line in lines:
            for ch in line:
                if ch == "{":
                    depth += 1
                    max_depth = max(max_depth, depth)
                elif ch == "}":
                    depth = max(0, depth - 1)
    return max_depth


def _find_functions(lines: list[str], language: str):
    fn_re = FN_START_RE["python"] if language == "python" else FN_START_RE["default"]
    bounds = []
    for idx, line in enumerate(lines):
        if fn_re.search(line) and FN_SIGNATURE_HINT.search(line):
            m = re.search(r"\w+\s*\(", line)
            name = m.group(0).replace("(", "").strip() if m else "?"
            bounds.append((idx, name))
    return bounds


def _complexity_and_length_issues(lines: list[str], language: str) -> list[dict]:
    issues = []
    bounds = _find_functions(lines, language)
    for i, (start, name) in enumerate(bounds):
        end = bounds[i + 1][0] if i + 1 < len(bounds) else len(lines)
        body = "\n".join(lines[start:end])
        complexity = len(DECISION_RE.findall(body)) + 1
        body_len = end - start
        if complexity > 10:
            issues.append(dict(
                id=f"complexity-{start}", category="quality",
                severity="high" if complexity > 15 else "medium", confidence=88, line=start + 1,
                title=f'High Cyclomatic Complexity in "{name}"',
                description=f"Estimated cyclomatic complexity is {complexity} (recommended: <=10).",
                reason="The function has many independent decision paths (branches, loops, conditions).",
                risk="High-complexity functions are harder to test exhaustively and more bug-prone.",
                fix="Break the function into smaller, single-purpose functions; use early returns to flatten nested conditionals.",
                code_line=lines[start], source="structural",
            ))
        if body_len > 50:
            issues.append(dict(
                id=f"long-fn-{start}", category="quality", severity="low", confidence=90, line=start + 1,
                title=f'Long Function: "{name}"',
                description=f"This function spans approximately {body_len} lines (recommended: <=50).",
                reason="Long functions typically do more than one job, making them harder to test and reuse.",
                risk="Reduces readability and increases the surface area for defects.",
                fix="Split into smaller functions, each with a single, clearly named responsibility.",
                code_line=lines[start], source="structural",
            ))
    return issues


def _duplicate_blocks(lines: list[str]) -> list[dict]:
    issues = []
    seen = {}
    for i in range(len(lines) - 2):
        chunk_lines = [lines[i].strip(), lines[i + 1].strip(), lines[i + 2].strip()]
        chunk = "\n".join(chunk_lines)
        if len("".join(chunk_lines)) < 20:
            continue
        if chunk in seen:
            issues.append(dict(
                id=f"dup-{i}", category="quality", severity="low", confidence=75, line=i + 1,
                title="Duplicate Code Block",
                description=f"This 3-line block closely matches code starting at line {seen[chunk] + 1}.",
                reason="Repeated code increases maintenance cost - a fix in one copy is easy to miss in the other.",
                risk="Bugs and inconsistencies accumulate when duplicated logic diverges over time.",
                fix="Extract the shared logic into a single reusable function.",
                code_line=lines[i], source="structural",
            ))
        else:
            seen[chunk] = i
    return issues


def _unused_variables(lines: list[str], language: str) -> list[dict]:
    """Regex heuristic - used for non-Python languages. Python has a precise
    ast-based version in python_ast.py."""
    issues = []
    decl_re = re.compile(r"\b(?:var|let|const|int|double|float|boolean|String|char\s*\*?|bool)\s+([a-zA-Z_]\w*)\s*=")
    skip = {"i", "j", "k", "_", "self", "this", "e", "err"}
    full_text = "\n".join(lines)
    for idx, line in enumerate(lines):
        m = decl_re.search(line)
        if not m:
            continue
        name = m.group(1)
        if name in skip:
            continue
        count = len(re.findall(rf"\b{re.escape(name)}\b", full_text))
        if count <= 1:
            issues.append(dict(
                id=f"unused-{idx}", category="bug", severity="low", confidence=78, line=idx + 1,
                title=f'Unused Variable "{name}"',
                description=f'"{name}" is declared but never referenced again.',
                reason="The variable is assigned a value that is never read.",
                risk="Usually harmless, but can indicate incomplete implementation or leftover debugging code.",
                fix="Remove the unused variable, or use it where intended.",
                code_line=line, source="structural",
            ))
    return issues


def _unreachable_code(lines: list[str], language: str) -> list[dict]:
    """Regex/indent heuristic - used for non-Python languages."""
    issues = []
    is_brace = True
    for idx, line in enumerate(lines):
        if not re.match(r"^\s*(return|break|continue|throw)\b", line):
            continue
        ind = _indent_of(line)
        for j in range(idx + 1, len(lines)):
            nxt = lines[j]
            if not nxt.strip():
                continue
            next_ind = _indent_of(nxt)
            if nxt.strip().startswith("}"):
                break
            if re.match(r"^\s*(else|catch|finally)\b", nxt):
                break
            if next_ind < ind:
                break
            issues.append(dict(
                id=f"unreachable-{idx}", category="bug", severity="medium", confidence=72, line=j + 1,
                title="Unreachable Code",
                description=f"Code on this line follows a {line.strip().split()[0]} statement and will never execute.",
                reason="Control flow exits the block before this statement can run.",
                risk="Dead code confuses maintainers and may hide a logic mistake.",
                fix="Remove the unreachable statement, or move it before the exiting statement if it was meant to run.",
                code_line=nxt, source="structural",
            ))
            break
    return issues


def analyze_structure(lines: list[str], language: str, skip_python_exclusive: bool = False) -> list[dict]:
    """
    skip_python_exclusive=True is used for Python files, where unused-var,
    unreachable-code, and complexity are instead computed precisely via AST
    (see python_ast.py) - only nesting depth and duplication run here.
    """
    issues = []

    max_depth = _max_nesting_depth(lines, language)
    if max_depth > 4:
        issues.append(dict(
            id="deep-nesting", category="quality",
            severity="high" if max_depth > 6 else "medium", confidence=85, line=1,
            title="Excessive Nesting Depth",
            description=f"Maximum nesting depth of {max_depth} detected across the file.",
            reason="Deeply nested blocks are hard to read, test, and reason about.",
            risk="Increases cognitive load and the chance of logic errors in deeply nested branches.",
            fix="Extract nested blocks into well-named helper functions, or use guard clauses to flatten the structure.",
            code_line="", source="structural",
        ))

    issues += _duplicate_blocks(lines)

    if not skip_python_exclusive:
        issues += _complexity_and_length_issues(lines, language)
        issues += _unused_variables(lines, language)
        issues += _unreachable_code(lines, language)

    return issues
