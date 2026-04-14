from fastapi import FastAPI, APIRouter

from app.services.mws_client import mws_client

app = FastAPI(title="Pipeline", version="1.0", description="OpenAI-like API")
router = APIRouter(prefix="/api/v1", tags=["OpenAI-like API"])


@router.get("/models")
async def get_models():
    mws_models = await mws_client.get_mws_models()
    mws_models.append(
        {
            "id": "orchestrator-model",
            "object": "model",
            "created": "1677610602",
            "owned_by": "red-whale",
        }
    )
    mws_models.reverse()
    return {"data": mws_models}


app.include_router(router)


@app.get("/health")
def healthcheck():
    """
    Метод для проверки состояния API
    """
    return {"status": "ok"}
