"""Тексты «вариантов карточки» и экрана суры — утверждены автором 2026-11-20 дословно (FR-70 п. 3,
5, 6, ч. 7; FR-57; ADR-0088).

Проверяется дословный текст и где он показывается. Признаки — поля ``RecitationResult``
(предложение): ``unheard`` (тишина) и ``forced_pass`` (второе «ещё раз» подряд → засчитано,
ADR-0087 п. 4); экран не читает ``attempt.model_output`` (там они остаются для учителя).
«Послушай образец» — только когда у карточки есть кнопка 🔊 эталона (``has_audio``).
"""

import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest

from muallim.application.use_cases.recitation import RecitationResult
from muallim.application.use_cases.sura import SuraReadingResult
from muallim.domain.assessment import Assessment, assess
from muallim.domain.attempt import Attempt
from muallim.domain.curriculum import Curriculum
from muallim.domain.policy import Verdict
from muallim.domain.sura import (
    AyahOutcome,
    AyahResult,
    SuraAssessment,
    SuraMode,
    SuraReading,
    suras,
)
from muallim.presentation.telegram import render, screens, texts
from tests.fakes import FixedClock

OTHER_SYLLABLE = "💡 Похоже, прочитан другой слог."
LAST_VOWEL = "💡 Последнюю гласную скажи ясно, не обрывай её."
SILENT = "🎙 Запись пустая — проверь микрофон и прочитай ещё раз."
LISTEN = "Послушай образец"
AGAIN_HEAD = "Не расслышал точно"
SURA_AGAIN = "🔄 Всю суру заново"
AYAH_FORMS = ("аят", "аята", "аятов")


def _text_constants() -> set[str]:
    out: set[str] = set()
    for value in vars(texts).values():
        if isinstance(value, str):
            out.add(value)
        elif isinstance(value, dict):
            out |= {v for v in value.values() if isinstance(v, str)}
    return out


def _result(
    c: Curriculum,
    verdict: Verdict,
    *,
    unheard: bool = False,
    syllables: tuple[tuple[str, str, str], ...] = (),
    hints: tuple[str, ...] = (),
    other_syllable: bool = False,
    item_id: str = "L010-04",
) -> RecitationResult:
    item = c.item(item_id)
    a = (
        Assessment(item.text, "", 0, ())
        if verdict is Verdict.AGAIN
        else assess(item.text, item.text)
    )
    attempt = Attempt(
        UUID(int=1), UUID(int=7), item.id, "v", "maroof", a, verdict, None, 900, 10,
        FixedClock().now(),
    )  # fmt: skip
    # новые поля передаются, только когда заданы: остальные тесты падают по поведению экрана
    flags: dict[str, Any] = {"unheard": True} if unheard else {}
    if syllables:
        from muallim.domain.card_check import Syllable  # noqa: PLC0415

        flags["syllables"] = tuple(Syllable(*s) for s in syllables)
    return RecitationResult(
        item, attempt, (), "", None, hints=hints, other_syllable=other_syllable, **flags
    )


def _shown(c: Curriculum, r: RecitationResult, *, has_audio: bool) -> str:
    screen = screens.result(c, r, has_audio=has_audio)
    return screen.caption + "\n" + screen.details


# ---------- подсказки: дословно ----------
def test_other_syllable_and_last_vowel_hints_are_the_approved_texts() -> None:
    assert texts.CARD_HINTS["other_syllable"] == OTHER_SYLLABLE
    assert texts.CARD_HINTS["last_vowel"] == LAST_VOWEL


@pytest.mark.parametrize("has_audio", [True, False])
def test_other_syllable_hint_is_shown_on_the_result(
    curriculum: Curriculum, has_audio: bool
) -> None:
    r = _result(curriculum, Verdict.FAILED, other_syllable=True)
    assert OTHER_SYLLABLE in _shown(curriculum, r, has_audio=has_audio)


# ---------- тишина: свой текст вместо «ещё раз» ----------
@pytest.mark.parametrize("has_audio", [True, False])
def test_silence_shows_the_empty_recording_text_instead_of_again(
    curriculum: Curriculum, has_audio: bool
) -> None:
    r = _result(curriculum, Verdict.AGAIN, unheard=True)
    shown = _shown(curriculum, r, has_audio=has_audio)
    assert SILENT in shown
    assert AGAIN_HEAD not in shown
    assert SILENT in _text_constants()


# ---------- ошибки по слогам (автор 2026-12-01, ADR-0095) ----------
# Слоги проверки записаны фонетизатором (соседние слова склеены, хамза — «ء»); ученик видит букву
# и слово так, как в книге. Записи ниже — настоящие слоги карточек и настоящие случаи 2026-12-01.
FOUR = "L004-06"  # «رَرْ رِرْ رُرْ أَرْ إِرْ أُرْ»
FIVE = "L005-06"  # «أَزْ إِزْ أُزْ زَرْ زِرْ زُرْ»
THREE = "L003-11"  # «أَ إِ أُ إِأْ أُأْ أَإِ أَأَ»
FOUR_UNITS = ("رَ", "ررِ", "ررُ", "ر", "ءَ", "ر", "ءِ", "ر", "ءُ", "ر")
FIVE_UNITS = ("ءَ", "ز", "ءِ", "ز", "ءُ", "ززَ", "ر", "زِ", "ر", "زُ", "ر")
THREE_UNITS = ("ءَ", "ءِ", "ءُ", "ءِ", "ءءُ", "ءءَ", "ءِ", "ءَ", "ءَ")


def _units_of(
    units: tuple[str, ...], wrong: dict[int, tuple[str, str]]
) -> tuple[tuple[str, str, str], ...]:
    """Слоги карточки; ``wrong`` — номер (с нуля) → (уровень, на что похоже)."""
    return tuple((text, *wrong.get(n, ("ok", ""))) for n, text in enumerate(units))


@pytest.mark.parametrize(
    ("item_id", "units", "n", "heard", "line"),
    [
        (FOUR, FOUR_UNITS, 4, "عَ", "Нужно أَ, мне послышалось عَ · здесь: أَرْ"),
        (FIVE, FIVE_UNITS, 5, "ززِ", "Нужно زَ, мне послышалось زِ · здесь: زَرْ"),
        (THREE, THREE_UNITS, 3, "ءُ", "Нужно إِ, мне послышалось أُ · здесь: إِأْ"),
        (THREE, THREE_UNITS, 5, "ررَ", "Нужно أَ, мне послышалось رَ · здесь: أَإِ"),
        (FOUR, FOUR_UNITS, 3, "ل", "Нужно رْ, мне послышалось لْ · здесь: رُرْ"),
    ],
)
def test_wrong_syllable_is_shown_as_the_book_writes_it(
    *, curriculum: Curriculum, item_id: str, units: tuple[str, ...], n: int, heard: str, line: str
) -> None:
    r = _result(
        curriculum, Verdict.PASSED, item_id=item_id,
        syllables=_units_of(units, {n: ("doubt", heard)}),
    )  # fmt: skip
    assert f"🟡 {line}" in _shown(curriculum, r, has_audio=False)


def test_clear_error_is_marked_differently_from_a_doubt(curriculum: Curriculum) -> None:
    """«ءءُ» — это «أْ أُ» на стыке слов; прозвучало без гласной — на букве пишется сукун."""
    r = _result(
        curriculum, Verdict.FAILED, item_id=THREE,
        syllables=_units_of(THREE_UNITS, {4: ("error", "ءء")}),
    )  # fmt: skip
    shown = _shown(curriculum, r, has_audio=False)
    assert "❌ Нужно أُ, прозвучало أْ · здесь: أُأْ" in shown


@pytest.mark.parametrize(
    ("verdict", "wrong", "head"),
    [(Verdict.PASSED, 1, "🟢 <b>Засчитано"), (Verdict.FAILED, 4, "❌ <b>Пока не засчитано")],
)
def test_result_counts_correct_syllables_and_names_every_wrong_one(
    curriculum: Curriculum, verdict: Verdict, wrong: int, head: str
) -> None:
    marks = dict.fromkeys((0, 2, 4, 6)[:wrong], ("doubt", "عَ"))
    r = _result(curriculum, verdict, item_id=FOUR, syllables=_units_of(FOUR_UNITS, marks))
    shown = _shown(curriculum, r, has_audio=False)
    assert head in shown
    assert f"{10 - wrong} из 10" in shown
    assert shown.count("🟡 Нужно") == wrong  # показаны все, не только первый
    assert "Слог " not in shown
    assert AGAIN_HEAD not in shown


def test_every_syllable_of_every_card_of_lessons_1_to_41_is_found_in_the_book(
    curriculum: Curriculum,
) -> None:
    """Для каждого слога фикстуры фонетизатора: слово — из текста карточки, буква — та же."""
    from muallim.domain.card_check import Syllable, _units, in_book  # noqa: PLC0415
    from tests.fakes import _maroof_cards  # noqa: PLC0415

    hamza = str.maketrans("أإؤئا", "ءءءءء")
    wrong: list[tuple[str, str, str]] = []
    for text, (wasl, _) in _maroof_cards().items():
        syllables = [Syllable(wasl[u.start : u.end], "ok", "") for u in _units(wasl)]
        shown = in_book(text, syllables)
        assert len(shown) == len(syllables)
        for syllable, book in zip(syllables, shown, strict=True):
            assert book.word in text.split()
            if book.need[0].translate(hamza) != syllable.text[0]:
                wrong.append((text, syllable.text, book.need))
    assert not wrong, f"{len(wrong)} слогов не нашли свою букву: {wrong[:5]}"


@pytest.mark.parametrize(
    ("hint", "core"),
    [("no_shadda", "задержи её чуть дольше"), ("short_madd", "на два счёта")],
)
def test_soft_hints_say_listen_to_the_sample_only_with_a_sample(
    curriculum: Curriculum, hint: str, core: str
) -> None:
    r = _result(curriculum, Verdict.PASSED, hints=(hint,))
    with_audio = _shown(curriculum, r, has_audio=True)
    without = _shown(curriculum, r, has_audio=False)
    assert core in with_audio and LISTEN in with_audio
    assert core in without and LISTEN not in without


# ---------- находки ревью 2026-12-01 ----------
def _book_pairs() -> list[tuple[str, str, str, str]]:
    """(текст карточки, слог проверки, «нужно» из книги, слово) для всех слогов уроков 1–41."""
    from muallim.domain.card_check import Syllable, _units, in_book  # noqa: PLC0415
    from tests.fakes import _maroof_cards  # noqa: PLC0415

    out = []
    for text, (wasl, _) in _maroof_cards().items():
        syllables = [Syllable(wasl[u.start : u.end], "ok", "") for u in _units(wasl)]
        shown = in_book(text, syllables)
        out += [(text, s.text, b.need, b.word) for s, b in zip(syllables, shown, strict=True)]
    return out


def test_shown_letter_carries_the_vowel_of_the_syllable_on_every_card() -> None:
    """Буквы долготы (ا و ي) — не согласные: «нужно» не может быть без гласной слога."""
    wrong = [
        (text, unit, need)
        for text, unit, need, _ in _book_pairs()
        if (vowels := {c for c in unit if c in "َُِ"}) and not vowels <= set(need)
    ]
    assert not wrong, f"{len(wrong)} слогов с чужой гласной: {wrong[:5]}"


def test_long_vowel_letters_do_not_shift_the_shown_syllable(curriculum: Curriculum) -> None:
    text = curriculum.item("L032-03").text  # «وَا وِي وُو …»
    shown = [(need, word) for t, unit, need, word in _book_pairs() if t == text and "وِ" in unit]
    assert shown == [("وِ", "وِي")]


@pytest.mark.parametrize(
    ("text", "units", "n", "letter"),
    [
        ("مَكَّةَ", ("مَ", "ككَ", "تَ"), 2, "ة"),
        ("ٱسْمُ", ("ءِ", "س", "مُ"), 0, "ٱ"),
    ],
)
def test_ta_marbuta_and_wasla_are_shown_as_in_the_book(
    text: str, units: tuple[str, ...], n: int, letter: str
) -> None:
    from muallim.domain.card_check import Syllable, in_book  # noqa: PLC0415

    book = in_book(text, [Syllable(u, "ok", "") for u in units])[n]
    assert book.need.startswith(letter)


@pytest.mark.parametrize(("level", "drawn"), [("ok", True), ("doubt", False), ("error", False)])
def test_marked_picture_is_not_shown_over_wrong_syllables(
    curriculum: Curriculum, monkeypatch: pytest.MonkeyPatch, level: str, drawn: bool
) -> None:
    """Картинка без подсветки слогов была бы вся зелёной под «не засчитано» — вместо неё строка
    текстом."""
    monkeypatch.setattr(render, "available", lambda: True)
    monkeypatch.setattr(render, "result_marks", lambda **_: b"png")
    verdict = Verdict.EXCELLENT if drawn else Verdict.FAILED
    syllables = _units_of(FOUR_UNITS, {} if drawn else {4: (level, "عَ")})
    r = _result(curriculum, verdict, item_id=FOUR, syllables=syllables)
    screen = screens.result(curriculum, r, has_audio=False)
    assert (screen.image is not None) is drawn
    assert (f"<b>{r.item.text}</b>" in screen.caption + screen.details) is not drawn


def test_a_very_long_answer_is_split_into_messages_telegram_accepts(
    curriculum: Curriculum,
) -> None:
    r = _result(curriculum, Verdict.FAILED, item_id=FOUR, syllables=(("رَ", "error", "عَ"),) * 120)
    screen = screens.result(curriculum, r, has_audio=False)
    assert len(screen.caption) <= 4096 and len(screen.details) <= 4096
    assert (screen.caption + screen.details).count("❌ Нужно") == 120


# ---------- экран суры: «аят / аята / аятов», «Всю суру заново» ----------
def _form(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return AYAH_FORMS[0]
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return AYAH_FORMS[1]
    return AYAH_FORMS[2]


def _sura_result(c: Curriculum, clean: int, bad: int) -> SuraReadingResult:
    sura = next(s for s in suras(c) if s.number == 93)
    ayahs = tuple(
        AyahResult(
            f"X{k}", k, AyahOutcome.CLEAN if k <= clean else AyahOutcome.PRONUNCIATION, 0, "", ""
        )
        for k in range(1, clean + bad + 1)
    )
    reading = SuraReading(
        id=UUID(int=1), learner_id=UUID(int=2), sura=93, mode=SuraMode.TEXT, attempt_number=1,
        days_since_last=None, studied_by_text=False,
        assessment=SuraAssessment(ayahs, (), 0, "", ""), chunks=(), credited=(),
        model_version="m", curriculum_version="v", app_version="a", audio_sha256=None,
        audio_duration_ms=1, processing_ms=1, created_at=datetime(2026, 11, 20, tzinfo=UTC),
    )  # fmt: skip
    return SuraReadingResult(sura, reading)


@pytest.mark.parametrize("clean", [1, 2, 5, 21])
@pytest.mark.parametrize("bad", [0, 1])
def test_sura_summary_declines_ayah_by_number(curriculum: Curriculum, clean: int, bad: int) -> None:
    """«1 аят», «2 аята», «5 аятов», «21 аят» — и на экране зачёта, и на экране ошибок."""
    caption = screens.sura_result(_sura_result(curriculum, clean, bad)).caption
    found = re.findall(r"(\d+) (аятов|аята|аят)\b", caption)
    assert (str(clean), _form(clean)) in found, caption
    assert all(word == _form(int(n)) for n, word in found), found


@pytest.mark.parametrize("bad", [0, 1])
def test_sura_screen_offers_the_whole_sura_again(curriculum: Curriculum, bad: int) -> None:
    keyboard = screens.sura_result(_sura_result(curriculum, 3, bad)).keyboard
    labels = [b.text for row in keyboard.inline_keyboard for b in row]
    assert SURA_AGAIN in labels
    assert "🔄 Ещё раз" not in labels
