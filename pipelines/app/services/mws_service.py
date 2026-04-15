import logging
from typing import Any, AsyncIterator

import httpx

from app.config import settings
from app.core.schemas import RequestSchema, MessageSchema

logging.basicConfig(level=logging.INFO)


class MWSClient:
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.client = httpx.AsyncClient(
            proxy=None,
            timeout=30.0,
        )
        self.url = settings.MWS_SETTINGS.MWS_BASE_URL

    @property
    def _auth_header(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {settings.MWS_SETTINGS.MWS_API_KEY}"}

    async def get_mws_models(self) -> list[dict[str, Any]]:
        """Получить список моделей MWS GPT."""
        self.logger.info("Получение списка моделей MWS GPT")
        response = await self.client.get(
            f"{self.url}/models",
            headers=self._auth_header,
        )
        response.raise_for_status()
        return response.json().get("data", [])

    async def chat_completion(
        self,
        model: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.7,
        max_tokens: int | None = None,
        n: int = 1,
        presence_penalty: float = 0.0,
        frequency_penalty: float = 0.0,
    ) -> dict[str, Any]:
        # Передаем messages напрямую как dict, без Pydantic-валидации.
        # RequestSchema с MessageSchema может сломаться если content — это list (VLM).
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,  # <- напрямую, без MessageSchema(**m)
            "temperature": temperature,
            "n": n,
            "presence_penalty": presence_penalty,
            "frequency_penalty": frequency_penalty,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        self.logger.info("Chat completion запрос к модели: %s", model)
        response = await self.client.post(
            f"{self.url}/chat/completions",
            headers=self._auth_header,
            json=payload,
        )
        response.raise_for_status()
        self.logger.debug("Chat completion успешно выполнен")
        return response.json()

    async def chat_completion_stream(
        self,
        model: str,
        messages: list[dict[str, Any]],
    ) -> AsyncIterator[bytes]:
        """
        Стриминговый вызов MWS GPT.
        Принимает готовый список messages (уже с системным промптом от Оркестратора).
        """
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
        }
        self.logger.info("Stream completion запрос к модели: %s", model)
        async with self.client.stream(
            "POST",
            f"{self.url}/chat/completions",
            headers=self._auth_header,
            json=payload,
        ) as response:
            response.raise_for_status()
            self.logger.debug("Stream от модели %s успешно открыт", model)
            async for chunk in response.aiter_bytes():
                yield chunk

    async def get_embedding(
        self,
        text: str,
        model: str = settings.MWS_SETTINGS.EMBEDDING_MODEL,
    ) -> list[float]:
        """Получить эмбеддинг для одного текста."""
        self.logger.info("Запрос эмбеддинга, модель: %s", model)
        response = await self.client.post(
            f"{self.url}/embeddings",
            headers=self._auth_header,
            json={"model": model, "input": text},
        )
        response.raise_for_status()
        data: dict[str, Any] = response.json()
        self.logger.debug("Эмбеддинг успешно получен")
        return data["data"][0]["embedding"]

    async def get_embeddings(
        self,
        texts: list[str],
        model: str = settings.MWS_SETTINGS.EMBEDDING_MODEL,
    ) -> list[list[float]]:
        """Получить эмбеддинги для списка текстов одним батч-запросом."""
        if not texts:
            return []

        self.logger.info(
            "Батч-запрос эмбеддингов, модель: %s, кол-во: %d", model, len(texts)
        )
        response = await self.client.post(
            f"{self.url}/embeddings",
            headers=self._auth_header,
            json={"model": model, "input": texts},
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        items: list[dict] = data.get("data", [])

        if not isinstance(items, list):
            raise RuntimeError("Invalid embeddings response: 'data' must be a list")

        try:
            items = sorted(items, key=lambda x: int(x.get("index", 0)))
        except Exception:
            pass

        embeddings: list[list[float]] = []
        for item in items:
            emb = item.get("embedding")
            if not isinstance(emb, list):
                raise RuntimeError(
                    "Invalid embeddings response item: missing 'embedding'"
                )
            embeddings.append(emb)

        if len(embeddings) != len(texts):
            raise RuntimeError(
                f"Embeddings count mismatch: requested={len(texts)}, got={len(embeddings)}"
            )

        self.logger.debug("Батч-эмбеддинги успешно получены")
        return embeddings

    async def generate_image(
        self,
        prompt: str,
        model: str = "qwen-image",
    ) -> str:
        """Генерация изображения по текстовому описанию. Возвращает URL."""
        self.logger.info("Запрос генерации изображения, модель: %s", model)
        response = await self.client.post(
            f"{self.url}/images/generations",
            headers=self._auth_header,
            json={"model": model, "prompt": prompt, "size": "1024x1024", "seed": "1"},
        )
        response.raise_for_status()
        data: dict[str, Any] = response.json()
        image_url: str = data["data"][0]["url"]
        self.logger.debug("Изображение успешно сгенерировано: %s", image_url)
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
        """Транскрипция аудио в текст через Whisper."""
        data: dict[str, str] = {"model": model}
        if language:
            data["language"] = language
        if prompt:
            data["prompt"] = prompt
        if temperature is not None:
            data["temperature"] = str(temperature)
        if response_format:
            data["response_format"] = response_format

        self.logger.info("Запрос транскрипции аудио, модель: %s", model)
        response = await self.client.post(
            f"{self.url}/audio/transcriptions",
            headers=self._auth_header,
            data=data,
            files={"file": (filename, audio_bytes, content_type)},
        )
        response.raise_for_status()
        self.logger.debug("Транскрипция аудио успешно выполнена")
        return response.json()

    async def close(self) -> None:
        await self.client.aclose()


mws_client = MWSClient()
