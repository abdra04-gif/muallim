"""Виджет главной в боте (Bot API 10.4; ADR-0091, кусок A): отправка и нажатия.

/start присылает главную виджетом ``sendWidget`` (HTML из демо, состояние — ``chat_data``, подпись
— для приложений без виджетов, кнопки под ним — запасной путь). Нажатие в виджете приходит
апдейтом ``widget_query``: бот отвечает ``answerWidgetQuery`` (в течение 15 с) и выполняет то же,
что обычная кнопка, — прогресс, уроки, настройки, «▶ Продолжить».
"""

import json
from collections.abc import Callable
from typing import Any

import pytest
from aiogram import Dispatcher
from aiogram.types import Update

from muallim.presentation.telegram import texts
from muallim.presentation.telegram.callbacks import Consent
from muallim.presentation.telegram.widgets import AnswerWidgetQuery, SendWidget, setup_widgets
from tests.integration.test_bot_flow import Learner, bot_app, learner_factory  # noqa: F401

pytestmark = pytest.mark.integration


@pytest.fixture
def widget_dp(bot_app: tuple[Dispatcher, Any]) -> Dispatcher:  # noqa: F811
    dp, _ = bot_app
    setup_widgets(dp)
    return dp


async def _home(make: Callable[[int], Learner]) -> Learner:
    ali = make(7001)
    await ali.write("/start")
    await ali.press(Consent(granted=False))
    return ali


def _widgets(ali: Learner) -> list[SendWidget]:
    return [c for c in ali.tg.calls if isinstance(c, SendWidget)]


async def _tap(ali: Learner, dp: Dispatcher, data: str) -> None:
    """Нажатие в виджете последней главной: апдейт widget_query, как его шлёт Telegram."""
    sent = ali.tg.shown[-1]
    n = len(ali.tg.calls)
    raw = {
        "update_id": 9000 + n,
        "widget_query": {
            "id": f"wq{n}",
            "from": {"id": ali.user.id, "is_bot": False, "first_name": "У", "language_code": "ru"},
            "chat": {"id": ali.user.id, "type": "private"},
            "message_id": sent.message_id,
            "chat_instance": "ci",
            "type": {"type": "data"},
            "data": data,
        },
    }
    await dp.feed_update(ali.bot, Update.model_validate(raw, context={"bot": ali.bot}))


async def test_home_is_sent_as_the_demo_widget(
    widget_dp: Dispatcher,
    learner_factory: Callable[[int], Learner],  # noqa: F811
) -> None:
    ali = await _home(learner_factory)
    sent = _widgets(ali)[-1]
    assert "TelegramWidget" in sent.html and sent.allow_queries is True
    state = json.loads(sent.chat_data or "{}")
    assert state["nl"] == 0 and len(state["L"]) == 28
    assert "Ассаляму алейкум" in (sent.caption or "")  # для приложений без виджетов
    assert sent.reply_markup is not None  # запасной путь: обычные кнопки под виджетом


@pytest.mark.parametrize(
    ("data", "shows"),
    [("prog", "📊"), ("set", texts.SETTINGS.split("\n")[0]), ("list", "📚")],
)
async def test_tap_in_widget_answers_and_opens_the_screen(
    widget_dp: Dispatcher,
    learner_factory: Callable[[int], Learner],  # noqa: F811
    data: str,
    shows: str,
) -> None:
    ali = await _home(learner_factory)
    before = len(ali.tg.shown)
    await _tap(ali, widget_dp, data)
    answers = [c for c in ali.tg.calls if isinstance(c, AnswerWidgetQuery)]
    assert answers and answers[-1].widget_query_id.startswith("wq"), "каждый запрос — с ответом"
    assert len(ali.tg.shown) > before and shows in ali.tg.texts()[-1]


async def test_go_in_widget_opens_the_first_page_for_a_newcomer(
    widget_dp: Dispatcher,
    learner_factory: Callable[[int], Learner],  # noqa: F811
) -> None:
    ali = await _home(learner_factory)
    await _tap(ali, widget_dp, "go")
    assert "Арабский алфавит" in ali.tg.texts()[-1]  # сразу алфавит — как «▶️ Начать первый урок»


async def test_bad_request_is_answered_and_changes_nothing(
    widget_dp: Dispatcher,
    learner_factory: Callable[[int], Learner],  # noqa: F811
) -> None:
    ali = await _home(learner_factory)
    before = len(ali.tg.shown)
    await _tap(ali, widget_dp, "drop;table")
    assert [c for c in ali.tg.calls if isinstance(c, AnswerWidgetQuery)], "ответ и на мусор"
    assert len(ali.tg.shown) == before
