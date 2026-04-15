from fastapi import APIRouter

from app.core.handlers import MWSRequestHandler
from app.core.schemas import RequestSchema
from app.services.mws_service import mws_client
from app.services.router_service import router

image_router = APIRouter()


@image_router.post("/images/generations")
async def generate_image(schema: RequestSchema):
    model = router.decide(schema.model_dump())
    return await MWSRequestHandler.execute(
        mws_client.generate_image(prompt=schema.messages[0].content, model=model),
        operation="images/generations",
        model=model,
    )
