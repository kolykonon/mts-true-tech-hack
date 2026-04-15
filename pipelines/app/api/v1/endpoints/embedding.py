from fastapi import APIRouter

from app.core.handlers import MWSRequestHandler
from app.core.schemas import RequestSchema, Embedding, EmbeddingResponse, Usage
from app.services.mws_service import mws_client

embedding_router = APIRouter()


@embedding_router.post("/embedding")
async def get_embedding(schema: RequestSchema):
    embedding = await MWSRequestHandler.execute(
        mws_client.get_embedding(text=schema.messages[0].content, model=schema.model),
        operation="embedding",
        model=schema.model,
    )
    embedding_object = Embedding(
        object="embedding", embedding=embedding["data"][0]["embedding"], index=0
    )
    usage = Usage(**embedding["usage"])
    return EmbeddingResponse(
        object="list", data=[embedding_object], model=schema.model, usage=usage
    )
