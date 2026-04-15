from __future__ import annotations

import json
import time
import uuid

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.core.handlers import MWSRequestHandler
from app.core.schemas import (
    Choice,
    CompletionsResponse,
    Message,
    OpenWebUIChatRequest,
    Usage,
)
from app.services.mws_service import mws_client

chat_router = APIRouter()


@chat_router.post("/chat/completions")
async def chat_completions(
    schema: OpenWebUIChatRequest,
    request: Request,
    authorization: str | None = Header(default=None),
):
    user_messages = [m for m in schema.messages if m.role == "user"]
    if not user_messages:
        raise HTTPException(400, "No user message found")

    # --- Подставляем переменные из OpenWebUI ---
    last_user_message = user_messages[-1]
    if isinstance(last_user_message.content, str):
        variables = schema.variables or {}
        for var_name, var_value in variables.items():
            last_user_message.content = last_user_message.content.replace(
                var_name, str(var_value)
            )

    # --- user_id из заголовков OpenWebUI ---
    user_id = request.headers.get("x-user-id", "anonymous")

    # --- Оркестратор ---
    orchestrator = request.app.state.orchestrator
    prepared_body = await orchestrator.process(
        user_id=user_id,
        body=schema.model_dump(),
    )

    model = prepared_body["model"]
    enriched_messages = prepared_body["messages"]

    # --- Стриминг ---
    if schema.stream:
        return StreamingResponse(
            _stream_response(
                model=model,
                messages=enriched_messages,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    # --- Обычный JSON ответ ---
    response = await MWSRequestHandler.execute(
        mws_client.chat_completion(
            model=model,
            messages=enriched_messages,
            temperature=schema.temperature or 0.7,
            max_tokens=schema.max_tokens,
            n=schema.n or 1,
            presence_penalty=schema.presence_penalty or 0.0,
            frequency_penalty=schema.frequency_penalty or 0.0,
        ),
        operation="/chat/completions",
        model=model,
    )

    choices = [
        Choice(
            index=i,
            message=Message(
                role="assistant",
                content=choice["message"]["content"],
            ),
            finish_reason=choice["finish_reason"],
        )
        for i, choice in enumerate(response["choices"])
    ]

    return CompletionsResponse(
        id=uuid.uuid4().hex,
        object="chat.completion",
        created=int(time.time()),
        model=response["model"],
        choices=choices,
        usage=Usage.from_mws(response.get("usage", {})),
    )


async def _stream_response(
    model: str,
    messages: list[dict],
):
    """
    Async generator для SSE стриминга.
    Проксирует байты от MWS напрямую в OpenWebUI.

    MWS уже возвращает правильный SSE формат:
        data: {"choices": [{"delta": {"content": "..."}}]}
        data: [DONE]
    Мы просто пробрасываем байты дальше без парсинга.
    """
    try:
        async for chunk in mws_client.chat_completion_stream(
            model=model,
            messages=messages,
        ):
            if chunk:
                yield chunk

    except Exception as e:
        # Если стрим сломался — шлем финальный SSE-чанк с ошибкой
        error_chunk = {
            "id": uuid.uuid4().hex,
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "delta": {"content": f"\n\n[Ошибка стриминга: {e}]"},
                    "finish_reason": "stop",
                }
            ],
        }
        yield f"data: {json.dumps(error_chunk, ensure_ascii=False)}\n\n".encode()
        yield b"data: [DONE]\n\n"