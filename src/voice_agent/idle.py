"""Xử lý im lặng và tự động kết thúc hội thoại (Bài nâng cao D).

Sau N giây im lặng (``USER_IDLE_TIMEOUT_SECS``):
- Lần 1: hỏi lại "Bạn còn câu hỏi nào không?"
- Lần 2: chào tạm biệt và kết thúc phiên.
Khi người dùng nói lại, bộ đếm tự động đặt về 0.
"""

from __future__ import annotations

from dataclasses import dataclass

IDLE_PROMPTS = {
    "vi": (
        "Bạn còn câu hỏi nào không?",
        "Cảm ơn bạn đã trò chuyện. Chúc bạn một ngày tốt lành, hẹn gặp lại nhé!",
    ),
    "en": (
        "Do you have any other questions?",
        "Thank you for chatting. Goodbye!",
    ),
}


@dataclass(frozen=True)
class IdleAction:
    message: str
    should_end: bool
    attempt: int


class IdleTurnController:
    """Điều khiển hành vi khi người dùng im lặng kéo dài."""

    def __init__(self, language: str = "vi", max_prompts: int = 1):
        if max_prompts < 1:
            raise ValueError("max_prompts phải >= 1")
        self.language = language
        self.max_prompts = max_prompts
        self.idle_count = 0

    def on_user_active(self) -> None:
        self.idle_count = 0

    def on_idle(self) -> IdleAction:
        self.idle_count += 1
        prompt_msg, farewell_msg = IDLE_PROMPTS.get(self.language, IDLE_PROMPTS["en"])
        if self.idle_count <= self.max_prompts:
            return IdleAction(message=prompt_msg, should_end=False, attempt=self.idle_count)
        return IdleAction(message=farewell_msg, should_end=True, attempt=self.idle_count)
