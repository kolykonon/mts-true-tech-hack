import time
import uuid

from fastapi import APIRouter, HTTPException

from app.core.handlers import MWSRequestHandler
from app.core.schemas import (
    CompletionsResponse,
    Choice,
    Message,
    Usage,
    OpenWebUIChatRequest,
)
from app.services.mws_service import mws_client
from app.services.router_service import router

chat_router = APIRouter()


@chat_router.post("/chat/completions", response_model=CompletionsResponse)
async def chat_completions(schema: OpenWebUIChatRequest):
    user_messages = [m for m in schema.messages if m.role == "user"]
    if not user_messages:
        raise HTTPException(400, "No user message found")

    last_user_message = user_messages[-1]
    user_content = last_user_message.content

    # Подставляем переменные из Open WebUI
    variables = schema.variables or {}
    for var_name, var_value in variables.items():
        user_content = user_content.replace(var_name, str(var_value))

    # Выбираем модель через ваш router
    model = router.decide(schema.model_dump())

    # Отправляем в MWS
    response = await MWSRequestHandler.execute(
        mws_client.chat_completion(
            model=model,
            user_text=user_content,
            temperature=schema.temperature or 0.7,
            max_tokens=schema.max_tokens,
            n=schema.n or 1,
            presence_penalty=schema.presence_penalty or 0,
            frequency_penalty=schema.frequency_penalty or 0,
        ),
        operation="/chat/completions",
        model=model,
    )

    choices = []
    for index, choice in enumerate(response["choices"]):
        message = Message(role="assistant", content=choice["message"]["content"])
        choices.append(
            Choice(
                index=index,
                message=message,
                finish_reason=choice["finish_reason"],
            )
        )

    usage = Usage(**response["usage"])
    return CompletionsResponse(
        id=uuid.uuid4().hex,
        object="chat.completion",
        created=int(time.time()),
        model=response["model"],
        choices=choices,
        usage=usage,
    )
