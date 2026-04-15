import logging
from typing import Any, AsyncIterator

import httpx

from app.core.config import settings
from app.core.schemas import RequestSchema, MessageSchema

logging.basicConfig(level=logging.INFO)


class MWSClient:
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.MWSClient")
        self.client = httpx.AsyncClient(
            proxy=None,
            timeout=30.0,
        )
        self.url = settings.MWS_SETTINGS.MWS_BASE_URL

    @property
    def _auth_header(self):
        return {"Authorization": f"Bearer {settings.MWS_SETTINGS.MWS_API_KEY}"}

    async def get_mws_models(self) -> list[dict[str, Any]]:
        """Получить список моделей MWS GPT"""
        self.logger.info("Получение списка моделей MWS GPT")
        response = await self.client.get(
            f"{self.url}/models", headers=self._auth_header
        )
        response.raise_for_status()
        payload = response.json()
        self.logger.debug("Запрос на получение моделей MWS GPT выполнен успешно")
        return payload.get("data", [])

    async def chat_completion(
        self,
        model: str,
        user_text: str,
        temperature: float,
        max_tokens: int,
        n: int,
        presence_penalty: float,
        frequency_penalty: float,
    ) -> dict[str, Any]:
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
        message = MessageSchema(
            role="user",
            content=user_text,
        )
        payload = RequestSchema(
            model=model,
            messages=[message],
            temperature=temperature,
            max_tokens=max_tokens,
            n=n,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
        )
        self.logger.info(f"Отправлен запрос на получение ответа на модель {model}")
        response = await self.client.post(
            f"{settings.MWS_SETTINGS.MWS_BASE_URL}/chat/completions",
            headers=self._auth_header,
            json=payload.model_dump(),
        )
        response.raise_for_status()
        self.logger.debug("Запрос успешно обработан")
        return response.json()

    async def chat_completion_stream(
        self, model: str, user_text: str
    ) -> AsyncIterator[bytes]:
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
            "messages": [{"role": "user", "content": user_text}],
            "stream": True,
        }
        self.logger.info(
            f"Отправка запроса к {model} на получение стримингового ответа"
        )
        async with self.client.stream(
            "POST",
            f"{settings.MWS_SETTINGS.MWS_BASE_URL}/chat/completions",
            headers=self._auth_header,
            json=payload,
        ) as response:
            response.raise_for_status()
            self.logger.debug(f"Запрос к {model} выполнен успешно")
            async for chunk in response.aiter_bytes():
                yield chunk

    async def get_embedding(
        self, text: str, model: str = settings.MWS_SETTINGS.EMBEDDING_MODEL
    ) -> list[float]:
        """Получить эмбеддинг для текста от MWS."""
        payload = {"model": model, "input": text}
        self.logger.info(f"Запрос на получение эмбеддинга на модель {model}")
        response = await self.client.post(
            f"{settings.MWS_SETTINGS.MWS_BASE_URL}/embeddings",
            headers=self._auth_header,
            json=payload,
        )
        response.raise_for_status()

        self.logger.info(f"Запрос на получение эмбеддинга на модель {model}")
        response = await self.client.post(
            f"{settings.MWS_SETTINGS.MWS_BASE_URL}/embeddings",
            headers=self._auth_header,
            json=payload,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        embedding = data["data"][0]["embedding"]
        self.logger.debug("Запрос на получение эмбеддинга выполнен успешно")
        return embedding

    async def get_embeddings(
        self,
        texts: list[str],
        model: str = settings.MWS_SETTINGS.EMBEDDING_MODEL,
    ) -> list[list[float]]:
        """Получить эмбеддинги для списка текстов одним запросом (если поддерживается API)."""
        if not texts:
            return []

        payload = {"model": model, "input": texts}
        self.logger.info(
            "Запрос на получение батч-эмбеддингов на модель %s (n=%d)",
            model,
            len(texts),
        )
        response = await self.client.post(
            f"{settings.MWS_SETTINGS.MWS_BASE_URL}/embeddings",
            headers=self._auth_header,
            json=payload,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        items = data.get("data", [])
        if not isinstance(items, list):
            raise RuntimeError("Invalid embeddings response: 'data' must be a list")

        # OpenAI-compatible формат обычно содержит поле index.
        # Сортируем, чтобы гарантировать соответствие исходному порядку texts.
        try:
            items_sorted = sorted(items, key=lambda x: int(x.get("index", 0)))
        except Exception:
            items_sorted = items

        embeddings: list[list[float]] = []
        for item in items_sorted:
            emb = item.get("embedding")
            if not isinstance(emb, list):
                raise RuntimeError("Invalid embeddings response item: missing 'embedding'")
            embeddings.append(emb)

        if len(embeddings) != len(texts):
            raise RuntimeError(
                f"Embeddings count mismatch: requested={len(texts)} got={len(embeddings)}"
            )

        return embeddings

    async def generate_image(self, prompt: str, model: str = "qwen-image") -> bytes:
        """Генерация изображения по текстовому описанию"""
        payload = {"model": model, "prompt": prompt, "size": "1024x1024", "seed": "1"}
        self.logger.info(f"Отправлен запрос на генерацию изображения к модели {model}")
        response = await self.client.post(
            f"{settings.MWS_SETTINGS.MWS_BASE_URL}/images/generations",
            headers=self._auth_header,
            json=payload,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        image_url = data["data"][0]["url"]

        return image_url

    async def audio_transcription(
        self,
        filename: str,
        content_type: str,
        audio_bytes: bytes,
        model: str = "whisper-medium",
        language: str | None = None,
        prompt: str | None = None,
        temperature: float | None = None,
        response_format: str | None = None,
    ) -> dict[str, Any]:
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

        files = {"file": (filename, audio_bytes, content_type)}

        response = await self.client.post(
            f"{settings.MWS_SETTINGS.MWS_BASE_URL}/audio/transcriptions",
            headers=self._auth_header,
            data=data,
            files=files,
        )
        response.raise_for_status()
        return response.json()

    async def close(self) -> None:
        await self.client.aclose()


mws_client = MWSClient()
