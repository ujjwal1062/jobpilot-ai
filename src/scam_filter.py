import re

SCAM_PATTERNS = [
    r"\btraining fee\b", r"\bcourse fee\b", r"\bregistration fee\b",
    r"\bsecurity deposit\b", r"\brefundable\b", r"\bcertificate fee\b",
    r"\bpay\s*₹", r"\bunpaid\b", r"\bngo\b", r"\bvolunteer\b",
    r"\bcommission[- ]only\b", r"\bdata entry\b", r"\bcopy[- ]paste\b",
    r"\bjoin telegram\b", r"\bwhatsapp only\b", r"\bno stipend\b",
    r"\bperformance[- ]based only\b", r"\bfresher fee\b",
    r"\bpay for training\b", r"\bseat booking\b"
]

PAID_PATTERNS = [
    r"(?:stipend|salary|pay|compensation)[^\n]{0,40}?(?:₹|rs\.?|inr)\s?([0-9,]+)",
    r"(?:₹|rs\.?|inr)\s?([0-9,]+)\s?(?:/|per)?\s?(?:month|mo|pm)",
]

def audit_scam(text: str) -> dict:
    t = (text or "").lower()
    flags = []
    for pat in SCAM_PATTERNS:
        if re.search(pat, t):
            flags.append(pat.replace("\\b", "").replace("\\", ""))

    stipend = None
    for pat in PAID_PATTERNS:
        m = re.search(pat, t)
        if m:
            try:
                stipend = int(m.group(1).replace(",", ""))
                break
            except Exception:
                pass

    scam_risk = min(100, len(flags) * 25)
    if stipend is not None and stipend < 5000:
        scam_risk = max(scam_risk, 35)

    return {
        "is_paid": (stipend is not None and stipend >= 5000 and "unpaid" not in t),
        "stipend_inr": stipend,
        "scam_risk": scam_risk,
        "red_flags": flags,
    }