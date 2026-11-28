"""Виджеты Telegram (Bot API 10.4, 2026-11-09) — главная как в демо (ADR-0091, кусок A).

Документация прочитана 2026-11-21: core.telegram.org/bots/widgets, /bots/api (sendWidget,
answerWidgetQuery, WidgetQuery). Виджет — HTML ≤ 32 768 байт и ≤ 4096 байт после zlib 9, состояние
``chat_data`` ≤ 1024 байт, запрос из виджета — 1–64 байта, ответ — в течение 15 с. aiogram 3.31
виджетов не знает: методы — свои (``presentation/telegram/widgets.py``), запрос виджета бот
превращает в обычное нажатие кнопки и прогоняет через диспетчер.
"""

import json
import zlib

import pytest

from muallim.application.use_cases.progress import LessonProgress, Progress
from muallim.domain.curriculum import Curriculum
from muallim.presentation.telegram import callbacks as cb
from muallim.presentation.telegram import render, screens, widgets


@pytest.fixture(autouse=True)
def _captions_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render, "available", lambda: False)


def _progress(c: Curriculum, attempts: int = 0, current: str = "") -> Progress:
    lessons = tuple(LessonProgress(les, 0, ()) for les in c.lessons)
    item = c.item(current) if current else None
    return Progress(lessons, attempts_total=attempts, continue_item=item, streak_days=3)


# ---------- HTML ----------
def test_home_widget_fits_telegram_limits() -> None:
    html = widgets.load_html("home").encode()
    assert len(html) <= widgets.HTML_LIMIT == 32_768
    assert len(zlib.compress(html, 9)) <= widgets.ZLIB_LIMIT == 4096
    assert b"<script src" not in html and b"fetch(" not in html  # сети у виджета нет


def test_unknown_widget_is_an_error() -> None:
    with pytest.raises(KeyError):
        widgets.load_html("../secrets")


# ---------- состояние главной ----------
def test_home_state_is_small_json_the_widget_understands(curriculum: Curriculum) -> None:
    state = json.loads(widgets.home_state(curriculum, _progress(curriculum)))
    assert len(widgets.home_state(curriculum, _progress(curriculum)).encode()) <= 1024
    assert state["lg"] == "ru" and state["k"] == 3
    assert len(state["L"]) == 28 and len(state["m"]) == 28
    assert set(state["m"]) <= set("NCDR")
    assert state["nl"] == 0  # новичок: «▶ Начать · сначала — алфавит»
    assert (state["n"], state["P"]) == (0, 0)


def test_home_state_names_the_lesson_to_continue(curriculum: Curriculum) -> None:
    item = curriculum.page(11).items[0]
    state = json.loads(widgets.home_state(curriculum, _progress(curriculum, 3, item.id)))
    page_no = [pg.number for pg in curriculum.pages()].index(11) + 1
    assert state["nl"] == page_no
    assert "C" in state["m"]  # текущая буква отмечена на карте


def test_home_screen_carries_the_widget(curriculum: Curriculum) -> None:
    s = screens.home(curriculum, _progress(curriculum))
    assert s.widget is not None and s.widget.name == "home"
    assert json.loads(s.widget.chat_data)["nl"] == 0


# ---------- нажатия в виджете → обычные кнопки ----------
@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ("go", cb.HomeGo()),
        ("list", cb.Lessons()),
        ("rev", cb.Quiz()),
        ("prog", cb.ShowProgress()),
        ("set", cb.ShowSettings()),
        ("l:0", cb.LetterOpen(i=0)),
        ("l:27", cb.LetterOpen(i=27)),
    ],
)
def test_widget_request_becomes_a_button(data: str, expected: object) -> None:
    assert widgets.callback_for(data) == expected.pack()  # type: ignore[attr-defined]


@pytest.mark.parametrize("data", ["", "x", "l:", "l:28", "l:-1", "l:1x", "go;rm", "a" * 65])
def test_unknown_or_bad_request_is_ignored(data: str) -> None:
    assert widgets.callback_for(data) is None


# ---------- методы Bot API 10.4 ----------
def test_send_widget_method_matches_the_api() -> None:
    method = widgets.SendWidget(chat_id=1, html="<b>x</b>", chat_data="{}", caption="c")
    assert method.__api_method__ == "sendWidget"
    dumped = method.model_dump(exclude_none=True)
    assert dumped["html"] == "<b>x</b>" and dumped["chat_data"] == "{}"
    assert dumped["allow_queries"] is True  # без него виджет не может ничего попросить


def test_answer_widget_query_method_matches_the_api() -> None:
    method = widgets.AnswerWidgetQuery(widget_query_id="q1")
    assert method.__api_method__ == "answerWidgetQuery"
    assert method.model_dump(exclude_none=True) == {"widget_query_id": "q1"}
