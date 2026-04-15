from __future__ import annotations

from app.core.router import Router, TaskType


class TestRouterContext:
    def test_detects_image_in_conversation_history(self):
        router = Router()

        body = {
            "model": "router",
            "messages": [
                {"role": "user", "content": "Смотри"},
                {"role": "assistant", "content": "Ок"},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Что на фото?"},
                        {"type": "image_url", "image_url": {"url": "https://example.test/img.png"}},
                    ],
                },
                {"role": "user", "content": "А теперь сделай темнее"},
            ],
        }

        decision = router.decide(body)

        assert decision.task == TaskType.IMAGE_EDIT

    def test_reuses_previous_image_task_for_follow_up(self):
        router = Router()

        body = {
            "model": "router",
            "messages": [{"role": "user", "content": "Ещё раз"}],
        }

        decision = router.decide(body, previous_task=TaskType.IMAGE_GEN)

        assert decision.task == TaskType.IMAGE_GEN
        assert decision.model == "qwen-image-lightning"

