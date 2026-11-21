"""Главная «Муаллим 2.0» — как в демо (автор 2026-11-21, кусок A; docs/design/widgets/v3/home.html).

«🌙 Ассаляму алейкум!», «Этап I · все 28 букв», счётчики «Буквы N из 28 · уроки N из 15 · 🔥»,
карта букв (картинка), одна большая кнопка — «▶️ Начать первый урок» или «▶️ Продолжить: урок N»
(N — номер урока-страницы), ниже «📚 Уроки · 🔁 Повторение» и «📊 Прогресс · ⚙️ Настройки».
«⋯ Ещё» больше нет: «Как заниматься», «Знаки», «Наизусть» — в ⚙️ Настройках.
"""

from typing import Any

import pytest
from aiogram.types import InlineKeyboardMarkup

from muallim.application.use_cases.progress import LessonProgress, Progress
from muallim.domain.curriculum import Curriculum
from muallim.domain.settings import LearnerSettings
from muallim.presentation.telegram import callbacks as cb
from muallim.presentation.telegram import render, screens, texts


@pytest.fixture(autouse=True)
def _captions_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render, "available", lambda: False)


def _rows(kb: InlineKeyboardMarkup) -> list[list[tuple[str, Any]]]:
    return [[(b.text, b.callback_data) for b in row] for row in kb.inline_keyboard]


def _progress(
    c: Curriculum, done: frozenset[str] = frozenset(), attempts: int = 0, current: str = ""
) -> Progress:
    lessons = tuple(
        LessonProgress(les, len(les.practice_items) if les.id in done else 0, ())
        for les in c.lessons
    )
    item = c.item(current) if current else None
    return Progress(lessons, attempts_total=attempts, continue_item=item, streak_days=2)


def _letter_lessons(c: Curriculum) -> list[str]:
    return [les.id for les in c.lessons if les.section == "letter"]


def test_home_caption_is_stage_one_with_counters(curriculum: Curriculum) -> None:
    s = screens.home(curriculum, _progress(curriculum))
    assert "Ассаляму алейкум" in s.caption and "Этап I · все 28 букв" in s.caption
    assert "Буквы: <b>0 из 28</b>" in s.caption and "уроки: <b>0 из 15</b>" in s.caption
    assert "🔥" in s.caption


def test_letters_and_lessons_are_counted(curriculum: Curriculum) -> None:
    done = frozenset(_letter_lessons(curriculum)[:2])
    s = screens.home(curriculum, _progress(curriculum, done, attempts=5, current="L006-01"))
    assert "Буквы: <b>2 из 28</b>" in s.caption


def test_home_buttons_follow_the_demo(curriculum: Curriculum) -> None:
    rows = _rows(screens.home(curriculum, _progress(curriculum)).keyboard)
    assert [[t for t, _ in r] for r in rows] == [
        [texts.START_BUTTON],
        [texts.LESSONS_BUTTON, texts.REVIEW_BUTTON],
        [texts.PROGRESS_BUTTON, texts.SETTINGS_BUTTON],
    ]
    assert texts.REVIEW_BUTTON == "🔁 Повторение"
    labels = [t for r in rows for t, _ in r]
    assert "⋯ Ещё" not in labels and "🧠 Закрепление" not in labels


def test_returning_learner_continues_by_lesson_number(curriculum: Curriculum) -> None:
    item = curriculum.lessons[3].items[0]  # урок с. 11 — второй урок-страница
    p = _progress(curriculum, attempts=3, current=item.id)
    (label, data), *_ = _rows(screens.home(curriculum, p).keyboard)[0]
    page_no = [pg.number for pg in curriculum.pages()].index(
        curriculum.page_of(item.id)[0].number
    ) + 1
    assert label == f"▶️ Продолжить: урок {page_no}"
    assert data == cb.GoItem(item_id=item.id).pack()


def test_progress_and_settings_buttons_open_their_screens(curriculum: Curriculum) -> None:
    rows = _rows(screens.home(curriculum, _progress(curriculum)).keyboard)
    data = dict(rows[1] + rows[2])
    assert data[texts.PROGRESS_BUTTON] == cb.ShowProgress().pack()
    assert data[texts.SETTINGS_BUTTON] == cb.ShowSettings().pack()
    assert data[texts.REVIEW_BUTTON] == cb.Quiz().pack()  # экран «Повторение» — кусок D


def test_settings_keep_what_was_under_more() -> None:
    labels = [t for r in _rows(screens.settings(LearnerSettings()).keyboard) for t, _ in r]
    for moved in (texts.HELP_BUTTON, texts.SIGNS_BUTTON, texts.MEMORY_BUTTON):
        assert moved in labels, moved
