from src.llm_client import generate_json

if __name__ == "__main__":
    prompt = (
        "Return strict JSON only: "
        '{"ok": true, "msg": "hello from JobPilot"}'
    )
    try:
        res = generate_json(prompt)
        print("LLM OK:", res)
    except Exception as e:
        print("LLM FAILED:", repr(e))