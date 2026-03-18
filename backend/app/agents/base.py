import json
import hashlib
from pathlib import Path
from typing import Any, Dict, Optional
from openai import OpenAI
from app.config import OPENAI_API_KEY, OPENAI_MODEL, CACHE_DIR, MAX_AI_CALLS
from app.audit import log_event


client = None


def get_client() -> OpenAI:
    global client
    if client is None:
        client = OpenAI(api_key=OPENAI_API_KEY)
    return client


def cache_key(prompt: str) -> str:
    return hashlib.sha256(prompt.encode()).hexdigest()


def cached_call(prompt: str) -> Optional[str]:
    key = cache_key(prompt)
    cache_file = CACHE_DIR / f"{key}.json"
    if cache_file.exists():
        with open(cache_file, "r") as f:
            data = json.load(f)
            log_event("ai", "cache_hit", {"key": key[:16]})
            return data["response"]
    return None


def save_cache(prompt: str, response: str):
    key = cache_key(prompt)
    cache_file = CACHE_DIR / f"{key}.json"
    with open(cache_file, "w") as f:
        json.dump({"prompt": prompt[:200], "response": response}, f)


def call_ai(system_prompt: str, user_prompt: str, expect_json: bool = True) -> Dict[str, Any]:
    full_prompt = system_prompt + "\n---\n" + user_prompt

    cached = cached_call(full_prompt)
    if cached:
        if expect_json:
            return json.loads(cached)
        return {"raw": cached}

    log_event("ai", "api_call", {"model": OPENAI_MODEL, "prompt_length": len(full_prompt)})

    try:
        ai_client = get_client()
        response = ai_client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=4000,
            response_format={"type": "json_object"} if expect_json else None,
        )
        content = response.choices[0].message.content
        save_cache(full_prompt, content)

        if expect_json:
            result = json.loads(content)
            log_event("ai", "response_parsed", {"status": "success"})
            return result
        else:
            log_event("ai", "response_raw", {"status": "success"})
            return {"raw": content}

    except json.JSONDecodeError as e:
        log_event("ai", "json_parse_error", {"error": str(e)}, status="error")
        raise ValueError(f"AI returned invalid JSON: {e}")
    except Exception as e:
        log_event("ai", "api_error", {"error": str(e)}, status="error")
        raise
