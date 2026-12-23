import os
import sys
from pathlib import Path

import keyring
from cryptography.fernet import Fernet, InvalidToken

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
ENC_PATH = ROOT / "secrets.enc"

SERVICE_NAME = "JobPilotAI"
KEY_NAME = "local_secrets_key"


def _get_or_create_key() -> bytes:
    key = keyring.get_password(SERVICE_NAME, KEY_NAME)
    if not key:
        key = Fernet.generate_key().decode("utf-8")
        keyring.set_password(SERVICE_NAME, KEY_NAME, key)
    return key.encode("utf-8")


def encrypt_env() -> None:
    if not ENV_PATH.exists():
        print("No .env file found.")
        return

    raw = ENV_PATH.read_bytes()
    fernet = Fernet(_get_or_create_key())
    token = fernet.encrypt(raw)
    ENC_PATH.write_bytes(token)

    if fernet.decrypt(token) != raw:
        raise RuntimeError("Verification failed; plaintext kept.")

    ENV_PATH.unlink()
    print(f"Encrypted .env -> {ENC_PATH}")
    print(f"Deleted plaintext -> {ENV_PATH}")


def decrypt_secrets() -> bytes:
    if not ENC_PATH.exists():
        raise RuntimeError("No secrets.enc found.")
    fernet = Fernet(_get_or_create_key())
    try:
        return fernet.decrypt(ENC_PATH.read_bytes())
    except InvalidToken as e:
        raise RuntimeError("Could not decrypt secrets.enc with Windows keyring key.") from e


def load_env_into_memory(master_password: str | None = None) -> None:
    if ENC_PATH.exists():
        raw = decrypt_secrets().decode("utf-8", errors="replace")
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ[k.strip()] = v.strip()
        print("Secrets loaded from encrypted secrets.enc (Windows keyring).")
        return

    if ENV_PATH.exists():
        print("WARNING: Plain .env is being used. Run: python -m src.secure_env encrypt")
        try:
            from dotenv import load_dotenv
            load_dotenv(ENV_PATH)
        except Exception:
            pass
        return

    raise RuntimeError("No secrets.enc and no .env found.")


def _cli():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""

    if cmd == "encrypt":
        if ENC_PATH.exists():
            ans = input("secrets.enc already exists. Overwrite? (yes/no): ").strip().lower()
            if ans != "yes":
                print("Aborted.")
                return
        encrypt_env()

    elif cmd == "test-decrypt":
        raw = decrypt_secrets().decode("utf-8", errors="replace")
        keys = [
            line.split("=")[0].strip()
            for line in raw.splitlines()
            if "=" in line and not line.strip().startswith("#")
        ]
        print("Keyring decrypt OK. Keys present:", ", ".join(keys))

    else:
        print("Usage: python -m src.secure_env encrypt | test-decrypt")


if __name__ == "__main__":
    _cli()
