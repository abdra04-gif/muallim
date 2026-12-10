"""Решение автора 2026-12-01 (меняет FR-21, FR-43, FR-52, FR-53, FR-54, FR-56): русской записи
звука у ученика нет — ни в тексте, ни на картинке; буквы и слоги показываются только арабскими.

Свойство проверяется по всей программе, на всех экранах ученика: нет значений ``item.sound`` и
коротких слогов в кавычках, названий букв, «Как читается» и «читается „…“»; на картинки не уходит
ни транскрипция строки, ни звук клетки; кнопок роликов «🎬 Как произносить» нет (в кадрах —
транскрипция); тексты правил и подсказки программы пока не показываются; в «Закреплении» нет
вопроса с русскими ответами (``Step.RECOGNIZE``).

Не нарушение: названия знаков (фатха … хэмзэ аль-васль) и названия разделов и сур, которые
начинаются по-русски («Мим с сукуном»). Сканы страниц книги не проверяются. Экран учителя,
разметка и отчёты не проверяются. Картинки не рисуются: ``render.*`` подменяется.
"""

import inspect
import json
import re
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from html import escape
from typing import Any
from uuid import UUID

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from muallim.application.breakdown import build_breakdown
from muallim.application.use_cases.progress import LessonProgress, Progress
from muallim.application.use_cases.quiz import (
    QuizOverview,
    QuizRest,
    QuizResult,
    QuizStale,
    QuizView,
)
from muallim.application.use_cases.reading import CardReading
from muallim.application.use_cases.recitation import RecitationResult
from muallim.application.use_cases.sura import SuraReadingResult
from muallim.domain.assessment import assess, unread_from
from muallim.domain.attempt import Attempt
from muallim.domain.card_check import Syllable
from muallim.domain.curriculum import (
    Curriculum,
    ItemKind,
    Lesson,
    LessonItem,
    lesson_letter,
    letters_before,
    page_title,
    unit_title,
)
from muallim.domain.policy import GradingPolicy
from muallim.domain.quiz import (
    NothingToday,
    Pick,
    PickReason,
    QuizOutcome,
    RoundSummary,
    Step,
    build_question,
    letter_heads,
    next_pick,
)
from muallim.domain.settings import HowToRead, LearnerSettings
from muallim.domain.sura import (
    AyahOutcome,
    AyahResult,
    SuraAssessment,
    SuraMode,
    SuraReading,
    suras,
)
from muallim.domain.syllables import SyllableCell
from muallim.presentation.telegram import callbacks as cb
from muallim.presentation.telegram import render, screens, texts
from tests.fakes import FixedClock, InMemoryVideos
from tests.unit.test_quiz_practice import World

ARABIC_START = re.compile("^[؀-ۿ]")
CYRILLIC = re.compile("[А-Яа-яЁёҺһ]")


# ---------- что считается русской записью звука ----------
_NOISE = str.maketrans("", "", "̣̱̃’‘")  # точки и черты транскрипции, апострофы
_TAG = re.compile(r"<[^>]+>")
_QUOTED = re.compile(r"«([^«»]*)»")
# «ра», «аб», «раб-ба», «мух-си-ну», «а · и · у»: короткие слоги; «повторить», «Готов» — нет
_SHORT_SOUND = re.compile(r"[а-яёһ]{1,3}|[а-яёһ]{1,5}(?:\s*[-·]\s*[а-яёһ]{1,5})+")
_ORDINARY = frozenset({"нет", "ещё", "все", "всё", "из-за"})
_ARABIC_EQUALS = re.compile(r"[؀-ۿ]\s*=\s*[а-яё]", re.IGNORECASE)  # «بَ = ба»
_AMBIGUOUS = ("За", "Та")  # названия букв ظ и ط, но и обычные слова: только там, где это имя
SIGN_NAME = "хэмзэ аль-васль"


def _plain_title(lesson: Lesson) -> str:
    """Название раздела без номера и «(1/4)» — считаем сами, не через проверяемый код."""
    return re.sub(r"^\d+\.\s*|\s*\(\d+/\d+\)$", "", lesson.title)


class Detector:
    def __init__(self, c: Curriculum) -> None:
        kinds = (ItemKind.LETTER, ItemKind.SYLLABLE)
        items = [i for les in c.lessons for i in les.items]
        self.sounds = {i.sound for i in items if i.sound}
        names = {name for name, _ in c.lexicon.consonants.values()}
        names |= {i.name for i in items if i.kind in kinds and i.name}
        allowed = {_plain_title(les) for les in c.lessons}
        allowed = {t for t in allowed if not ARABIC_START.match(t)}
        allowed |= {les.part for les in c.lessons} | {SIGN_NAME}
        self._allowed = re.compile(
            "|".join(re.escape(t) for t in sorted(allowed, key=len, reverse=True)), re.IGNORECASE
        )
        clear = sorted(names - set(_AMBIGUOUS), key=len, reverse=True)
        self._name = re.compile(rf"(?<![\w-])(?:{'|'.join(map(re.escape, clear))})(?![\w-])")
        self._ambiguous = re.compile(
            rf"(?:·|—|\(|Буква|букву)\s*(?:{'|'.join(_AMBIGUOUS)})(?![\w-])"
        )

    def offences(self, shown: str) -> list[str]:
        text = _TAG.sub(" ", shown).translate(_NOISE)
        found = [
            f"в кавычках «{q}»"
            for q in _QUOTED.findall(text)
            if (low := q.strip().lower()) in self.sounds
            or (_SHORT_SOUND.fullmatch(low) and low not in _ORDINARY)
        ]
        found += [f"звук «{s}»" for s in self.sounds if " · " in s and s in text]
        folded = text.casefold()
        if "как читается" in folded or re.search(r"читается\s*«", folded):
            found.append("«как читается»")
        found += [f"«{m.group()}»" for m in _ARABIC_EQUALS.finditer(text)]
        without = self._allowed.sub(" ", text)
        found += [f"название буквы {m.group()}" for m in self._name.finditer(without)]
        found += [f"название буквы {m.group()}" for m in self._ambiguous.finditer(without)]
        return found


@pytest.fixture(scope="module")
def detector(curriculum: Curriculum) -> Detector:
    return Detector(curriculum)


@pytest.mark.parametrize(
    "shown",
    [
        "Буква <b>Ра</b> с огласовкой — «ра»",
        "Буква урока ح (Хэ): нужно «ха» горлом",
        "В словах: مُحْسِنُ «мух-си-ну»",
        "ر — <b>Ра</b> — ра · ри · ру",
        "1 фатха — чёрточка сверху: «а» · بَ = ба",
        "🔤 <b>Как читается</b>",
        "ى читается «аа»",
        "🆕 Новая буква: <b>م</b> · Мим",
        "Стр. 11 · ر · Ра",
        "\u200eط ظ — та · За",
        "«с̣а-ба»",
        "«раб-ба», «ан», «ин»",
    ],
)
def test_detector_sees_russian_readings(detector: Detector, shown: str) -> None:
    assert detector.offences(shown), shown


@pytest.mark.parametrize(
    "shown",
    [
        "Нажми «Готов» — текст пропадёт",
        "Строка останется в «📊 Прогресс» → «повторить».",
        "Подробнее — в «📖 Подробнее», кнопка «Как правильно».",
        "Учат по «Муаллим сани», отметка «знаю наизусть»; ответ «Нет».",
        "5 <b>ташдид</b> — «w» сверху",
        "12 <b>хэмзэ аль-васль</b> ٱ",
        "✅ Стр. 36 · Хэмзэ: как пишется, Хэмзэ аль-васль ٱ",
        "Мим с сукуном · Нун и танвин: изхар · Та марбута ة · Сура аль-Фатиха",
        "За день — по-русски. Та же строка. Засчитано: 3 из 5",
        "❌ Нужно أَ, прозвучало عَ · здесь: أَرْ",
        "Стр. 11 · ر",
    ],
)
def test_detector_ignores_ordinary_russian(detector: Detector, shown: str) -> None:
    assert detector.offences(shown) == [], shown


# ---------- общие помощники ----------
def _shown(s: screens.Screen) -> str:
    labels = [b.text for row in s.keyboard.inline_keyboard for b in row]
    return "\n".join([s.caption, s.details, *labels])


def _check(detector: Detector, found: Iterable[tuple[str, str]]) -> None:
    """``found`` — (где, что показано): ни на одном экране нет русской записи звука."""
    bad = [(where, o) for where, shown in found if (o := detector.offences(shown))]
    assert not bad, f"{len(bad)} экранов с русской записью звука, первые: {bad[:6]}"


def _buttons(s: screens.Screen) -> list[tuple[str, str]]:
    return [(b.text, b.callback_data or "") for row in s.keyboard.inline_keyboard for b in row]


def _items(c: Curriculum) -> list[LessonItem]:
    return [i for les in c.lessons for i in les.items]


def _heads(c: Curriculum) -> list[LessonItem]:
    return [i for les in c.lessons if les.section == "letter" for i in les.items
            if i.kind is ItemKind.LETTER]  # fmt: skip


READING = CardReading((("ра", False), ("ри", False)), ("с̣ — точка снизу: твёрдый звук",))


def _reading(screen: Any) -> dict[str, Any]:
    """Транскрипцию передаём, пока экран её принимает: показать он её всё равно не должен."""
    return {"reading": READING} if "reading" in inspect.signature(screen).parameters else {}


class WordCells:
    """Фейк ``AyahSyllables``: любой текст разобран на клетки, у каждой — русский звук."""

    def for_text(self, text: str) -> tuple[tuple[SyllableCell, ...], ...]:
        return tuple((SyllableCell(word, "ба"),) for word in text.split())


def _videos(c: Curriculum) -> InMemoryVideos:
    """Ролик есть у каждой карточки — кнопки всё равно не должно быть."""
    return InMemoryVideos({i.text: f"v{n}" for n, i in enumerate(_items(c))})


def _card(
    c: Curriculum, item: LessonItem, how: HowToRead = HowToRead.SHOWN, **kw: Any
) -> screens.Screen:
    return screens.card(
        c, item, True, False, view=LearnerSettings(how_to_read=how),
        **_reading(screens.card), **kw,
    )  # fmt: skip


def _deep(c: Curriculum, item: LessonItem, how: HowToRead = HowToRead.SHOWN) -> screens.Screen:
    return screens.deep(
        c, item, view=LearnerSettings(how_to_read=how), video_url="https://www.youtube.com/",
        book_page=True, **_reading(screens.deep),
    )  # fmt: skip


@pytest.fixture
def captions_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render, "available", lambda: False)


Drawn = list[tuple[str, dict[str, Any]]]
RENDERERS = (
    "card", "rule", "ayah", "letter_forms", "letters", "letters_table", "alphabet", "signs",
    "result_marks",
    "book_progress",
)  # fmt: skip


@pytest.fixture
def pictures(monkeypatch: pytest.MonkeyPatch) -> Drawn:
    """Картинки «есть», но не рисуются: вызовы ``render.*`` записываются с именами аргументов."""
    calls: Drawn = []
    monkeypatch.setattr(render, "available", lambda: True)
    for name in RENDERERS:
        signature = inspect.signature(getattr(render, name))

        def fake(
            *args: Any, _name: str = name, _sig: inspect.Signature = signature, **kwargs: Any
        ) -> bytes:
            bound = _sig.bind(*args, **kwargs)
            bound.apply_defaults()
            calls.append((_name, dict(bound.arguments)))
            return b"png"

        monkeypatch.setattr(render, name, fake)
    return calls


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, SyllableCell):
        yield value.text
        yield value.sound
    elif isinstance(value, (tuple, list, set, frozenset)):
        for part in value:
            yield from _strings(part)


# ---------- 1. картинки карточек ----------
@pytest.mark.parametrize("large", [False, True], ids=["normal", "large"])
def test_card_pictures_get_no_russian_under_lines_and_syllables(
    curriculum: Curriculum, pictures: Drawn, large: bool
) -> None:
    bad: list[tuple[str, str, str]] = []
    for item in _items(curriculum):
        pictures.clear()
        view = LearnerSettings(large_font=large)
        screens.card(curriculum, item, True, False, view=view, syllables=WordCells())
        assert pictures, item.id  # картинка у карточки осталась
        for name, args in pictures:
            checked = {k: v for k, v in args.items() if k not in ("labels", "zone_labels")}
            bad += [
                (item.id, name, s) for v in checked.values() for s in _strings(v)
                if CYRILLIC.search(s)
            ]  # fmt: skip
    assert not bad, f"{len(bad)} русских подписей на картинках: {bad[:6]}"


def test_card_without_syllable_split_gets_no_reading_either(
    curriculum: Curriculum, pictures: Drawn
) -> None:
    for item in _items(curriculum):
        screens.card(curriculum, item, True, False)
    bad = [(name, args["reading"]) for name, args in pictures if args.get("reading")]
    assert not bad, f"{len(bad)} картинок с транскрипцией: {bad[:6]}"


def test_card_picture_does_not_depend_on_the_saved_how_to_read(
    curriculum: Curriculum, pictures: Drawn
) -> None:
    different: list[str] = []
    for item in _items(curriculum):
        seen = []
        for how in HowToRead:
            pictures.clear()
            _card(curriculum, item, how, syllables=WordCells())
            seen.append(list(pictures))
        if any(x != seen[0] for x in seen):
            different.append(item.id)
    assert not different, f"{len(different)} карточек рисуются по-разному: {different[:8]}"


# ---------- 2, 3. тексты карточек и «Подробнее» ----------
def test_no_card_text_has_a_russian_reading(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    _check(detector, ((i.id, _shown(_card(curriculum, i))) for i in _items(curriculum)))


def test_no_deep_screen_has_a_russian_reading(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    _check(
        detector,
        (
            (f"{i.id} {how}", _shown(_deep(curriculum, i, how)))
            for i in _items(curriculum)
            for how in HowToRead
        ),
    )


def test_deep_screen_is_the_same_for_every_saved_how_to_read(
    curriculum: Curriculum, captions_only: None
) -> None:
    for item in _items(curriculum):
        seen = {_deep(curriculum, item, how).caption for how in HowToRead}
        assert len(seen) == 1, item.id
        (caption,) = seen
        assert "tg-spoiler" not in caption and "ра-ри" not in caption, item.id


def test_first_step_of_a_letter_shows_the_new_letter_without_its_name(
    curriculum: Curriculum, captions_only: None
) -> None:
    for head in _heads(curriculum):
        lesson = curriculum.locate(head.id)[0]
        letter = "أ" if lesson_letter(lesson) == "ء" else lesson_letter(lesson)
        caption = screens.card(curriculum, lesson.items[0], False, False).caption
        (line,) = [ln for ln in caption.splitlines() if "Новая буква" in ln]
        assert f"<b>{letter}</b>" in line, line
        assert head.name not in line, line


def test_alphabet_card_shows_letters_without_names(
    curriculum: Curriculum, captions_only: None
) -> None:
    rows = [i for i in _items(curriculum) if i.kind is ItemKind.ALPHABET]
    assert rows
    for item in rows:
        caption = screens.card(curriculum, item, False, False).caption
        assert all(letter in caption for letter in item.text.split()), item.id
        for letter, name in zip(item.text.split(), item.name.split(" · "), strict=True):
            assert f"{letter} — {escape(name)}" not in caption, (item.id, name)
        long_names = [n for n in item.name.split(" · ") if len(n) > 3]
        found = [n for n in long_names if re.search(rf"(?<!\w){n}(?!\w)", caption, re.I)]
        assert not found, (item.id, found)
        assert "голосовое" not in caption


# ---------- 4. шпаргалка букв и настройки ----------
def _mixed(line: str) -> bool:
    """В строке есть и арабская буква, и русский текст."""
    return bool(re.search("[\u0621-\u064a]", line) and CYRILLIC.search(line))


def test_letters_sheet_has_only_arabic_letters(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    for lesson in curriculum.lessons:
        known = letters_before(curriculum, lesson.id)
        s = screens.letters_sheet(curriculum, lesson.id, audio={h.id for h in known})
        _check(detector, [(lesson.id, _shown(s))])
        russian = [ln for ln in s.caption.splitlines() if _mixed(ln)]
        assert not russian, (lesson.id, russian[:3])  # строка с буквой — без русского
        for head in known:
            letter = lesson_letter(curriculum.locate(head.id)[0])
            assert ("أ" if letter == "ء" else letter or "") in s.caption
            assert head.sound not in s.caption, head.id
            assert cb.Listen(item_id=head.id).pack() in [d for _, d in _buttons(s)]


@pytest.mark.parametrize("how", list(HowToRead))
def test_settings_do_not_offer_how_to_read(detector: Detector, how: HowToRead) -> None:
    s = screens.settings(LearnerSettings(how_to_read=how))
    _check(detector, [("settings", _shown(s))])
    datas = [d for _, d in _buttons(s)]
    assert not [d for d in datas if "how_to_read" in d]
    assert cb.ShowSettings(page="hint").pack() not in datas
    labels = " ".join(t for t, _ in _buttons(s))
    for gone in ("Как читается", "Закрыта", "Видна сразу", "Не показывать"):
        assert gone not in labels and gone not in s.caption
    for data in (cb.Privacy(), cb.Help(), cb.Signs(), cb.SuraList(), cb.Home()):
        assert data.pack() in datas  # остальные кнопки настроек на месте
    assert [d for d in datas if "large_font" in d]
    assert s == screens.settings(LearnerSettings())


# ---------- 5. «Знаки» ----------
SIGN_NAMES = (
    "фатха", "кясра", "дамма", "сукун", "ташдид", "танвин", "мадд", SIGN_NAME,
)  # fmt: skip
SIGN_SOUNDS = ("ба", "би", "бу", "аб", "раб", "ан", "ин", "ун", "баа", "бии", "буу")


@pytest.mark.parametrize("drawn", [False, True], ids=["text", "picture"])
def test_signs_screen_keeps_names_of_marks_without_russian_sounds(
    monkeypatch: pytest.MonkeyPatch, detector: Detector, drawn: bool
) -> None:
    monkeypatch.setattr(render, "available", lambda: drawn)
    monkeypatch.setattr(render, "signs", lambda: b"png")
    s = screens.signs()
    _check(detector, [("signs", _shown(s))])
    low = re.sub(r"<[^>]+>", "", s.caption).casefold()
    assert not [name for name in SIGN_NAMES if name not in low]
    assert not [x for x in SIGN_SOUNDS if re.search(rf"(?<!\w){x}(?!\w)", low)]
    assert "«а»" not in low and "«и»" not in low and "«у»" not in low
    assert len(s.caption) <= screens.CAPTION_LIMIT


# ---------- 6. тексты правил и подсказки программы ----------
def test_rule_names_and_tips_are_not_shown(curriculum: Curriculum, captions_only: None) -> None:
    titles = [les.title for les in curriculum.lessons]
    bad: list[tuple[str, str]] = []
    for item in _items(curriculum):
        hidden = [p for p in item.tip.split("\n") if p.strip()]
        # название правила, совпадающее с названием раздела, остаётся в заголовке
        if item.kind is ItemKind.RULE and not any(item.name in t for t in titles):
            hidden.append(item.name)
        for s in (_card(curriculum, item), _deep(curriculum, item)):
            shown = _shown(s)
            bad += [(item.id, p[:50]) for p in hidden if p in shown or escape(p) in shown]
    assert not bad, f"{len(bad)} показанных текстов программы: {bad[:6]}"


def test_rule_card_keeps_arabic_example_and_buttons(
    curriculum: Curriculum, captions_only: None
) -> None:
    for item in (i for i in _items(curriculum) if i.kind is ItemKind.RULE):
        s = screens.card(curriculum, item, True, False)
        assert escape(item.text) in s.caption, item.id
        assert "💡" not in s.caption and "Подробнее" not in s.caption, item.id
        datas = [d for _, d in _buttons(s)]
        for data in (cb.Listen(item_id=item.id), cb.Deep(item_id=item.id), cb.Home()):
            assert data.pack() in datas, item.id


def test_rule_card_picture_is_the_arabic_example(curriculum: Curriculum, pictures: Drawn) -> None:
    rules = (
        i
        for i in _items(curriculum)
        if i.kind is ItemKind.RULE and curriculum.locate(i.id)[0].section != "alphabet"
    )  # алфавит — своя картинка: вся таблица (ADR-0097)
    for item in rules:
        pictures.clear()
        assert screens.card(curriculum, item, True, False).image == b"png"
        ((name, args),) = pictures
        assert name == "rule" and args["text"] == item.text, item.id


# ---------- 3. названия разделов ----------
@pytest.mark.parametrize(
    ("lesson_id", "title"),
    [("L003", "أَ إِ أُ"), ("L004", "ر"), ("L006", "م"), ("L024", "ح")],
)
def test_title_starting_with_arabic_drops_the_russian_part(
    curriculum: Curriculum, lesson_id: str, title: str
) -> None:
    assert unit_title(curriculum.lesson(lesson_id)) == title


def test_every_arabic_dot_title_keeps_only_arabic(curriculum: Curriculum) -> None:
    dotted = [
        les for les in curriculum.lessons
        if ARABIC_START.match(_plain_title(les)) and " · " in les.title
    ]  # fmt: skip
    assert len(dotted) >= 28
    for les in dotted:
        assert unit_title(les) == _plain_title(les).split(" · ")[0], les.id


def test_title_starting_with_russian_is_kept(curriculum: Curriculum) -> None:
    for les in curriculum.lessons:
        if not ARABIC_START.match(_plain_title(les)):
            assert unit_title(les) == _plain_title(les), les.id


def test_page_titles_have_no_letter_names(curriculum: Curriculum) -> None:
    assert page_title(curriculum.page(10)) == "Арабский алфавит, أَ إِ أُ"
    assert page_title(curriculum.page(11)) == "ر ز م"


# ---------- все экраны навигации ----------
def _progress(c: Curriculum, current: str, started: str = "") -> Progress:
    lessons = tuple(
        LessonProgress(les, 1 if les.id == started and les.practice_items else 0, ())
        for les in c.lessons
    )
    return Progress(lessons, attempts_total=5, streak_days=3, continue_item=c.item(current))


def _navigation(c: Curriculum) -> Iterator[tuple[str, str]]:
    for lesson in c.lessons:
        first = lesson.items[0].id
        p = _progress(c, first, started=lesson.id)
        home = screens.home(c, p)
        assert home.widget is not None
        state = json.loads(home.widget.chat_data)
        yield f"home {lesson.id}", _shown(home)
        yield f"widget {lesson.id}", " ".join(str(v) for v in state.values())
        yield f"progress {lesson.id}", _shown(screens.progress(c, p, QuizOverview(0, 2, 0)))
        yield f"voice {lesson.id}", _shown(screens.voice_on_home(c, p))
        yield f"reminder {lesson.id}", _shown(screens.reminder(c, p))
        yield f"locked {lesson.id}", _shown(screens.quiz_unavailable(c, p))
        yield f"signs {lesson.id}", _shown(screens.signs(c, p))
    start = _progress(c, c.first_item().id)
    yield "parts", _shown(screens.lessons(c, start, None))
    for part in range(len(c.parts())):
        for number in range(8):  # номер за краем экран прижимает к последней странице
            yield f"part {part}:{number}", _shown(screens.lessons(c, start, part, number))
    for page in c.pages():
        yield f"page {page.number}", _shown(screens.page_intro(c, page, b"jpg"))


def test_no_navigation_screen_has_a_russian_reading(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    _check(detector, _navigation(curriculum))


def test_no_service_screen_has_a_russian_reading(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    prefs = LearnerSettings(reminder_minute=19 * 60)
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    found = [
        screens.help_screen(),
        screens.privacy(True, "L-0001"),
        screens.privacy(False),
        screens.me("L-0001"),
        screens.reminder_hours(prefs),
        screens.reminder_ask_time(now),
        screens.book_page(curriculum.first_item(), 10, b"jpg"),
    ]
    _check(detector, ((str(n), _shown(s)) for n, s in enumerate(found)))
    shown = ("WELCOME", "BOT_DESCRIPTION", "BOT_SHORT_DESCRIPTION", "VOICE_ON_RULE")
    _check(detector, ((name, getattr(texts, name)) for name in shown))


# ---------- 8. кнопок роликов нет ----------
def _no_video(s: screens.Screen) -> bool:
    prefix = cb.Watch.__prefix__ + ":"
    return not [t for t, d in _buttons(s) if d.startswith(prefix) or "Как произносить" in t]


@pytest.mark.parametrize("has_audio", [True, False])
def test_no_card_has_a_video_button(
    curriculum: Curriculum, captions_only: None, has_audio: bool
) -> None:
    videos = _videos(curriculum)
    bad = [
        i.id for i in _items(curriculum)
        if not _no_video(screens.card(curriculum, i, has_audio, False, videos=videos))
    ]  # fmt: skip
    assert not bad, f"{len(bad)} карточек с кнопкой ролика: {bad[:8]}"


def test_no_result_has_a_video_button(curriculum: Curriculum, captions_only: None) -> None:
    videos = _videos(curriculum)
    bad = []
    for item in (i for i in _items(curriculum) if i.is_checkable):
        for heard in (item.text, ""):
            s = screens.result(curriculum, _result(curriculum, item, heard), True, videos=videos)
            bad += [item.id] if not _no_video(s) else []
    assert not bad, f"{len(bad)} результатов с кнопкой ролика: {bad[:8]}"


# ---------- 9. разбор ошибок прежним путём ----------
_OTHER_LETTERS = str.maketrans("صحقطرمبزكلنسعدت", "سهكتلنمسقرمصءطد")
_OTHER_VOWELS = str.maketrans("َُِ", "َُِ")


def _heard(text: str) -> tuple[str, ...]:
    """Другие буквы, другие огласовки, без удвоения и долгот, остановка на середине, тишина."""
    words = text.split()
    return (
        text.translate(_OTHER_LETTERS),
        text.translate(_OTHER_VOWELS),
        text.replace("ّ", "").replace("ا", ""),
        " ".join(words[: len(words) // 2]),
        "",
    )


def _result(c: Curriculum, item: LessonItem, heard: str) -> RecitationResult:
    """Попытка прежней проверки (без ``syllables``) с разбором группами, как строит сценарий."""
    a = assess(item.text, heard)
    unread = unread_from(a.reference, heard)
    attempt = Attempt(
        UUID(int=1), UUID(int=2), item.id, "v", "stub", a, GradingPolicy().verdict(a),
        None, None, 1, FixedClock().now(),
    )  # fmt: skip
    review = build_breakdown(
        a, item.text, c.lexicon, unread=unread, lesson_letter=lesson_letter(c.locate(item.id)[0])
    )
    return RecitationResult(
        item, attempt, (), "", c.next_item(item.id), unread_from=unread, breakdown=review,
        previous_score=40, fixed=tuple(g.need_label for g in review.groups),
    )  # fmt: skip


def _results(c: Curriculum) -> Iterator[tuple[str, RecitationResult]]:
    for item in (i for i in _items(c) if i.is_checkable):
        for n, heard in enumerate(_heard(item.text)):
            yield f"{item.id}#{n}", _result(c, item, heard)


def test_no_result_text_has_a_russian_reading(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    """Пункты разбора, слова, «Исправлено» и «Запись закончилась на слове» — арабским письмом."""
    _check(
        detector,
        ((where, _shown(screens.result(curriculum, r, True))) for where, r in _results(curriculum)),
    )


def _russian_labels(c: Curriculum, rows: Sequence[tuple[int, str, str]]) -> list[str]:
    """Подпись звука — не по-русски; единственное русское слово — «пропущено» из словаря."""
    return [
        label for _, need, heard in rows for label in (need, heard)
        if label != c.lexicon.missing and CYRILLIC.search(label)
    ]  # fmt: skip


def test_result_picture_legend_has_no_russian_readings(
    curriculum: Curriculum, pictures: Drawn
) -> None:
    bad: list[tuple[str, list[str]]] = []
    drawn = 0
    for where, r in _results(curriculum):
        pictures.clear()
        screens.result(curriculum, r, True)
        for name, args in pictures:
            assert name == "result_marks", name
            drawn += 1
            if found := _russian_labels(curriculum, render.legend_rows(args["breakdown"])):
                bad.append((where, found))
    assert drawn
    assert not bad, f"{len(bad)} картинок с русскими подписями: {bad[:6]}"


@pytest.mark.parametrize(
    ("item_id", "heard", "need", "got"),
    [
        ("L024-07", "مُهْسِنُ مَحْشَرُ مِنْحَرُ مَحْفَلُ أَحْسَنَ", "ح", "ه"),
        ("L020-06", "سُمْ صِفْ فَصْ صَرَفَ صَبَرَ بَصَرَ", "ص", "س"),
    ],
)
def test_letter_error_names_both_letters_in_arabic(
    *, curriculum: Curriculum, captions_only: None, item_id: str, heard: str, need: str, got: str
) -> None:
    item = curriculum.item(item_id)
    r = _result(curriculum, item, heard)
    assert r.breakdown is not None
    group = r.breakdown.groups[0]
    assert need in group.need_label and got in group.heard_label
    assert not CYRILLIC.search(group.need_label + group.heard_label)
    s = screens.result(curriculum, r, True)
    (point,) = [ln for ln in s.caption.splitlines() if texts.ERROR_NUMBERS[0] in ln]
    assert need in point and got in point
    assert item.text.split()[0] in s.caption + s.details  # слово с ошибкой названо арабским


def test_syllable_result_with_unread_tail_has_no_russian_reading(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    item = curriculum.item("L020-06")
    r = replace(
        _result(curriculum, item, " ".join(item.text.split()[:3])),
        syllables=(Syllable("صُ", "doubt", "سُ"), Syllable("م", "ok", "")),
    )
    assert r.breakdown is not None and r.breakdown.unread
    s = screens.result(curriculum, r, True)
    assert item.text.split()[3] in s.caption + s.details  # «закончилась на слове …»
    _check(detector, [("syllables", _shown(s))])


def _sura_screens(c: Curriculum) -> Iterator[tuple[str, str]]:
    found = suras(c)
    yield "list", _shown(screens.sura_list(c, {found[0].number}))
    outcomes = list(AyahOutcome)
    for sura in found:
        for screen in (screens.sura_text, screens.sura_memory, screens.sura_memory_ready):
            yield f"{sura.number}", _shown(screen(sura))
        for mode in SuraMode:
            ayahs = tuple(
                AyahResult(a.id, n, outcomes[n % len(outcomes)], 0, "", "")
                for n, a in enumerate(sura.ayahs, start=1)
            )
            reading = SuraReading(
                id=UUID(int=1), learner_id=UUID(int=2), sura=sura.number, mode=mode,
                attempt_number=1, days_since_last=None, studied_by_text=False,
                assessment=SuraAssessment(ayahs, (), 0, "", ""), chunks=(), credited=(),
                model_version="m", curriculum_version="v", app_version="a", audio_sha256=None,
                audio_duration_ms=1, processing_ms=1, created_at=datetime(2026, 12, 1, tzinfo=UTC),
            )  # fmt: skip
            result = SuraReadingResult(sura, reading)
            yield f"{sura.number} {mode}", _shown(screens.sura_result(result))


def test_no_sura_screen_has_a_russian_reading(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    _check(detector, _sura_screens(curriculum))


# ---------- 7. «Закрепление» без вопроса с русскими ответами ----------
REMOVED_STEP = 1  # «слог → как читается»; строки с ним в ``quiz_answers`` остаются
FOUR = ("L004-05", "L005-05", "L006-05", "L007-05")  # ر ز م ت
D0 = date(2026, 12, 1)


def _syllable_ids(c: Curriculum, letter: str) -> set[str]:
    lesson = c.locate(letter)[0]
    return {i.id for i in lesson.items if i.kind is ItemKind.SYLLABLE}


@settings(max_examples=200, deadline=None)
@given(
    answers=st.lists(
        st.tuples(st.sampled_from(FOUR), st.integers(1, 3), st.booleans(), st.integers(0, 5)),
        max_size=40,
    ),
    blocked=st.sets(st.sampled_from([Step.HEAR, Step.READ])),
    heard_letters=st.sets(st.sampled_from(FOUR)),
    data=st.data(),
)
def test_quiz_asks_only_by_ear_or_by_voice(
    curriculum: Curriculum,
    answers: list[tuple[str, int, bool, int]],
    blocked: set[Step],
    heard_letters: set[str],
    data: st.DataObject,
) -> None:
    """При любой истории, паузах и записях: ступени ① нет, «послушать» — только с записью."""
    history = [
        QuizOutcome(x, s, 0, ok, date(2026, 12, 1 + d))
        for x, s, ok, d in sorted(answers, key=lambda a: a[3])
    ]
    audio = {i for x in heard_letters for i in _syllable_ids(curriculum, x)}
    try:
        p = next_pick(
            curriculum, started=FOUR, history=history,
            round_len=data.draw(st.integers(0, min(len(history), 9))),
            today=date(2026, 12, 8), reading_errors={}, has_audio=audio.__contains__,
            blocked_steps=blocked,
        )  # fmt: skip
    except NothingToday:
        return
    assert p.step in (Step.HEAR, Step.READ) and p.step not in blocked
    if p.step == Step.HEAR:
        assert p.letter_id in heard_letters


def _fresh_pick(c: Curriculum, *, audio: bool, blocked: set[Step] | None = None) -> Pick:
    return next_pick(
        c, started=FOUR, history=(), round_len=0, today=D0, reading_errors={},
        has_audio=lambda _: audio, blocked_steps=blocked or set(),
    )  # fmt: skip


def test_new_letter_is_first_asked_by_ear(curriculum: Curriculum) -> None:
    p = _fresh_pick(curriculum, audio=True)
    assert (p.letter_id, p.step) == (FOUR[-1], Step.HEAR)


def test_new_letter_without_recordings_is_first_asked_by_voice(curriculum: Curriculum) -> None:
    assert _fresh_pick(curriculum, audio=False).step == Step.READ


def test_nothing_is_asked_when_only_the_removed_step_is_left(curriculum: Curriculum) -> None:
    with pytest.raises(NothingToday):
        _fresh_pick(curriculum, audio=False, blocked={Step.READ})


def test_old_wrong_answer_does_not_bring_the_removed_question_back(
    curriculum: Curriculum,
) -> None:
    history = [
        QuizOutcome(FOUR[1], REMOVED_STEP, 0, False, D0),
        QuizOutcome(FOUR[0], Step.HEAR, 0, True, D0),
        QuizOutcome(FOUR[2], Step.HEAR, 0, True, D0),
    ]
    p = next_pick(
        curriculum, started=FOUR, history=history, round_len=3, today=D0, reading_errors={}
    )
    assert p.step in (Step.HEAR, Step.READ)


def _world(c: Curriculum, *, audio: bool) -> World:
    w = World(c)
    w.audio.files = {i.id: b"ogg" for i in _items(c)} if audio else {}
    return w


def _arabic_options(view: QuizView) -> bool:
    return not [o for o in view.question.options if CYRILLIC.search(o)]


async def test_rounds_of_the_quiz_never_show_russian_options(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    w = _world(curriculum, audio=True)
    learner = await w.learner()
    await w.start_letters(learner, 4)
    quiz = w.quiz()
    asked: set[int] = set()
    for n in range(40):
        view = await quiz.current(learner)
        if view is None:
            break
        asked.add(view.question.step)
        assert view.question.step in (Step.HEAR, Step.READ), n
        assert _arabic_options(view), view.question.options
        _check(detector, [(f"question {n}", _shown(screens.quiz(view)))])
        if view.question.step == Step.READ:
            await quiz.attach_attempt(learner, view.question.item_id, UUID(int=n), passed=True)
        else:
            picked = (view.question.answer + n % 2) % len(view.question.options)
            result = await quiz.answer(learner, view.answer_id, picked)
            _check(detector, [(f"answer {n}", _shown(screens.quiz_answer(result)))])
    assert asked == {Step.HEAR, Step.READ}  # обе оставшиеся ступени спрашиваются


async def _open_old_question(w: World, tg: int = 1) -> tuple[Any, UUID]:
    """Вопрос «как читается этот слог?», показанный до выкладки и не отвеченный."""
    learner = await w.learner(tg)
    await w.start_letters(learner, 3)
    view = await w.quiz().current(learner)
    assert view is not None
    row = w.answers.rows[view.answer_id]
    w.answers.rows[row.id] = replace(
        row, step=REMOVED_STEP, options=("ма", "ми", "му", "за"), answer=0
    )
    return learner, row.id


async def test_open_old_question_is_replaced_by_a_new_one(curriculum: Curriculum) -> None:
    w = _world(curriculum, audio=True)
    learner, old = await _open_old_question(w)
    view = await w.quiz().current(learner)
    assert view is not None and view.answer_id != old
    assert view.question.step in (Step.HEAR, Step.READ) and _arabic_options(view)


async def test_button_of_old_question_is_stale_and_saves_nothing(curriculum: Curriculum) -> None:
    w = _world(curriculum, audio=True)
    learner, old = await _open_old_question(w)
    with pytest.raises(QuizStale):
        await w.quiz().answer(learner, old, 0)
    assert w.answers.rows[old].answered_at is None


async def test_cant_speak_without_recordings_is_not_a_crash(curriculum: Curriculum) -> None:
    """Записей нет, говорить нельзя — спрашивать нечем: вопроса нет, ошибки тоже."""
    w = _world(curriculum, audio=False)
    learner = await w.learner()
    await w.start_letters(learner, 3)
    view = await w.quiz().current(learner)
    assert view is not None and view.question.step == Step.READ
    assert await w.quiz().skip(learner, view.answer_id) is None
    assert await w.quiz().current(learner) is None
    await w.quiz().rest(learner)  # не бросает: бот показывает экран, а не ошибку


async def test_cant_listen_never_falls_back_to_the_removed_question(
    curriculum: Curriculum,
) -> None:
    w = _world(curriculum, audio=True)
    learner = await w.learner()
    await w.start_letters(learner, 3)
    view = await w.quiz().current(learner)
    assert view is not None and view.question.step == Step.HEAR
    following = await w.quiz().skip(learner, view.answer_id)
    assert following is None or following.question.step == Step.READ


def test_no_quiz_screen_has_a_russian_reading(
    curriculum: Curriculum, detector: Detector, captions_only: None
) -> None:
    started = letter_heads(curriculum.lessons)
    found: list[tuple[str, str]] = []
    for letter in started:
        for step in (Step.HEAR, Step.READ):
            q = build_question(curriculum, Pick(letter, step, 0, PickReason.OLD), started)
            view = QuizView(UUID(int=1), q, 1, 1, 0)
            found.append((letter, _shown(screens.quiz(view))))
            if q.options:
                wrong = QuizResult(view, (q.answer + 1) % len(q.options), False, False)
                found.append((letter, _shown(screens.quiz_answer(wrong))))
    summary = RoundSummary(5, 10, tuple(started[:6]), 1, 28)
    found.append(("summary", _shown(screens.quiz_summary(curriculum, summary))))
    found.append(("rest", _shown(screens.quiz_rest(QuizRest(1, 28)))))
    found.append(("toast", f"{texts.QUIZ_TOAST_RIGHT} {texts.QUIZ_TOAST_WRONG} {texts.QUIZ_STALE}"))
    _check(detector, found)
