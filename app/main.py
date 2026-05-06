import json
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from pydantic import ValidationError

from .ollama_client import extract_person_description
from .schemas import ExtractPersonDescriptionRequest

app = FastAPI(
    title="Person Description Extraction API",
    version="1.0.0",
)


def _validate_text_or_raise(raw_text: Any) -> str:
    try:
        payload = ExtractPersonDescriptionRequest(text=raw_text)
    except ValidationError as exc:
        # Muhim: bo'sh text uchun talab qilingan xabarni qaytaramiz.
        for error in exc.errors():
            if error.get("loc", ()) == ("text",) and error.get("type") == "string_too_short":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Text must not be empty.",
                ) from exc
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc
    return payload.text


async def _extract_text_from_request(request: Request) -> str:
    raw_body = await request.body()
    if not raw_body:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Text must not be empty.",
        )

    content_type = request.headers.get("content-type", "").lower()

    if "application/json" in content_type:
        try:
            # Muhim: strict=False bilan unescaped newline/tab bo'lsa ham parse qilamiz.
            parsed_body = json.loads(raw_body, strict=False)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail='Request body must be valid JSON with field "text".',
            )

        if isinstance(parsed_body, dict):
            return _validate_text_or_raise(parsed_body.get("text"))
        if isinstance(parsed_body, str):
            return _validate_text_or_raise(parsed_body)

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail='Request body must be a JSON string or an object with field "text".',
        )

    try:
        decoded_text = raw_body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Request body must be UTF-8 encoded text.",
        ) from exc

    return _validate_text_or_raise(decoded_text)


@app.post("/api/v1/extract-person-description")
async def extract_person_description_api(request: Request):
    user_text = await _extract_text_from_request(request)
    model_output = await extract_person_description(user_text)
    return model_output
