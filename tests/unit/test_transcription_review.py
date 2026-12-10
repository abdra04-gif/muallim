"""Находки ревью 2026-12-01 после ADR-0096: закрепление, подписи, названия, карточка правила."""

from datetime import date
from html import escape

import pytest

from muallim.application.breakdown import _arabic
from muallim.domain.curriculum import Curriculum, ItemKind, unit_title
from muallim.domain.quiz import NothingToday, QuizOutcome, Step, next_pick
from muallim.presentation.telegram import screens, texts

R, Z = "L004-05", "L005-05"  # ر ز
D0 = date(2026, 12, 1)


def test_letter_without_recordings_that_passed_reading_is_not_new_again(
    curriculum: Curriculum,
) -> None:
    """Нет записей слогов — буква сразу на ③; прошла ③ — она не «новая» и до срока отдыхает."""
    h = [QuizOutcome(x, Step.READ, 0, True, D0) for _ in range(3) for x in (R, Z)]
    with pytest.raises(NothingToday):
        next_pick(
            curriculum, started=(R, Z), history=h, round_len=0, today=D0, reading_errors={},
            has_audio=lambda _: False,
        )  # fmt: skip


@pytest.mark.parametrize(
    ("signs", "shown"),
    [
        ("اا", "اا"),  # долгая «аа» — буквы, не знак
        ("ٱ", "ٱ"),
        ("وو", "وو"),
        ("َ", "ـَ"),  # знак без буквы — на «ـ»
        ("ُۥۥ", "ـُۥۥ"),
        ("لُ", "لُ"),
        ("", ""),
    ],
)
def test_signs_without_a_letter_sit_on_tatweel_and_letters_stay_as_they_are(
    signs: str, shown: str
) -> None:
    assert _arabic(signs) == shown


def test_titles_starting_with_arabic_lose_the_russian_name_even_without_a_dot(
    curriculum: Curriculum,
) -> None:
    named = [
        les for les in curriculum.lessons if les.title.split(". ", 1)[-1].startswith(("ى ", "و "))
    ]
    assert named, "в программе есть названия «ى читается …» и «و с маленьким …»"
    for lesson in named:
        assert unit_title(lesson) in ("ى", "و"), lesson.title


def test_rule_card_without_text_to_read_says_what_to_do(curriculum: Curriculum) -> None:
    """Картинка с буквами и ни слова — тупик для новичка: одна подсказка «посмотри»."""
    bad = []
    rules = (i for les in curriculum.lessons for i in les.items if i.kind is ItemKind.RULE)
    for item in rules:
        caption = screens.card(curriculum, item, True, False).caption
        alphabet = curriculum.locate(item.id)[0].section == "alphabet"
        hint = texts.CARD_ALPHABET if alphabet else texts.CARD_SAMPLE
        if not item.is_checkable and escape(hint) not in caption:
            bad.append(item.id)
    assert not bad, bad


def test_rules_only_page_does_not_promise_hidden_text() -> None:
    assert "правило" not in texts.PAGE_RULE_ONLY.casefold()
