"""
Layer 3 (Python only): genuine AST-based analysis using the standard library
`ast` module. This is materially more accurate than regex heuristics because
it understands actual program structure - real scoping, real block
boundaries, and real syntax errors - not just text patterns.
"""
import ast


def _line_text(lines: list[str], lineno: int) -> str:
    if 1 <= lineno <= len(lines):
        return lines[lineno - 1]
    return ""


def analyze(code: str, lines: list[str]) -> list[dict]:
    issues = []

    # ---- 1. Real syntax error detection ----
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        issues.append(dict(
            id=f"syntax-error-{e.lineno or 1}", category="bug", severity="critical", confidence=100,
            line=e.lineno or 1,
            title="Syntax Error",
            description=str(e.msg),
            reason=f"The Python parser could not parse the file: {e.msg}.",
            risk="The program cannot run at all until this is fixed.",
            fix="Fix the syntax at the indicated line (and check the line just before it).",
            code_line=_line_text(lines, e.lineno or 1), source="ast",
        ))
        return issues  # can't do further AST analysis on invalid syntax

    # ---- 2. Bare except / except Exception: pass ----
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            if node.type is None:
                issues.append(dict(
                    id=f"bare-except-{node.lineno}", category="bug", severity="medium", confidence=97,
                    line=node.lineno,
                    title="Bare Except Clause",
                    description="except: with no exception type.",
                    reason="Catching all exceptions with a bare 'except:' hides programming errors and system-exit signals.",
                    risk="Real bugs (TypeError, KeyboardInterrupt, SystemExit) get silently swallowed.",
                    fix="Catch a specific exception type, e.g. 'except ValueError as e:', and handle or log it.",
                    code_line=_line_text(lines, node.lineno), source="ast",
                ))
            body_is_pass = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
            if body_is_pass:
                issues.append(dict(
                    id=f"except-pass-{node.lineno}", category="bug", severity="medium", confidence=95,
                    line=node.body[0].lineno,
                    title="Exception Silently Swallowed",
                    description="Exception caught and ignored with 'pass'.",
                    reason="The exception handler does nothing - no logging, no recovery, no re-raise.",
                    risk="Failures disappear silently, making production issues very difficult to trace.",
                    fix="At minimum, log the exception; ideally handle it meaningfully or re-raise it.",
                    code_line=_line_text(lines, node.body[0].lineno), source="ast",
                ))

    # ---- 3. Mutable default arguments ----
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in node.args.defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append(dict(
                        id=f"mutable-default-{node.lineno}", category="bug", severity="medium", confidence=98,
                        line=node.lineno,
                        title="Mutable Default Argument",
                        description=f'Function "{node.name}" uses a mutable default argument.',
                        reason="A list/dict/set default is created once and shared across all calls.",
                        risk="State leaks between unrelated calls to the function, causing hard-to-find bugs.",
                        fix="Use None as the default and initialize the mutable value inside the function body.",
                        code_line=_line_text(lines, node.lineno), source="ast",
                    ))

    # ---- 4. Unreachable code (precise: statements after return/raise/break/continue in the same block) ----
    def check_block(body):
        for i, stmt in enumerate(body):
            if isinstance(stmt, (ast.Return, ast.Raise, ast.Break, ast.Continue)) and i + 1 < len(body):
                nxt = body[i + 1]
                issues.append(dict(
                    id=f"unreachable-{nxt.lineno}", category="bug", severity="medium", confidence=99,
                    line=nxt.lineno,
                    title="Unreachable Code",
                    description="This statement can never execute.",
                    reason=f"Control flow always exits this block via {type(stmt).__name__} on line {stmt.lineno}.",
                    risk="Dead code confuses maintainers and may hide a logic mistake (e.g. misplaced statement).",
                    fix="Remove the unreachable statement, or move it before the exiting statement if it was meant to run.",
                    code_line=_line_text(lines, nxt.lineno), source="ast",
                ))
                break  # only flag the first unreachable statement per block
            # recurse into nested blocks
            for field in ("body", "orelse", "finalbody"):
                nested = getattr(stmt, field, None)
                if nested:
                    check_block(nested)
            if hasattr(stmt, "handlers"):
                for h in stmt.handlers:
                    check_block(h.body)

    check_block(tree.body)

    # ---- 5. Unused variables (module + function scope, simple assign-vs-load count) ----
    skip_names = {"_", "self", "cls"}

    def scan_scope(body, scope_label):
        assigned = {}
        used = set()

        class Visitor(ast.NodeVisitor):
            def visit_Name(self, n):
                if isinstance(n.ctx, ast.Store):
                    if n.id not in skip_names:
                        assigned.setdefault(n.id, n.lineno)
                elif isinstance(n.ctx, ast.Load):
                    used.add(n.id)
                self.generic_visit(n)

            def visit_FunctionDef(self, n):
                # don't descend into nested functions here; they get their own scope pass
                pass

            def visit_AsyncFunctionDef(self, n):
                pass

        for stmt in body:
            Visitor().visit(stmt)

        for name, lineno in assigned.items():
            if name not in used:
                issues.append(dict(
                    id=f"unused-{lineno}-{name}", category="bug", severity="low", confidence=90,
                    line=lineno,
                    title=f'Unused Variable "{name}"',
                    description=f'"{name}" is assigned in {scope_label} but never read.',
                    reason="The variable is assigned a value that is never referenced afterward.",
                    risk="Usually harmless, but can indicate incomplete implementation or leftover debugging code.",
                    fix=f'Remove the unused variable "{name}", or use it where intended.',
                    code_line=_line_text(lines, lineno), source="ast",
                ))

    scan_scope(tree.body, "module scope")
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            scan_scope(node.body, f'function "{node.name}"')

    # ---- 6. Cyclomatic complexity (real: counts decision nodes per function) ----
    DECISION_TYPES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try,
                       ast.With, ast.AsyncWith, ast.BoolOp, ast.comprehension)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            complexity = 1
            body_lines = 0
            for sub in ast.walk(node):
                if isinstance(sub, DECISION_TYPES):
                    complexity += 1
                if isinstance(sub, ast.ExceptHandler):
                    complexity += 1
            if hasattr(node, "end_lineno") and node.end_lineno:
                body_lines = node.end_lineno - node.lineno
            if complexity > 10:
                issues.append(dict(
                    id=f"complexity-{node.lineno}", category="quality",
                    severity="high" if complexity > 15 else "medium", confidence=95, line=node.lineno,
                    title=f'High Cyclomatic Complexity in "{node.name}"',
                    description=f"Cyclomatic complexity is {complexity} (recommended: <=10).",
                    reason="The function has many independent decision paths (branches, loops, exception handlers).",
                    risk="High-complexity functions are harder to test exhaustively and more bug-prone.",
                    fix="Break the function into smaller, single-purpose functions; use early returns to flatten nested conditionals.",
                    code_line=_line_text(lines, node.lineno), source="ast",
                ))
            if body_lines > 50:
                issues.append(dict(
                    id=f"long-fn-{node.lineno}", category="quality", severity="low", confidence=95, line=node.lineno,
                    title=f'Long Function: "{node.name}"',
                    description=f"This function spans {body_lines} lines (recommended: <=50).",
                    reason="Long functions typically do more than one job, making them harder to test and reuse.",
                    risk="Reduces readability and increases the surface area for defects.",
                    fix="Split into smaller functions, each with a single, clearly named responsibility.",
                    code_line=_line_text(lines, node.lineno), source="ast",
                ))

    # ---- 7. Missing docstrings on public functions/classes ----
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name.startswith("_"):
                continue
            has_doc = (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(getattr(node.body[0], "value", None), ast.Constant)
                and isinstance(node.body[0].value.value, str)
            )
            if not has_doc:
                kind = "class" if isinstance(node, ast.ClassDef) else "function"
                issues.append(dict(
                    id=f"missing-doc-{node.lineno}", category="quality", severity="info", confidence=100,
                    line=node.lineno,
                    title=f'Missing Docstring on {kind} "{node.name}"',
                    description=f'Public {kind} "{node.name}" has no docstring.',
                    reason="Public API elements without docstrings are harder for other developers to use correctly.",
                    risk="Reduces maintainability and onboarding speed for new contributors.",
                    fix='Add a docstring describing purpose, parameters, and return value, e.g. """Does X, returns Y."""',
                    code_line=_line_text(lines, node.lineno), source="ast",
                ))

    return issues
