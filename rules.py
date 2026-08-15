"""
Layer 1 of the analysis pipeline: language-portable pattern rules.

Each rule is a dict:
  id, category (security|bug|quality), severity, confidence (rule precision,
  not an ML score), languages (list), pattern (compiled regex, tested against
  each line), title, reason, risk, fix.

Optional:
  prev_pattern - if set, the rule only fires when the *previous* line matches
                 this pattern too (used for e.g. bare `except:` followed by `pass`).
"""
import re

ALL_LANGS = ["python", "javascript", "java", "c", "cpp"]

RULES = [
    # ---------------- SECURITY ----------------
    dict(
        id="sql-injection", category="security", severity="critical", confidence=94,
        languages=ALL_LANGS,
        pattern=re.compile(r"(SELECT|INSERT|UPDATE|DELETE)\b.{0,80}(\+|%s|\bformat\(|f[\"'])", re.I),
        extra=re.compile(r"[\"'].*(SELECT|INSERT|UPDATE|DELETE)", re.I),
        title="Possible SQL Injection Vulnerability",
        reason="User-controlled or dynamic data appears to be concatenated directly into a SQL query string.",
        risk="An attacker may manipulate the query to read, modify, or delete unauthorized data.",
        fix="Use parameterized queries / prepared statements, e.g. cursor.execute(query, (param,)).",
    ),
    dict(
        id="hardcoded-secret", category="security", severity="high", confidence=97,
        languages=ALL_LANGS,
        pattern=re.compile(r"\b(password|passwd|pwd|api[_-]?key|secret|token)\b\s*(=|:)\s*[\"'][^\"']{3,}[\"']", re.I),
        exclude=re.compile(r"getenv|process\.env|os\.environ|System\.getenv", re.I),
        title="Hardcoded Credential or Secret",
        reason="A password, API key, or secret token is embedded directly in the source code.",
        risk="Anyone with source access (including via version control history) can read the credential.",
        fix='Load secrets from environment variables or a secrets manager, e.g. os.getenv("DB_PASSWORD").',
    ),
    dict(
        id="command-injection", category="security", severity="critical", confidence=92,
        languages=ALL_LANGS,
        pattern=re.compile(r"\b(os\.system|subprocess\.(call|Popen|run)|exec\(|eval\(|Runtime\.getRuntime\(\)\.exec|child_process|popen|system\()", re.I),
        title="Unsafe Use of System Command / Dynamic Execution",
        reason="The code executes a system command or dynamic code, potentially with unsanitized input.",
        risk="If any part of the command is influenced by user input, an attacker can inject arbitrary commands.",
        fix="Avoid shell execution of dynamic strings; use safe APIs with argument lists and allow-lists; never eval/exec raw user input.",
    ),
    dict(
        id="unsafe-deserialize", category="security", severity="high", confidence=90,
        languages=["python", "java"],
        pattern=re.compile(r"pickle\.loads|yaml\.load\((?!.*SafeLoader)|ObjectInputStream"),
        title="Insecure Deserialization",
        reason="Deserializing untrusted data with an unsafe loader can execute arbitrary code.",
        risk="A malicious payload could achieve remote code execution when deserialized.",
        fix="Use safe deserialization (yaml.safe_load, json, or validated schemas); never unpickle untrusted input.",
    ),
    dict(
        id="xss", category="security", severity="high", confidence=88,
        languages=["javascript"],
        pattern=re.compile(r"\.innerHTML\s*=|document\.write\("),
        title="Cross-Site Scripting (XSS) Pattern",
        reason="Untrusted data may be written directly into the DOM without sanitization.",
        risk="An attacker could inject a script that runs in another user's browser session.",
        fix="Use textContent, a sanitizer library (e.g. DOMPurify), or an auto-escaping template system.",
    ),
    dict(
        id="weak-crypto", category="security", severity="medium", confidence=93,
        languages=ALL_LANGS,
        pattern=re.compile(r"\b(MD5|SHA1|SHA-1|DES)\b", re.I),
        title="Weak Cryptographic Algorithm",
        reason="MD5 / SHA-1 / DES are considered cryptographically broken for security purposes.",
        risk="Weak hashing/encryption can be brute-forced or collided, undermining integrity or confidentiality.",
        fix="Use SHA-256+ for hashing and a vetted modern cipher (e.g. AES-GCM); use bcrypt/argon2 for passwords.",
    ),
    dict(
        id="insecure-random", category="security", severity="medium", confidence=85,
        languages=["python", "javascript", "java"],
        pattern=re.compile(r"(Math\.random\(\)|\brandom\.random\(\))"),
        extra=re.compile(r"(token|session|password|secret|otp|nonce)", re.I),
        title="Insecure Random Source for Security-Sensitive Value",
        reason="A non-cryptographic random generator is used to create a security-sensitive value.",
        risk="Predictable tokens/session IDs may be guessed or brute-forced.",
        fix="Use a cryptographically secure generator: secrets.token_hex() (Python) or crypto.randomBytes() (Node).",
    ),
    dict(
        id="debug-mode", category="security", severity="medium", confidence=90,
        languages=["python"],
        pattern=re.compile(r"debug\s*=\s*True"),
        title="Debug Mode Enabled",
        reason="Debug mode is enabled, which can expose stack traces, source paths, or an interactive debugger.",
        risk="In production this can leak internal application details to attackers.",
        fix="Disable debug mode in production; drive it from an environment-specific config flag.",
    ),
    dict(
        id="unsafe-chmod", category="security", severity="medium", confidence=91,
        languages=["python", "c", "cpp"],
        pattern=re.compile(r"chmod\s*\(?.*0?777|chmod\s+777"),
        title="Overly Permissive File Permissions",
        reason="The file/directory permission mode grants read, write, and execute to all users.",
        risk="Any local user or compromised process could read or tamper with the file.",
        fix="Grant minimum required permissions, e.g. 0o600 or 0o644, scoped to the owning user/group.",
    ),
    dict(
        id="strcpy-overflow", category="security", severity="critical", confidence=90,
        languages=["c", "cpp"],
        pattern=re.compile(r"\b(strcpy|strcat|gets|sprintf)\s*\("),
        title="Unsafe Buffer Function",
        reason="This function does not bound-check its output buffer.",
        risk="Input longer than the destination buffer causes a buffer overflow.",
        fix="Use bounded variants (strncpy, strncat, fgets, snprintf) and validate lengths explicitly.",
    ),
    dict(
        id="format-string-printf", category="security", severity="high", confidence=87,
        languages=["c", "cpp"],
        pattern=re.compile(r"printf\s*\(\s*[a-zA-Z_][\w]*\s*\)"),
        title="Format String Vulnerability",
        reason="A variable is passed as the format argument to printf instead of a fixed format string.",
        risk="Attacker-controlled format specifiers can crash the program or leak/overwrite memory.",
        fix='Always use a literal format string, e.g. printf("%s", input);',
    ),

    # ---------------- BUGS ----------------
    dict(
        id="mutable-default-arg", category="bug", severity="medium", confidence=93,
        languages=["python"],
        pattern=re.compile(r"def\s+\w+\s*\([^)]*=\s*(\[\]|\{\})"),
        title="Mutable Default Argument",
        reason="A list or dict is used as a default argument value.",
        risk="The same mutable object is shared across all calls, leaking state between invocations.",
        fix="Use None as the default and initialize the mutable value inside the function body.",
    ),
    dict(
        id="none-eq", category="bug", severity="low", confidence=96,
        languages=["python"],
        pattern=re.compile(r"==\s*None|None\s*=="),
        title="Comparison to None Using ==",
        reason="== invokes __eq__ and can be overridden, unlike identity comparison.",
        risk="For objects with custom equality, '== None' may not behave as expected.",
        fix="Use 'is None' / 'is not None' instead of '== None'.",
    ),
    dict(
        id="loose-equality", category="bug", severity="low", confidence=90,
        languages=["javascript"],
        pattern=re.compile(r"[^=!]==[^=]|[^=!]!=[^=]"),
        title="Loose Equality Operator",
        reason="==/!= perform type coercion before comparing, which can produce surprising results.",
        risk="Values of different types may compare as equal unexpectedly (e.g. 0 == \"\").",
        fix="Use strict equality === / !== unless coercion is explicitly intended.",
    ),
    dict(
        id="infinite-loop", category="bug", severity="medium", confidence=80,
        languages=ALL_LANGS,
        pattern=re.compile(r"while\s*\(\s*(true|1)\s*\)|while\s+True\s*:", re.I),
        title="Potential Infinite Loop",
        reason="The loop condition is always true; no break condition is visible on this line.",
        risk="If the body never reaches a break/return, the program will hang or spin the CPU.",
        fix="Confirm there is a reachable break/return, or use a condition reflecting the real exit criteria.",
    ),
    dict(
        id="empty-catch", category="bug", severity="medium", confidence=88,
        languages=["javascript", "java", "c", "cpp"],
        pattern=re.compile(r"catch\s*\([^)]*\)\s*\{\s*\}"),
        title="Empty Catch Block",
        reason="An exception is caught but the block does nothing with it.",
        risk="Errors are silently discarded, hiding real failures from developers and users.",
        fix="Log the error at minimum, or handle it with a meaningful fallback.",
    ),
    dict(
        id="todo-left", category="bug", severity="info", confidence=99,
        languages=ALL_LANGS,
        pattern=re.compile(r"\b(TODO|FIXME|XXX)\b"),
        title="Unresolved TODO / FIXME Marker",
        reason="A TODO/FIXME comment marks incomplete or known-imperfect work.",
        risk="Low risk on its own, but indicates a known gap that may ship unintentionally.",
        fix="Resolve before release, or file a tracked issue and reference it in the comment.",
    ),
    dict(
        id="console-debug", category="bug", severity="info", confidence=96,
        languages=["javascript"],
        pattern=re.compile(r"console\.(log|debug)\("),
        title="Debug Statement Left In Code",
        reason="A console.log/debug call is present outside of test code.",
        risk="Debug output can leak internal data and adds noise in production logs.",
        fix="Remove debug statements or use a logging library gated by log level.",
    ),
    dict(
        id="unclosed-file", category="bug", severity="medium", confidence=82,
        languages=["python"],
        pattern=re.compile(r"=\s*open\s*\("),
        exclude=re.compile(r"with\s+open"),
        title="File Opened Without Context Manager",
        reason="open() is used without a 'with' block to guarantee the file handle is closed.",
        risk="If an exception occurs before an explicit close(), the file descriptor leaks.",
        fix="Use 'with open(path) as f:' so the file is closed automatically, even on error.",
    ),
    dict(
        id="malloc-no-free-hint", category="bug", severity="medium", confidence=70,
        languages=["c"],
        pattern=re.compile(r"=\s*malloc\s*\("),
        title="Manual Allocation - Verify Matching free()",
        reason="Memory is allocated with malloc(); this pattern requires a corresponding free() on every path.",
        risk="Missing or path-dependent free() calls lead to memory leaks.",
        fix="Ensure every malloc has a matching free on all exit paths, or use a scope-based helper.",
    ),
    dict(
        id="new-no-delete-hint", category="bug", severity="medium", confidence=68,
        languages=["cpp"],
        pattern=re.compile(r"=\s*new\s+\w+"),
        title="Raw new - Prefer RAII / Smart Pointers",
        reason="Raw 'new' requires a matching 'delete' on every code path, including exceptions.",
        risk="Easy to introduce memory leaks or double-frees as the function grows.",
        fix="Prefer std::unique_ptr / std::shared_ptr, which free memory automatically via RAII.",
    ),

    # ---------------- QUALITY ----------------
    dict(
        id="long-line", category="quality", severity="info", confidence=99,
        languages=ALL_LANGS,
        pattern=None,  # handled specially (length check, not regex)
        title="Line Exceeds Recommended Length",
        reason="This line is longer than 120 characters.",
        risk="Long lines hurt readability and make diffs/code review harder.",
        fix="Wrap or refactor the line to stay within your team's line-length convention (79-120 chars).",
    ),
]

# rules that require the PREVIOUS line to match a pattern (e.g. except: / pass)
CONTEXT_RULES = [
    dict(
        id="except-pass", category="bug", severity="medium", confidence=92,
        languages=["python"],
        pattern=re.compile(r"^\s*pass\s*$"),
        prev_pattern=re.compile(r"except\b"),
        title="Exception Silently Swallowed",
        reason="An exception is caught and then ignored with 'pass', with no logging or handling.",
        risk="Failures disappear silently, making production issues very difficult to trace.",
        fix="At minimum, log the exception; ideally handle it meaningfully or re-raise it.",
    ),
]


def run_line_rules(lines: list[str], language: str) -> list[dict]:
    issues = []
    for rule in RULES:
        if language not in rule["languages"]:
            continue
        for idx, line in enumerate(lines):
            if rule["id"] == "long-line":
                matched = len(line) > 120
            else:
                matched = bool(rule["pattern"].search(line))
                if matched and rule.get("extra") and not rule["extra"].search(line):
                    matched = False
                if matched and rule.get("exclude") and rule["exclude"].search(line):
                    matched = False
            if matched:
                issues.append(_build_issue(rule, idx + 1, line))

    for rule in CONTEXT_RULES:
        if language not in rule["languages"]:
            continue
        for idx, line in enumerate(lines):
            if idx == 0:
                continue
            if rule["pattern"].match(line) and rule["prev_pattern"].search(lines[idx - 1]):
                issues.append(_build_issue(rule, idx + 1, line))

    return issues


def _build_issue(rule: dict, line_no: int, line_text: str) -> dict:
    return dict(
        id=f"{rule['id']}-{line_no}",
        category=rule["category"],
        severity=rule["severity"],
        confidence=rule["confidence"],
        line=line_no,
        title=rule["title"],
        description=line_text.strip()[:100],
        reason=rule["reason"],
        risk=rule.get("risk"),
        fix=rule["fix"],
        code_line=line_text,
        source="rule",
    )
