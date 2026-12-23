import json
from datetime import datetime, timezone

from src.db import get_conn
from src.llm_client import generate_json

try:
    from ddgs import DDGS
except Exception:
    try:
        from duckduckgo_search import DDGS
    except Exception:
        DDGS = None


def _cache_get(company: str):
    conn = get_conn()
    row = conn.execute(
        "SELECT data FROM company_cache WHERE lower(company)=lower(?)",
        (company,),
    ).fetchone()
    conn.close()
    if row:
        try:
            return json.loads(row["data"])
        except Exception:
            return None
    return None


def _cache_set(company: str, data: dict):
    conn = get_conn()
    conn.execute(
        "INSERT INTO company_cache(company, data, updated_at) VALUES(?, ?, ?) "
        "ON CONFLICT(company) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
        (company, json.dumps(data), datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()


def _search(company: str, role: str):
    if DDGS is None:
        return []
    snippets = []
    queries = [
        f"{company} India company",
        f"{company} {role} internship",
        f"{company} official website",
    ]
    for q in queries:
        try:
            for r in DDGS().text(q, max_results=4):
                snippets.append(
                    {
                        "title": (r.get("title") or "")[:200],
                        "body": (r.get("body") or "")[:400],
                        "href": (r.get("href") or "")[:300],
                    }
                )
        except Exception as e:
            print("[research] search error:", repr(e), flush=True)
    return snippets[:10]


def research_company(company: str, role: str = "", job_text: str = "") -> dict:
    company = (company or "").strip()
    if not company or company.lower() == "unknown":
        return {
            "summary": "No company name extracted; verify manually.",
            "website": "",
            "red_flags": ["unknown_company"],
            "confidence": "low",
            "sources": [],
        }

    cached = _cache_get(company)
    if cached:
        return cached

    snippets = _search(company, role)
    if not snippets:
        data = {
            "summary": "No public search results found; verify official website/domain before applying.",
            "website": "",
            "red_flags": ["no_web_results"],
            "confidence": "low",
            "sources": [],
        }
        _cache_set(company, data)
        return data

    snippet_text = "\n".join(
        f"- {s['title']} :: {s['body']} :: {s['href']}" for s in snippets
    )
    prompt = f"""
Research this company for an internship application.
Company: {company}
Role: {role}
Job text snippet: {(job_text or '')[:1500]}

Public web snippets:
{snippet_text[:3000]}

Return STRICT JSON:
{{
  "summary": "2-3 neutral lines: what company does, product/industry, size/location if known",
  "website": "official website URL if visible in snippets else empty",
  "red_flags": ["fee", "no website", "MLM", "unpaid", "unknown", "..."],
  "confidence": "low|medium|high",
  "why_fit": "1 line why Ujjwal's ML/RAG projects fit this company"
}}
"""
    try:
        result = generate_json(prompt)
        if not isinstance(result, dict):
            raise ValueError("not a dict")
        result.setdefault("sources", [s["href"] for s in snippets if s.get("href")][:5])
        _cache_set(company, result)
        return result
    except Exception as e:
        print("[research] LLM error:", repr(e), flush=True)
        data = {
            "summary": snippets[0]["body"][:400],
            "website": snippets[0].get("href", ""),
            "red_flags": [],
            "confidence": "low",
            "sources": [s["href"] for s in snippets if s.get("href")][:5],
        }
        _cache_set(company, data)
        return data


if __name__ == "__main__":
    print(research_company("Zoho", "AI Intern", ""))
