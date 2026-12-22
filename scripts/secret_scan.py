"""Fallback secret check for the pre-commit hook when gitleaks is not installed (Website 1, Phase 2).

Reads NUL-separated staged paths on stdin, scans their STAGED content (git show :path) with the same patterns as
.gitleaks.toml and exits 1 on a hit. Prints only the file and rule, never the secret itself.
"""
import re
import subprocess
import sys

PATTERNS = {
    "google-api-key": re.compile(rb"AIza[0-9A-Za-z\-_]{35}"),
    "google-aq-key": re.compile(rb"\bAQ\.[0-9A-Za-z\-_]{40,}"),
    "anthropic-api-key": re.compile(rb"sk-ant-[0-9A-Za-z\-_]{20,}"),
    "postgres-url-with-password": re.compile(rb"postgres(?:ql)?://[^:\s/]+:[^@\s]{6,}@[^\s'\"]+"),
    "private-key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "oauth-client-secret": re.compile(rb"(?i)(?:GOOGLE|GITHUB|FACEBOOK)_CLIENT_SECRET\s*[=:]\s*['\"]?[0-9A-Za-z\-_]{16,}"),
}
BLOCKED_NAMES = re.compile(r"(^|/)(\.env(\.[^/]*)?|[^/]*\.local\.txt|instance/.*)$")
SKIP = re.compile(r"(^|/)(\.env\.example|node_modules/|dist/|_backup[^/]*/|output/|data/rag_index/)")


def main() -> int:
    paths = [p for p in sys.stdin.buffer.read().decode("utf-8", "replace").split("\0") if p]
    bad = []
    for path in paths:
        norm = path.replace("\\", "/")
        if BLOCKED_NAMES.search(norm) and not norm.endswith(".env.example"):
            bad.append((path, "secret file must not be committed"))
            continue
        if SKIP.search(norm):
            continue
        try:
            data = subprocess.run(["git", "show", f":{path}"], capture_output=True, timeout=30).stdout
        except Exception:
            continue
        if b"\0" in data[:8000]:
            continue                      # binary
        for rule, rx in PATTERNS.items():
            m = rx.search(data)
            if m and b"example" not in data[max(0, m.start() - 40):m.end() + 40].lower():
                bad.append((path, rule))
                break
    for path, rule in bad:
        print(f"pre-commit: {path}: {rule}", file=sys.stderr)
    if bad:
        print("pre-commit: commit blocked. Keys belong in .env only (see docs/handoff Phase 2 report).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
