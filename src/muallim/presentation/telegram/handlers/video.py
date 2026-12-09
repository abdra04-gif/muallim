"""Ролик «🎬 Как произносить» (FR-56, ADR-0074): кнопка ``Watch`` с карточки алфавита и после
попытки на ней (``breakdown``/``sheet`` — только для старых кнопок, новые не ставятся);
авторолик над карточкой — ``show_card`` (handlers/reference.py).

Просмотр (``video_played``) пишется только после того, как ролик ушёл в Telegram.
"""

import logging
from typing import Final

from aiogram import Bot, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message

from muallim.application.ports.storage import Video
from muallim.presentation.telegram import texts
from muallim.presentation.telegram.callbacks import Watch
from muallim.presentation.telegram.display import Display

logger: Final = logging.getLogger(__name__)
router: Final = Router(name="learner.video")

SOURCES: Final = frozenset({"card", "after", "breakdown", "sheet"})  # ``from`` кнопок; auto — сам


async def send_articulation(
    bot: Bot, chat_id: int, display: Display, video: Video
) -> Message | None:
    """Отправить ролик; не ушёл — предупреждение в лог (с ключом ролика) и None."""
    try:
        return await display.send_video(bot, chat_id, video)
    except TelegramAPIError:
        logger.warning("Ролик %s не отправлен", video.key, exc_info=True)
        return None


@router.callback_query(Watch.filter())
async def cb_watch(cb: CallbackQuery) -> None:
    """Кнопка ролика из старого сообщения: роликов нет (в кадрах русская транскрипция)."""
    await cb.answer(texts.STALE_BUTTON, show_alert=True)
