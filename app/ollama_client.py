import json
from typing import Any

import httpx
from fastapi import HTTPException, status

from .prompts import STRICT_SYSTEM_PROMPT

OLLAMA_BASE_URL = "http://127.0.0.1:11434"
OLLAMA_CHAT_PATH = "/api/chat"
OLLAMA_TIMEOUT_SECONDS = 120.0
OLLAMA_MODEL = "qwen2.5:32b-instruct"


def _build_payload(system_prompt: str, user_content: str) -> dict[str, Any]:
    return {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0,
            "top_p": 0.1,
            "repeat_penalty": 1.1,
            "num_ctx": 4096,
        },
        "messages": [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_content,
            },
        ],
    }


def _extract_upstream_error_detail(response: httpx.Response) -> str:
    detail = "Local Ollama model returned an error."
    try:
        error_message = response.json().get("error")
        if isinstance(error_message, str) and error_message.strip():
            detail = f"Local Ollama model returned an error: {error_message}"
    except ValueError:
        pass
    return detail


async def _call_ollama_and_parse_json(
    system_prompt: str,
    user_content: str,
    invalid_json_detail: str,
) -> dict[str, Any]:
    payload = _build_payload(system_prompt=system_prompt, user_content=user_content)

    try:
        async with httpx.AsyncClient(
            base_url=OLLAMA_BASE_URL,
            timeout=OLLAMA_TIMEOUT_SECONDS,
        ) as client:
            response = await client.post(OLLAMA_CHAT_PATH, json=payload)
    except httpx.RequestError as exc:
        # Muhim: local Ollama ishlamayotgan bo'lsa 503 qaytaramiz.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local Ollama server is unavailable.",
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=_extract_upstream_error_detail(response),
        )

    try:
        response_json = response.json()
        message = response_json["message"]
        content = message["content"]
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Local Ollama model returned an error.",
        ) from exc

    try:
        extracted = json.loads(content)
    except (json.JSONDecodeError, TypeError) as exc:
        # Muhim: model chiqishi valid JSON bo'lmasa aniq xato beramiz.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=invalid_json_detail,
        ) from exc

    if not isinstance(extracted, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=invalid_json_detail,
        )

    return extracted


async def extract_person_description(text: str) -> dict[str, Any]:
    return await _call_ollama_and_parse_json(
        system_prompt=STRICT_SYSTEM_PROMPT,
        user_content=text,
        invalid_json_detail="Model returned invalid JSON.",
    )
