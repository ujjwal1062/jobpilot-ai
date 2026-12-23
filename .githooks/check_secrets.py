import re
import subprocess
import sys

PATTERNS = [
    (re.compile(r"AIza[0-9A-Za-z\-_]{20,}"), "Gemini API key"),
    (re.compile(r"gsk_[0-9A-Za-z]{20,}"), "Groq API key"),
    (re.compile(r"[0-9]{8,12}:[A-Za-z0-9_\-]{25,}"), "Telegram bot token"),
    (re.compile(r"GMAIL_APP_PASSWORD\s*=\s*[0-9A-Za-z]{12,}"), "Gmail App Password"),
]

ALLOW_HINTS = ("your_", "paste_", "example", "placeholder", "<", "xxx")

def staged_files():
    out = subprocess.check_output(["git", "diff", "--cached", "--name-only"], text=True)
    return [f.strip() for f in out.splitlines() if f.strip()]

def main():
    blocked = False
    for f in staged_files():
        if f.endswith((".png", ".jpg", ".pdf", ".csv", ".zip", ".ico")):
            continue
        if f.replace("\\", "/") == ".githooks/check_secrets.py":
            continue
        try:
            with open(f, "r", encoding="utf-8", errors="ignore") as fh:
                lines = fh.readlines()
        except Exception:
            continue
        for lineno, line in enumerate(lines, 1):
            low = line.lower()
            if any(h in low for h in ALLOW_HINTS):
                continue
            for pat, label in PATTERNS:
                if pat.search(line):
                    print(f"[BLOCKED] Possible {label} in {f}:{lineno}: {line.strip()[:100]}")
                    blocked = True
    if blocked:
        print("Commit aborted. Remove secrets or unstage the file.")
        sys.exit(1)

if __name__ == "__main__":
    main()
