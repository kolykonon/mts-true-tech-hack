from typing import Optional, Dict, Any, List

from pydantic import BaseModel


class MessageSchema(BaseModel):
    role: str
    content: str


class RequestSchema(BaseModel):
    model: str
    messages: list[MessageSchema]
    temperature: float = None
    max_tokens: Optional[int] = None
    n: Optional[int]
    presence_penalty: Optional[float] = None
    frequency_penalty: Optional[float] = None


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
    content: str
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
    presence_penalty: Optional[float] = 0
    frequency_penalty: Optional[float] = 0
