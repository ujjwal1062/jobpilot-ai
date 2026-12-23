from src.scam_filter import audit_scam

EXPLICIT_UNPAID = [
    "unpaid", "no stipend", "without stipend", "training fee",
    "course fee", "registration fee", "security deposit",
    "refundable", "pay for training", "certificate fee",
    "commission only", "commission-only", "volunteer", "ngo",
]


def score_job(role: str, stipend_inr, work_mode: str, text: str = "") -> dict:
    audit = audit_scam(text)
    t = (text or "").lower()

    if stipend_inr is None:
        stipend_inr = audit["stipend_inr"]

    explicit_bad = any(k in t for k in EXPLICIT_UNPAID)
    if explicit_bad:
        audit["scam_risk"] = max(audit.get("scam_risk", 0), 40)
        audit["red_flags"].append("explicit_unpaid_or_fee")

    r = (role or "").lower()
    if any(k in r for k in [
        "ai/ml", "machine learning", "deep learning", "llm", "rag", "genai",
        "applied ai", "artificial intelligence", "ml intern", "ai intern"
    ]):
        role_score = 100
    elif any(k in r for k in ["data science", "data scientist", "ml analyst", "ai engineer"]):
        role_score = 88
    elif any(k in r for k in ["data analyst", "python", "backend", "data engineer", "automation"]):
        role_score = 72
    else:
        role_score = 45

    pay_note = ""
    if stipend_inr is not None:
        if stipend_inr < 5000:
            pay_score = 35
        elif stipend_inr < 8000:
            pay_score = 55
        elif stipend_inr < 15000:
            pay_score = 72
        elif stipend_inr < 25000:
            pay_score = 86
        else:
            pay_score = 100
        pay_note = f"₹{stipend_inr}/mo"
    else:
        # Stipend not stated in alert email (common in LinkedIn/Indeed digests)
        pay_score = 55
        pay_note = "not stated in alert (check link)"

    m = (work_mode or "").lower()
    if "remote" in m or "wfh" in m:
        mode_score = 100
    elif "hybrid" in m:
        mode_score = 90
    elif any(c in m for c in ["delhi", "noida", "gurgaon", "gurugram", "ncr"]):
        mode_score = 85
    else:
        mode_score = 40

    scam_risk = audit.get("scam_risk", 0)
    if scam_risk >= 35 or explicit_bad:
        return {
            "total_score": 0,
            "reject": True,
            "reason": "explicit unpaid/fee/scam signal",
            "audit": audit,
            "tradeoff_note": f"Rejected: {pay_note}",
        }

    total = round(0.45 * role_score + 0.30 * pay_score + 0.20 * mode_score + 0.05 * 85)
    reject = total < 72

    return {
        "role_score": role_score,
        "pay_score": pay_score,
        "mode_score": mode_score,
        "total_score": total,
        "reject": reject,
        "audit": audit,
        "tradeoff_note": (
            f"Role {role_score}/100, Pay {pay_score}/100 ({pay_note}), "
            f"Mode {mode_score}/100 ({work_mode or 'unknown'})"
        ),
    }