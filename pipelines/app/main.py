from fastapi import FastAPI

from app.api.v1.router import router

app = FastAPI(title="Pipeline", version="1.0", description="OpenAI-like API")
app.include_router(router)


@app.get("/health")
def healthcheck():
    """
    Метод для проверки состояния API
    """
    return {"status": "ok"}
