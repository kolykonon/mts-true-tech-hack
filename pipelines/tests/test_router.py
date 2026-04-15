import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

import pytest
from app.core.config import Settings
from app.services.router_service import Router


@pytest.fixture()
def router():
    return Router()


@pytest.fixture()
def settings():
    return Settings()


def test_correct_user_message_last(router):
    body = {
        "model": "router",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Что на фото?"},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,AAA"},
                    },
                ],
            }
        ],
    }
    messages = body.get("messages") or []
    user_message = router._last_user_message(messages)
    assert user_message == {
        "role": "user",
        "content": [
            {"type": "text", "text": "Что на фото?"},
            {
                "type": "image_url",
                "image_url": {"url": "data:image/png;base64,AAA"},
            },
        ],
    }


def test_manual_override_returns_manual(router):
    body = {
        "model": "mts-anya",
        "messages": [{"role": "user", "content": "Привет"}],
    }
    decision = router.decide(body)

    assert decision == "mts-anya"


def test_default_text_chat(router, settings):
    body = {
        "model": "router",
        "messages": [{"role": "user", "content": "Объясни что такое ИИ"}],
    }
    decision = router.decide(body)

    assert decision == settings.MWS_SETTINGS.LLM_MODEL


def test_vision_when_image_url_present(router, settings):
    body = {
        "model": "router",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Что на фото?"},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,AAA"},
                    },
                ],
            }
        ],
    }
    decision = router.decide(body)
    assert decision == settings.MWS_SETTINGS.VLM_MODEL


def test_image_edit_when_image_and_edit_intent(router, settings):
    body = {
        "model": "router",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Убери фон и сделай ярче"},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,AAA"},
                    },
                ],
            }
        ],
    }
    decision = router.decide(body)

    assert decision == settings.MWS_SETTINGS.IMAGE_GEN_MODEL


def test_image_gen_when_text_intent(router, settings):
    body = {
        "model": "router",
        "messages": [{"role": "user", "content": "Нарисуй кота в стиле пиксель-арт"}],
    }
    decision = router.decide(body)

    assert decision == settings.MWS_SETTINGS.IMAGE_GEN_MODEL


def test_image_has_priority_over_image_gen(router, settings):
    """
    Если пришла картинка и текст "нарисуй..." (но не edit intent),
    роутер по текущим правилам должен выбрать VLM (анализ картинки),
    а не генерацию новой картинки.
    """
    body = {
        "model": "router",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Нарисуй так же, как тут"},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,AAA"},
                    },
                ],
            }
        ],
    }
    decision = router.decide(body)

    assert decision == settings.MWS_SETTINGS.VLM_MODEL
