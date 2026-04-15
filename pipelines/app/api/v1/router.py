from fastapi import APIRouter

from app.api.v1.endpoints import models, chat, embedding, image

router = APIRouter(prefix="/api/v1", tags=["OpenAI-like API"])

router.include_router(models.models_router)
router.include_router(chat.chat_router)
router.include_router(embedding.embedding_router)
router.include_router(image.image_router)
