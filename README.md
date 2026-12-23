# JobPilot AI - Autonomous Internship Scout, Application Co-pilot & Interview Negotiator

A privacy-first, human-in-the-loop internship hunter designed for AI/ML and Data Science students. It monitors job alerts, filters scams and unpaid roles, researches companies, drafts tailored applications, manages interview scheduling without conflicts, and runs 24/7 even when your laptop is closed.

---

## Features

- **Dual-mode architecture**
  - **Local Engine (Laptop ON):** Python + SQLite + encrypted secrets + local Gmail IMAP watcher.
  - **Cloud Relay (Laptop OFF):** 24/7 Google Apps Script running inside Google's cloud using Gmail OAuth, Gemini free API, Telegram Bot API, Drive, Sheets, and Calendar.
- **Scam & unpaid filter:** Blocks training-fee, security-deposit, NGO/volunteer-only, commission-only, and low/unpaid roles. Role vs. pay vs. remote/hybrid/Delhi fit scoring.
- **Company research:** DuckDuckGo snippets + LLM summary + red-flag check before applying.
- **Dynamic tailored drafts:** Automatically picks the best project to highlight (e.g., XGBoost/CQR ML project, Agentic RAG project, or Transformer research preprint) using verified metrics only, with plain-English explanation.
- **Autopilot mode:** Sends applications with CV attached (`cv_final.pdf`) for verified direct-email roles, within daily safety limits.
- **Portal-only support:** For Internshala/Unstop/JobHai/LinkedIn forms with CAPTCHA/login, sends a ready draft + direct link to Telegram for one-tap manual submission on phone (never bypasses CAPTCHA).
- **Recruiter inbox & interview co-pilot:** Classifies recruiter replies (`INTERVIEW_REQUEST`, `ASSESSMENT`, `QUESTION`, `OFFER`, `REJECTION`, `SPAM`), extracts proposed slots, checks conflict-free IST availability, drafts reply, creates `.ics` / Google Calendar event on approval, and auto-pauses Autopilot to avoid clashes.
- **Phone-first Telegram control:** Priority alerts with inline buttons (`âœ… Send Now`, `ðŸ“– Full Draft`, `â­ Skip`, `â¸ Pause Bot`) and slash commands.

---

## Repository Structure

```text
JOB_PILOT_AI/
â”œâ”€â”€ src/
â”‚   â”œâ”€â”€ config.py               # Loads secrets.enc (via Windows keyring) or .env fallback
â”‚   â”œâ”€â”€ secure_env.py           # Fernet encryption with Windows Credential Manager keyring
â”‚   â”œâ”€â”€ update_secret.py        # Safely update keys inside encrypted secrets.enc
â”‚   â”œâ”€â”€ db.py                   # SQLite schema (jobs, drafts, interviews, processed_emails, cache)
â”‚   â”œâ”€â”€ scam_filter.py          # Hard scam/unpaid keyword rules + stipend extraction
â”‚   â”œâ”€â”€ priority_engine.py      # Role/Pay/Work-mode/Scam weighted scorer
â”‚   â”œâ”€â”€ llm_client.py           # Gemini (google-genai) with Groq fallback, short timeouts
â”‚   â”œâ”€â”€ company_research.py     # DDGS search + LLM company summary/red flags + cache
â”‚   â”œâ”€â”€ draft_engine.py         # Application + recruiter reply draft generation
â”‚   â”œâ”€â”€ interview_manager.py    # IST availability, conflict checks, .ics generation
â”‚   â”œâ”€â”€ interview_notes.py      # Generates Markdown prep notes locally
â”‚   â”œâ”€â”€ gmail_watcher.py        # Reads Gmail label JobPilot_Alerts (IMAP)
â”‚   â”œâ”€â”€ recruiter_inbox.py      # Scans recent recruiter emails & classifies
â”‚   â”œâ”€â”€ telegram_bot.py         # Polling bot, approval callbacks, SMTP send with CV
â”‚   â”œâ”€â”€ run_all.py              # Runs Telegram polling + watcher thread
â”‚   â”œâ”€â”€ test_llm.py             # Quick LLM connectivity test
â”‚   â””â”€â”€ __init__.py (optional)
â”œâ”€â”€ cloud_relay/
â”‚   â””â”€â”€ Code.example.gs         # 24/7 Google Apps Script relay template (fill your keys)
â”œâ”€â”€ data/
â”‚   â”œâ”€â”€ profile.example.json    # Template: candidate profile & verified project metrics
â”‚   â”œâ”€â”€ availability.example.json
â”‚   â”œâ”€â”€ cv_final.pdf            # (ignored by git) your internship CV for attachments
â”‚   â””â”€â”€ jobpilot.db             # (ignored by git) local SQLite DB
â”œâ”€â”€ logs/                       # (ignored by git)
â”œâ”€â”€ .githooks/
â”‚   â”œâ”€â”€ pre-commit
â”‚   â””â”€â”€ check_secrets.py        # Blocks API keys/tokens from being committed
â”œâ”€â”€ .env.example
â”œâ”€â”€ .gitignore
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ LICENSE
â””â”€â”€ README.md
Security & Privacy
Local encryption at rest

.env is encrypted into secrets.enc using cryptography.Fernet, with the encryption key stored in Windows Credential Manager via keyring.

Plaintext .env is deleted automatically after verification.

Cloud Relay safety

No Gmail password or App Password is stored in the cloud script. Apps Script uses Google OAuth (GmailApp) inside your own account.

Cloud database is a private Google Sheet (JobPilot_Cloud_DB) owned by your account.

Keep your Apps Script project private and do not share the generated Sheet.

Git leak protection

.gitignore excludes .env, secrets.enc, cloud_relay/Code.gs, data/jobpilot.db, personal profile.json/availability.json, CV PDF, and logs.

.githooks/pre-commit scans staged files for AIza..., gsk_..., Telegram bot tokens, and Gmail App Password patterns.

Human-in-the-loop & anti-ban pacing

Daily send limits (default 50 in cloud relay; 20 in local).

Noise prefilter avoids sending newsletter/quiz updates to LLM.

Portal CAPTCHA forms are never auto-submitted.

Use one active watcher mode at a time (either local run_all or Cloud Relay) to avoid double processing.

Local Setup (Laptop ON)
1. Install dependencies
powershell
cd "D:\dont delete ujjwal\JOB_PILOT_AI"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install keyring cryptography
2. Configure environment
Copy .env.example to .env and fill:

env
GEMINI_API_KEY=your_free_gemini_key
GROQ_API_KEY=your_free_groq_key
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_numeric_chat_id
GMAIL_USER=your.email@gmail.com
GMAIL_APP_PASSWORD=your_16_char_app_password
GMAIL_ALERT_LABEL=JobPilot_Alerts
MIN_SCORE=72
MAX_SCAM_RISK=30
DAILY_APPLY_LIMIT=20
LOCAL_ACTIVE=1
CV_PDF_PATH=data/cv_final.pdf
Encrypt secrets and delete plaintext .env:

powershell
python -m src.secure_env encrypt
python -m src.secure_env test-decrypt
If you need to change a key later:

powershell
python -m src.update_secret TELEGRAM_CHAT_ID YOUR_NUMERIC_CHAT_ID
python -m src.update_secret GMAIL_APP_PASSWORD new_16_char_password
3. Prepare personal data
Copy data/profile.example.json â†’ data/profile.json and fill your real verified metrics/projects.

Copy data/availability.example.json â†’ data/availability.json and adjust free IST windows for interviews.

Place your internship CV at data/cv_final.pdf.

4. Test LLM
powershell
python -m src.test_llm
5. Run local engine
powershell
python -m src.db
python -m src.run_all
24/7 Cloud Relay Setup (Laptop OFF)
Upload data/cv_final.pdf to Google Drive â†’ My Drive root.

Go to Google Apps Script â†’ New project â†’ name it JobPilot Cloud Relay.

Paste cloud_relay/Code.example.gs into Code.gs.

Fill CONFIG at the top with your GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, and CV_FILE_NAME (cv_final.pdf) or CV_FILE_ID.

Save (Ctrl + S), select function setupJobPilot, and click Run.

Approve Google permissions for Gmail, Drive, Sheets, Calendar, and UrlFetch.

Confirm Execution log says:
setupJobPilot complete. CV: cv_final.pdf found in Drive

Check Telegram for the ready confirmation message and verify 3 triggers exist (scanJobAlerts 5m, scanRecruiterInbox 5m, tgPoll 1m).

Gmail alert labeling
Create a Gmail label JobPilot_Alerts and a filter (e.g., from internshala.com, unstop.com, jobhai.com, linkedin.com, indeed.com, naukri.com) with action:

Apply label JobPilot_Alerts

Do not mark as read automatically

Do not archive if you want to see them

Turn on instant email alerts on those platforms for AI/ML, Data Science, Applied AI, and Remote internships.

Telegram Commands
Command	Action
/status	Show Active, Autopilot state, daily sent count, chat ID
/pause	Stop scanning and sending immediately
/resume	Resume scanning
/autopilot on	Auto-send verified direct-email applications with CV attached
/autopilot off	Require manual tap on âœ… Send Now before sending
/interviews	List pending/scheduled interviews
/test_draft	Run a simulated demo job alert (never auto-sends)
Git Push Safety Checklist
Before committing/pushing this repo:

powershell
git init
git config core.hooksPath .githooks
git add .
git grep -n -E "AIza[0-9A-Za-z_-]{20,}|gsk_[0-9A-Za-z]{20,}|bot[0-9]{6,}:[A-Za-z0-9_-]{20,}" --cached
git status --short
Make sure no .env, secrets.enc, cloud_relay/Code.gs, data/jobpilot.db, or real keys appear in staged files.

Honest Limitations
Portal applications requiring login/CAPTCHA (Internshala/Unstop/JobHai) are not auto-submitted; they are sent to Telegram with link and draft for one-tap manual submission.

Free Gemini/Groq tiers have rate limits; aggressive loops may hit quotas.

Regex/LLM scam filtering is a strong first layer but not a legal guarantee; always verify company domain/offer before paying anything or sharing documents.

Do not run local run_all and Cloud Relay simultaneously on the same Gmail label without pausing one.
