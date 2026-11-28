"""Виджеты Telegram (Bot API 10.4, 2026-11-09; ADR-0091) — главная как в демо.

Документация прочитана 2026-11-21 (core.telegram.org/bots/widgets, /bots/api). aiogram 3.31 виджетов
не знает, поэтому здесь свои методы (``sendWidget``, ``answerWidgetQuery``) и перехват апдейта
``widget_query`` до того, как диспетчер его отбросит. Нажатие в виджете бот превращает в обычное
нажатие кнопки (``callback_query`` с особым номером) и прогоняет через диспетчер: все экраны и
проверки — те же, что у кнопок. Виджет только рисует; правила, оценка и состояние — на сервере.

Ограничения Telegram: HTML ≤ 32 768 байт и ≤ 4096 байт после zlib 9; ``chat_data`` ≤ 1024 байт;
запрос из виджета — 1–64 байта, на каждый — ответ за 15 с (иначе у виджета TIMEOUT).
"""

import logging
import re
import zlib
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any, Final

from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.methods import TelegramMethod
from aiogram.types import CallbackQuery, Chat, InlineKeyboardMarkup, Message, TelegramObject, Update
from aiogram.types import User as TgUser

from muallim.presentation.telegram.callbacks import (
    HomeGo,
    Lessons,
    LetterOpen,
    Quiz,
    ShowProgress,
    ShowSettings,
)
from muallim.presentation.telegram.screens import home_state

logger = logging.getLogger(__name__)

HTML_LIMIT: Final = 32_768
ZLIB_LIMIT: Final = 4096
QUERY_LIMIT: Final = 64  # байт в запросе из виджета
ASSETS: Final = Path(__file__).parent / "assets" / "widgets"
NAMES: Final = frozenset({"home"})
SYNTHETIC: Final = "widget:"  # номер «нажатия» из виджета; ответ на него гасит bootstrap

__all__ = ("AnswerWidgetQuery", "SendWidget", "callback_for", "home_state", "load_html")


class SendWidget(TelegramMethod[Message]):
    """``sendWidget`` (Bot API 10.4): виджет в личный чат; подпись — для приложений без виджетов."""

    __returning__ = Message
    __api_method__ = "sendWidget"

    chat_id: int | str
    html: str
    chat_data: str | None = None
    public_data: str | None = None
    caption: str | None = None
    parse_mode: str | None = "HTML"
    allow_queries: bool = True
    reply_markup: InlineKeyboardMarkup | None = None


class AnswerWidgetQuery(TelegramMethod[bool]):
    """``answerWidgetQuery``: ответ на запрос виджета — каждому, даже на ошибочный, за 15 с."""

    __returning__ = bool
    __api_method__ = "answerWidgetQuery"

    widget_query_id: str
    data: str | None = None


@cache
def load_html(name: str) -> str:
    """HTML виджета из assets; имя — только из ``NAMES`` (из папки не выйти)."""
    if name not in NAMES:
        raise KeyError(name)
    html = (ASSETS / f"{name}.html").read_text(encoding="utf-8")
    raw = html.encode()
    if len(raw) > HTML_LIMIT or len(zlib.compress(raw, 9)) > ZLIB_LIMIT:
        raise ValueError(f"Виджет {name} больше лимита Telegram")
    return html


# ---------- нажатия в виджете → обычные кнопки ----------
_SIMPLE: Final = {
    "go": HomeGo(),
    "list": Lessons(),
    "rev": Quiz(),
    "prog": ShowProgress(),
    "set": ShowSettings(),
}
_LETTER = re.compile(r"l:(\d{1,2})")
LETTERS: Final = 28


def callback_for(data: str) -> str | None:
    """Запрос виджета → ``callback_data`` обычной кнопки; незнакомое или испорченное — None."""
    if not data or len(data.encode()) > QUERY_LIMIT:
        return None
    if data in _SIMPLE:
        return _SIMPLE[data].pack()
    m = _LETTER.fullmatch(data)
    if m and int(m.group(1)) < LETTERS:
        return LetterOpen(i=int(m.group(1))).pack()
    return None


class WidgetQueries(BaseMiddleware):
    """Перехват ``widget_query`` (aiogram его не знает): ответить и выполнить как кнопку."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        raw = (event.model_extra or {}).get("widget_query") if isinstance(event, Update) else None
        if not isinstance(raw, dict):
            return await handler(event, data)
        bot: Bot = data["bot"]
        dispatcher: Dispatcher = data["dispatcher"]
        query_id = str(raw.get("id", ""))
        with suppress(TelegramAPIError):  # ответ — первым и всегда, даже на мусор
            await bot(AnswerWidgetQuery(widget_query_id=query_id))
        packed = callback_for(str(raw.get("data", "")))
        chat, user, message_id = raw.get("chat"), raw.get("from"), raw.get("message_id")
        if packed is None or not isinstance(chat, dict) or not isinstance(user, dict):
            return None
        if chat.get("type") != "private" or chat.get("id") != user.get("id") or not message_id:
            return None  # виджеты — только в личном чате с ботом (Bot API 10.4)
        query = CallbackQuery(
            id=f"{SYNTHETIC}{chat['id']}:{query_id}",  # чат — для всплывающих ответов
            from_user=TgUser.model_validate(user),
            chat_instance=str(raw.get("chat_instance", "")),
            data=packed,
            message=Message(
                message_id=int(message_id),
                date=datetime.now(UTC),
                chat=Chat(id=int(chat["id"]), type="private"),
            ),
        )
        assert isinstance(event, Update)  # noqa: S101 — raw взят только из Update
        update = Update(update_id=event.update_id, callback_query=query)
        await dispatcher.feed_update(bot, update)
        return None


def setup_widgets(dp: Dispatcher) -> None:
    """Подключить виджеты к диспетчеру (запуск бота, тесты)."""
    dp.update.outer_middleware(WidgetQueries())
