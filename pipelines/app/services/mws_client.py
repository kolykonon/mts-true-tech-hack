from app.config import settings
import httpx
from typing import Any, AsyncIterator

async def get_mws_models() -> list[dict [str, Any]]:
  """Получить список моделей MWS GPT"""
  async with httpx.AsyncClient() as client:
    try:
      response = await client.get(
        f"{settings.MWS_BASE_URL}/models",
        headers={"Authorization": f"Bearer {settings.MWS_GPT_KEY}"}
      )
      response.raise_for_status()

      payload = response.json()
      return payload.get("data", [])
    except httpx.HTTPStatusError as exc:
        body = exc.response.text
        raise RuntimeError(f"MWS /models failed: {exc.response.status_code} {body}") from exc

    except httpx.RequestError as exc:
        raise RuntimeError(f"Network error calling MWS /models: {exc}") from exc
    
async def chat_completion(model: str, user_text: str) -> dict[str, Any]:
    """Вызов MWS GPT для получения ответа на пользовательский запрос.
    Возвращает:
    {
        "id": "string",
        "created": 1234567890,
        "model": "string",
        "object": "chat.completion",
        "choices": [
            {
                "finish_reason": "stop",
                "index": 0,
                "message": {
                    "content": "string",
                    "role": "assistant"
                }
            }
        ],
        "usage": {
            "prompt_tokens": 0,
            "response_tokens": 0,
            "total_tokens": 0
        }
    }
    """

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": user_text}
        ]
    }
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{settings.MWS_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {settings.MWS_GPT_KEY}"},
                json=payload,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            body = exc.response.text
            raise RuntimeError(f"MWS /chat/completions failed: {exc.response.status_code} {body}") from exc

        except httpx.RequestError as exc:
            raise RuntimeError(f"Network error calling MWS /chat/completions: {exc}") from exc

async def chat_completion_stream(model: str, user_text: str) -> AsyncIterator[bytes]:
    """Вызов MWS GPT для получения ответа на пользовательский запрос с поддержкой стриминга.
    Возвращает асинхронный итератор байтовых чанков, которые можно декодировать в JSON объекты по мере поступления.
    data: {
        "id": "string",
        "created": 1234567890,
        "model": "string",
        "object": "chat.completion.chunk",
        "choices": [
            {
                "index": 0,
                "delta": {
                    "content": "string",
                    "role": "assistant",
                    "tool_calls": []
                }
            }
        ],
    }
    """

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": user_text}
        ],
        "stream": True
    }
    async with httpx.AsyncClient() as client:
        async with client.stream(
            "POST",
            f"{settings.MWS_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {settings.MWS_GPT_KEY}"},
            json=payload,
        ) as response:
            response.raise_for_status()
            async for chunk in response.aiter_bytes():
                yield chunk


async def get_embedding(text: str, model: str = "mws-gpt-alpha") -> list[float]:
    """Получить эмбеддинг для текста от MWS."""

    payload = {
        "model": model,
        "input": text
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{settings.MWS_BASE_URL}/embeddings",
            headers={"Authorization": f"Bearer {settings.MWS_GPT_KEY}"},
            json=payload,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        embedding = data["data"][0]["embedding"]
        return embedding