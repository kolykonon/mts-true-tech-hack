from fastapi import APIRouter, HTTPException

from app.core.handlers import MWSRequestHandler
from app.core.schemas import RequestSchema
from app.services.mws_service import mws_client
from app.core.router import router

image_router = APIRouter()


@image_router.post("/images/generations")
async def generate_image(schema: RequestSchema):
    decision = router.decide(schema.model_dump())
    model = decision.model
    prompt = schema.messages[0].content
    if not isinstance(prompt, str):
        raise HTTPException(status_code=400, detail="Image generation prompt must be a string")
    return await MWSRequestHandler.execute(
        mws_client.generate_image(prompt=prompt, model=model),
        operation="images/generations",
        model=model,
    )
