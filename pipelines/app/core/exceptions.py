from fastapi import HTTPException


class MWSConnectionError(HTTPException):
    """Ошибка подключения к MWS API"""

    def __init__(self):
        super().__init__(
            status_code=503,
            detail="Сервис недоступен. Не удалось подключиться к MWS API.",
        )


class MWSTimeoutError(HTTPException):
    """Таймаут MWS API"""

    def __init__(self):
        super().__init__(
            status_code=504, detail="Сервис не ответил в отведённое время."
        )


class MWSResponseError(HTTPException):
    """Ошибка ответа MWS API"""

    def __init__(self, detail: str):
        super().__init__(
            status_code=502, detail=f"Ошибка при обращении к MWS API: {detail}"
        )
