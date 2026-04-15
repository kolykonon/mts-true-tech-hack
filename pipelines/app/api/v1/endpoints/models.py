import logging

from fastapi import APIRouter

from app.core.handlers import mws_handler
from app.core.schemas import Model, ModelsResponse
from app.services.mws_service import mws_client

models_router = APIRouter()

logger = logging.getLogger(__name__)


@models_router.get("/models", response_model=ModelsResponse)
async def get_models():
    models = await mws_handler.execute(mws_client.get_mws_models(), operation="models")
    models = [Model(**model).model_dump() for model in models]
    models.append(
        Model(
            id="router",
            object="model",
            created=17581585181,
            owned_by="red-whale",
        ).model_dump()
    )

    models.reverse()
    return ModelsResponse(
        object="list",
        data=models,
    )
