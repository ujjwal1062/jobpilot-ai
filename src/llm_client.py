import json
import concurrent.futures

from src.config import GEMINI_API_KEY, GROQ_API_KEY


def _clean_json(text: str) -> dict:
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start:end + 1]
    return json.loads(text)


def _timeout(fn, seconds=7.0):
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        return ex.submit(fn).result(timeout=seconds)


def _try_gemini(prompt: str, temperature: float) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)
    models = ["gemini-3.5-flash", "gemini-3.1-flash-lite"]
    errors = []

    for model_name in models:
        def _do(model_name=model_name):
            return client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    response_mime_type="application/json",
                ),
            )

        try:
            resp = _timeout(_do, 7.0)
            if getattr(resp, "text", None):
                print(f"[llm] Gemini OK: {model_name}", flush=True)
                return _clean_json(resp.text)
        except Exception as e:
            errors.append(f"{model_name}: {e}")
    raise RuntimeError(" | ".join(errors))


def _try_groq(prompt: str, temperature: float) -> dict:
    from groq import Groq

    client = Groq(api_key=GROQ_API_KEY, timeout=7.0, max_retries=0)
    model_name = "llama-3.3-70b-versatile"

    def _do():
        return client.chat.completions.create(
            model=model_name,
            temperature=temperature,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "Return valid JSON only."},
                {"role": "user", "content": prompt},
            ],
        )

    resp = _timeout(_do, 7.0)
    print(f"[llm] Groq OK: {model_name}", flush=True)
    return _clean_json(resp.choices[0].message.content)


def generate_json(prompt: str, temperature: float = 0.2) -> dict:
    errors = []

    if GEMINI_API_KEY and not GEMINI_API_KEY.startswith("your"):
        try:
            return _try_gemini(prompt, temperature)
        except Exception as e:
            errors.append(str(e))

    if GROQ_API_KEY and not GROQ_API_KEY.startswith("your"):
        try:
            return _try_groq(prompt, temperature)
        except Exception as e:
            errors.append(str(e))

    raise RuntimeError("LLM failed: " + " | ".join(errors))