import os
from pathlib import Path
from src.secure_env import load_env_into_memory

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LOGS_DIR = ROOT / "logs"
KB_DIR = DATA_DIR / "knowledge_base"

# Loads secrets.enc (prompting master password) or plain .env fallback into memory
load_env_into_memory()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
GMAIL_USER = os.getenv("GMAIL_USER", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")
GMAIL_ALERT_LABEL = os.getenv("GMAIL_ALERT_LABEL", "JobPilot_Alerts")

MIN_SCORE = int(os.getenv("MIN_SCORE", "72"))
MAX_SCAM_RISK = int(os.getenv("MAX_SCAM_RISK", "30"))
DAILY_APPLY_LIMIT = int(os.getenv("DAILY_APPLY_LIMIT", "20"))