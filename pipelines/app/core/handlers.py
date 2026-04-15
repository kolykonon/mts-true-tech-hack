import logging
from typing import TypeVar, Awaitable

from httpx import HTTPError, TimeoutException, ConnectError

from app.core.exceptions import MWSTimeoutError, MWSConnectionError, MWSResponseError

logger = logging.getLogger(__name__)
T = TypeVar("T")


class MWSRequestHandler:
    @staticmethod
    async def execute(coroutine: Awaitable[T], operation: str, model: str = None) -> T:
        log_message = f"GET api/v1/{operation}"
        if model:
            log_message += f" model={model}"

        logger.info(log_message)

        try:
            return await coroutine
        except ConnectError as err:
            logger.error(f"Error while connecting to MWS API: {err}")
            raise MWSConnectionError
        except TimeoutException as err:
            logger.error(f"Timeout while connecting to MWS API: {err}")
            raise MWSTimeoutError
        except HTTPError as err:
            logger.error(f"MWS API вернул ошибку: {err}")
            raise MWSResponseError(f"MWS API вернул ошибку: {err}")


mws_handler = MWSRequestHandler()
