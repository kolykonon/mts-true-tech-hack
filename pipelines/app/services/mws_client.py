from app.config import settings
import httpx
from typing import Any, AsyncIterator

def _auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.MWS_GPT_KEY}"} if settings.MWS_GPT_KEY else {}

async def get_mws_models() -> list[dict [str, Any]]:
  """Получить список моделей MWS GPT"""
  async with httpx.AsyncClient() as client:
    try:
      response = await client.get(
        f"{settings.MWS_BASE_URL}/models",
        headers=_auth_headers()
      )
      response.raise_for_status()

      payload = response.json()
      return payload.get("data", [])
    except httpx.HTTPStatusError as exc:
        body = exc.response.text
        raise RuntimeError(f"MWS /models failed: {exc.response.status_code} {body}") from exc

    except httpx.RequestError as exc:
        raise RuntimeError(f"Network error calling MWS /models: {exc}") from exc
    
async def chat_completion(body: dict[str, Any]) -> dict[str, Any]:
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

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{settings.MWS_BASE_URL}/chat/completions",
                headers=_auth_headers(),
                json=body,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            body = exc.response.text
            raise RuntimeError(f"MWS /chat/completions failed: {exc.response.status_code} {body}") from exc

        except httpx.RequestError as exc:
            raise RuntimeError(f"Network error calling MWS /chat/completions: {exc}") from exc

async def chat_completion_stream(body: dict[str, Any]) -> AsyncIterator[bytes]:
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

    async with httpx.AsyncClient() as client:
        async with client.stream(
            "POST",
            f"{settings.MWS_BASE_URL}/chat/completions",
            headers=_auth_headers(),
            json=body,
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
            headers=_auth_headers(),
            json=payload,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        embedding = data["data"][0]["embedding"]
        return embedding

async def generate_image(prompt: str, model: str = "qwen-image") -> bytes:
    """Генерация изображения по текстовому описанию"""
    payload = {
        "model": model,
        "prompt": prompt
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{settings.MWS_BASE_URL}/images/generations",
            headers=_auth_headers(),
            json=payload,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        image_url = data["data"][0]["url"]

        image_response = await client.get(image_url)
        image_response.raise_for_status()
        return image_response.content
    
async def audito_transcription(filename: str, content_type: str, audio_bytes: bytes, model: str = "whisper-medium", language: str | None = None, prompt: str | None = None, temperature: float | None = None, response_format: str | None = None) -> dict[str, Any]:
    """Транскрипция аудио в текст"""
    data: dict[str, str] = {"model": model}
    if language:
        data["language"] = language
    if prompt:
        data["prompt"] = prompt
    if temperature is not None:
        data["temperature"] = str(temperature)
    if response_format:
        data["response_format"] = response_format
    
    files = {
        "file": (filename, audio_bytes, content_type)
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{settings.MWS_BASE_URL}/audio/transcriptions",
            headers=_auth_headers(),
            data=data,
            files=files
        )
        response.raise_for_status()
        return response.json()
