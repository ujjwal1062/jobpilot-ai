import os
import sys
from pathlib import Path
from cryptography.fernet import Fernet
import keyring

ROOT = Path(__file__).resolve().parent.parent
ENC_PATH = ROOT / "secrets.enc"
SERVICE_NAME = "JobPilotAI"
KEY_NAME = "local_secrets_key"


def _fernet() -> Fernet:
    key = keyring.get_password(SERVICE_NAME, KEY_NAME)
    if not key:
        raise RuntimeError("No keyring key found. Encrypt .env first.")
    return Fernet(key.encode("utf-8"))


def update_key(key: str, value: str):
    f = _fernet()
    raw = f.decrypt(ENC_PATH.read_bytes()).decode("utf-8", errors="replace")
    lines = raw.splitlines()
    found = False
    out = []
    for line in lines:
        if line.strip().startswith(f"{key}="):
            out.append(f"{key}={value}")
            found = True
        else:
            out.append(line)
    if not found:
        out.append(f"{key}={value}")
    new_raw = "\n".join(out) + "\n"
    ENC_PATH.write_bytes(f.encrypt(new_raw.encode("utf-8")))
    print(f"Updated {key} in {ENC_PATH}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python -m src.update_secret KEY VALUE")
        print("Example: python -m src.update_secret TELEGRAM_CHAT_ID YOUR_CHAT_ID")
        sys.exit(1)
    update_key(sys.argv[1], sys.argv[2])