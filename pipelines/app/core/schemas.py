from typing import Optional, Dict, Any, List, Union
from pydantic import BaseModel, field_validator


class MessageSchema(BaseModel):
    role: str
    content: Union[str, list]


class RequestSchema(BaseModel):
    model: str
    messages: list[MessageSchema]
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    n: Optional[int] = 1
    presence_penalty: Optional[float] = 0.0
    frequency_penalty: Optional[float] = 0.0


class Message(BaseModel):
    role: str
    content: str


class Choice(BaseModel):
    index: int
    message: Message
    finish_reason: str


class Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int

    @classmethod
    def from_mws(cls, raw: dict) -> "Usage":
        """
        Нормализует ответ MWS: он может вернуть
        response_tokens вместо completion_tokens.
        """
        return cls(
            prompt_tokens=raw.get("prompt_tokens", 0),
            completion_tokens=(
                raw.get("completion_tokens")
                or raw.get("response_tokens", 0)
            ),
            total_tokens=raw.get("total_tokens", 0),
        )


class CompletionsResponse(BaseModel):
    id: str
    object: str
    created: int
    model: str
    choices: list[Choice]
    usage: Usage


class Embedding(BaseModel):
    object: str
    embedding: list[float]
    index: int


class EmbeddingResponse(BaseModel):
    object: str
    data: list[Embedding]
    model: str
    usage: Usage


class Model(BaseModel):
    id: str
    object: str
    created: int
    owned_by: str


class ModelsResponse(BaseModel):
    object: str
    data: list[Model]


class ErrorContent(BaseModel):
    message: str
    type: str
    code: int


class ErrorResponse(BaseModel):
    error: ErrorContent


class OpenWebUIMessage(BaseModel):
    id: Optional[str] = None
    role: str
    content: Union[str, list]  # <- list для VLM
    parentId: Optional[str] = None
    childrenIds: Optional[List[str]] = None
    timestamp: Optional[int] = None
    models: Optional[List[str]] = None


class OpenWebUIChatRequest(BaseModel):
    model: str
    messages: List[OpenWebUIMessage]
    stream: bool = False
    chat_id: Optional[str] = None
    session_id: Optional[str] = None
    features: Optional[Dict[str, Any]] = {}
    variables: Optional[Dict[str, Any]] = {}
    background_tasks: Optional[Dict[str, Any]] = {}
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None
    n: Optional[int] = 1
    presence_penalty: Optional[float] = 0.0
    frequency_penalty: Optional[float] = 0.0