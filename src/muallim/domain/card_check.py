"""«Варианты карточки»: верное чтение против типичных ошибок (ADR-0086, ADR-0087, ADR-0088 п. 3).

Модель только слушает: ``score(вариант)`` — log P(вариант | запись). Здесь — какие варианты ошибок
бывают у карточки (в записи фонетизатора бота) и какой ответ дать по их баллам. Пороги —
`policy.CardPolicy` (ADR-0087 п. 4, ADR-0088 п. 4). Прототип и замеры —
`docs/research/phase3/library_check.py::answer`
(правило последнего слога «ясная гласная», ADR-0087 п. 9).
"""

import math
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from functools import partial
from typing import Any, Final, Literal

from muallim.domain.assessment import Assessment, assess
from muallim.domain.phonetics import (
    CONSONANTS,
    LONG_VOWELS,
    SHORT_VOWELS,
    count_syllables,
    syllable_at,
)
from muallim.domain.policy import (
    SYLLABLE_DOUBT,
    SYLLABLE_ERROR,
    SYLLABLE_OK,
    CardPolicy,
    Verdict,
)

# Похожие буквы — пары буквенных тестов (`docs/research/phase3/compare_models.py::U_LOOK`);
# утверждает человек. Отношение симметрично: د похожа на ت — и ت на د.
LOOKALIKE: Final[dict[str, str]] = {
    "د": "تض", "ت": "دط", "ص": "س", "س": "صث", "ض": "د", "ط": "ت", "ظ": "زذ", "ز": "ظذ", "ث": "س",
    "ح": "ه", "ه": "ح", "ع": "ء", "ء": "ع", "ق": "ك", "ك": "ق", "ذ": "زظ",
}  # fmt: skip

ALL_RULES: Final = frozenset({"vowel", "lookalike", "no_vowel", "short_madd", "no_shadda"})
OTHER_SYLLABLE: Final = "other_syllable"
LAST_VOWEL: Final = "last_vowel"  # подсказка: «протяни последнюю гласную»
# Маржа «бесконечно» — только для записи в БД (JSON без inf); на решение не влияет
MARGIN_CAP: Final = 1000.0

# Гласные фонетизатора бота: огласовки, ималя ۪ (مَجْر۪ىٰهَا, L096-02) и краткая дамма ؙ
# (تَأْمَ۫نَّا, L096-03); знаки мадда — и протяжка ـ после ималя (`quran_transcript`)
_VOWEL_SIGNS: Final = SHORT_VOWELS | {"۪", "ؙ"}
_MADD_SIGNS: Final = LONG_VOWELS | {"ـ"}
_MADD_OF: Final = {"َ": "ا", "ِ": "ۦ", "ُ": "ۥ", "۪": "ـ", "ؙ": "ۥ"}  # огласовка → её знак мадда
_VOWEL_ORDER: Final = ("َ", "ِ", "ُ")

Outcome = Literal["passed", "again", "error"]


@dataclass(frozen=True, slots=True)
class Syllable:
    """Ответ по слогу: ``text`` — что нужно, ``level`` — ok / doubt / error,
    ``heard`` — на что похоже прочитанное (у «ok» пусто)."""

    text: str
    level: str
    heard: str


@dataclass(frozen=True, slots=True)
class CardDecision:
    """Ответ по карточке. ``winner`` — что, по мнению модели, прочитано: лучшее верное чтение
    («засчитано», «ещё раз») или победившая ошибка; ``kind`` — вид этой ошибки."""

    outcome: Outcome
    winner: str
    kind: str | None
    # Маржи уходят в ``attempts.model_output`` (JSON, без inf): бесконечность (соперника не слышно
    # совсем или верное невозможно) — ±``MARGIN_CAP``
    margin: float  # верное − лучшая типичная ошибка
    margin_other: float  # верное − лучший «другой слог»
    other_syllable: bool = False
    hints: tuple[str, ...] = ()
    unheard: bool = False  # «ещё раз», потому что бот не расслышал (тишина, слишком коротко)
    syllables: tuple[Syllable, ...] = ()  # по порядку чтения; у «не расслышал» — пусто


@dataclass(frozen=True, slots=True)
class _Unit:
    """Буква (повтор — шадда) с огласовкой и знаками мадда: ``text[start:end]``."""

    start: int
    letter: str
    count: int
    vowel: str  # "" — без гласной
    madd: int
    end: int


def _units(text: str) -> list[_Unit]:
    units = []
    i = 0
    while i < len(text):
        c = text[i]
        if c not in CONSONANTS:
            i += 1
            continue
        j = i
        while j < len(text) and text[j] == c:
            j += 1
        vowel = text[j] if j < len(text) and text[j] in _VOWEL_SIGNS else ""
        k = j + bool(vowel)
        m = k
        while vowel and m < len(text) and text[m] in _MADD_SIGNS:
            m += 1
        units.append(_Unit(i, c, j - i, vowel, m - k, m))
        i = m
    return units


def _syllable(letter: str, count: int, vowel: str, madd: int) -> str:
    return letter * count + vowel + (_MADD_OF[vowel] * madd if vowel else "")


def _near(a: str, b: str) -> bool:
    return b in LOOKALIKE.get(a, "") or a in LOOKALIKE.get(b, "")


def _variants(
    text: str, rules: frozenset[str], *, separate_syllables: bool
) -> tuple[list[tuple[str, str]], list[str], list[str], str | None, dict[str, int]]:
    """Варианты ошибок: (вид, строка) типичных, «ясной гласной» последнего слога, «другого слога»
    чтение без последней гласной (только для карточки из отдельных слогов) и номер слога
    каждого варианта."""
    units = _units(text)
    typical: list[tuple[str, str]] = []
    tail: list[str] = []
    other: list[str] = []
    no_last: str | None = None
    where: dict[str, int] = {}
    for n, u in enumerate(units):
        added = len(typical), len(tail), len(other)

        def put(syllable: str, u: _Unit = u) -> str:
            return text[: u.start] + syllable + text[u.end :]

        is_last = separate_syllables and len(units) > 1 and n == len(units) - 1 and bool(u.vowel)
        if u.vowel:
            for o in _VOWEL_ORDER:
                if o != u.vowel:
                    variant = put(_syllable(u.letter, u.count, o, u.madd))
                    if is_last:
                        tail.append(variant)
                    elif "vowel" in rules:
                        typical.append(("vowel", variant))
            without = put(u.letter * u.count)
            if is_last:
                no_last = without
            elif "no_vowel" in rules:
                typical.append(("no_vowel", without))
            if u.madd and "short_madd" in rules:
                typical.append(("short_madd", put(_syllable(u.letter, u.count, u.vowel, 0))))
        if u.count > 1 and "no_shadda" in rules:
            typical.append(("no_shadda", put(_syllable(u.letter, 1, u.vowel, u.madd))))
        if "lookalike" in rules:
            typical.extend(
                ("lookalike", put(_syllable(o, u.count, u.vowel, u.madd)))
                for o in LOOKALIKE.get(u.letter, "")
            )
        other.extend(_other_syllables(text, u))
        new = [v for _, v in typical[added[0] :]] + tail[added[1] :] + other[added[2] :]
        for variant in [*new, *([no_last] if is_last and no_last else [])]:
            where.setdefault(variant, n)
    return typical, tail, other, no_last, where


def _other_syllables(text: str, u: _Unit) -> list[str]:
    """Слог с другой, не похожей буквой и любой огласовкой (соперник «другой слог», §11.8g)."""
    vowels = _VOWEL_ORDER if u.vowel else ("",)
    return [
        text[: u.start] + _syllable(o, u.count, w, u.madd) + text[u.end :]
        for o in sorted(CONSONANTS)
        if o != u.letter and not _near(u.letter, o)
        for w in vowels
    ]


def _diff(a: float, b: float) -> float:
    """a − b; оба −inf (модель не слышит ни того, ни другого) — 0, не nan."""
    return 0.0 if a == b == -math.inf else a - b


def _finite(value: float) -> float:
    return max(-MARGIN_CAP, min(MARGIN_CAP, value))


def _logsumexp(values: Sequence[float]) -> float:
    top = max(values)
    if top == -math.inf:
        return top
    return top + math.log(sum(math.exp(v - top) for v in values))


def full_reading(accepted: Sequence[str]) -> str:
    """Чтение со всеми гласными (слитное): от него строятся варианты ошибок и разбор ошибки."""
    return max(accepted, key=lambda a: sum(c in _VOWEL_SIGNS for c in a))


def syllable_card(text: str) -> bool:
    """Карточка из отдельных слогов («بُ», «رَ رِ رُ»): в каждом слове одна буква. Такие
    читаются со всеми гласными — чтение с остановкой не засчитывается (FR-70 п. 2)."""
    words = text.split()
    return bool(words) and all(
        sum(unicodedata.category(c) == "Lo" for c in word) == 1 for word in words
    )


def accepted_references(
    text: str, references: Sequence[tuple[str, str]]
) -> tuple[tuple[str, str], ...]:
    """Верные чтения карточки (FR-70 п. 2): карточка из отдельных слогов читается со всеми
    гласными — только слитно (wasl, первый эталон); остальные — и слитно, и с остановкой."""
    return tuple(references[:1]) if syllable_card(text) else tuple(references)


def card_verdict(decision: CardDecision, policy: CardPolicy) -> Verdict:
    """Вердикт карточки по слогам (ADR-0095); все верны, но есть мягкая подсказка — «засчитано»;
    «не расслышал» — «ещё раз»."""
    if decision.unheard:
        return Verdict.AGAIN
    if decision.syllables:
        verdict = policy.verdict_for([s.level for s in decision.syllables])
    else:  # в строке нет букв фонетизатора (заглушка бота) — по ответу на всю строку
        verdict = Verdict.EXCELLENT if decision.outcome == "passed" else Verdict.FAILED
    return Verdict.PASSED if verdict is Verdict.EXCELLENT and decision.hints else verdict


def heard_line(base: str, syllables: Sequence[Syllable]) -> str:
    """Что прочитано: слитное чтение, где каждый не-«ok» слог заменён на услышанный."""
    pairs = list(zip(_units(base), syllables, strict=True))
    for unit, syllable in reversed(pairs):
        if syllable.level != SYLLABLE_OK:
            base = base[: unit.start] + syllable.heard + base[unit.end :]
    return base


def _scored_at_once(variants: Sequence[str], score_many: Any) -> dict[str, float]:
    """Баллы всех вариантов одним вызовом батча; нет батча — пусто (считаются поштучно)."""
    if score_many is None:
        return {}
    unique = list(dict.fromkeys(variants))
    return dict(zip(unique, score_many(unique), strict=True))


def _by_syllable(
    *,
    base: str,
    typical: Sequence[str],
    other: Sequence[str],
    no_last: str | None,
    where: dict[str, int],
    policy: CardPolicy,
    good: float,
    score: Callable[[str], float],
    best: Callable[[Sequence[str]], tuple[str, float]],
) -> tuple[Syllable, ...]:
    """Те же пороги, что у строки, но отдельно для каждого слога (ADR-0095)."""
    out = []
    for n, u in enumerate(_units(base)):
        found: list[tuple[float, str, str]] = []  # (маржа, уровень, вариант)
        for group, error_below, doubt_below in (
            (typical, policy.error_margin, policy.pass_margin),
            (other, policy.other_error, policy.other_again),
        ):
            variant, value = best([v for v in group if where[v] == n])
            gap = _diff(good, value)
            if variant and gap < doubt_below:
                level = SYLLABLE_ERROR if gap < error_below else SYLLABLE_DOUBT
                found.append((gap, level, variant))
        if no_last is not None and where[no_last] == n:
            gap = _diff(good, score(no_last))
            if gap < policy.pass_margin:  # последняя гласная почти не слышна
                found.append((gap, SYLLABLE_DOUBT, no_last))
        text = base[u.start : u.end]
        if not found:
            out.append(Syllable(text, SYLLABLE_OK, ""))
            continue
        _, level, variant = min(found, key=lambda f: (f[1] != SYLLABLE_ERROR, f[0]))
        heard = variant[u.start : u.end + len(variant) - len(base)]
        out.append(Syllable(text, level, heard))
    return tuple(out)


def decide(
    accepted: Sequence[str],
    score: Callable[[str], float],
    policy: CardPolicy,
    *,
    separate_syllables: bool,
    rules: frozenset[str] = ALL_RULES,
    soft_kinds: frozenset[str] | None = None,
    # По смыслу sounds: Callable[[str], Sequence[str]] | None, score_many:
    # Callable[[Sequence[str]], Sequence[float]] | None. Any — потому что тесты зовут decide с
    # ``**kwargs: frozenset[str]``, и mypy --strict сверяет этот тип с каждым ключевым параметром.
    sounds: Any = None,
    score_many: Any = None,
) -> CardDecision:
    """Ответ по карточке.

    ``accepted`` — верные чтения в записи фонетизатора бота (слитно и с остановкой; варианты
    ошибок строятся от чтения с наибольшим числом гласных — слитного, где бы оно ни стояло).
    Карточка из отдельных слогов (``separate_syllables``, «رَ رِ رُ») читается со всеми
    гласными — чтение без последней гласной в ``accepted`` не передают.
    ``rules`` — какие ошибки ищем на уроке (`CardPolicy.rules_for`); ``soft_kinds`` — какие из них
    дают только подсказку (по умолчанию `CardPolicy.soft_kinds`). ``sounds`` — звуки варианта
    для модели: вариант, который звучит как верное чтение, — не ошибка (по умолчанию — сама строка).
    ``score_many`` — баллы многих вариантов одним вызовом (батч-CTC): передан — все варианты
    считаются им разом, решение то же.
    """
    if not accepted:
        raise ValueError("У карточки нет верного чтения")
    soft = policy.soft_kinds if soft_kinds is None else soft_kinds
    base = full_reading(accepted)
    typical, tail, other, no_last, where = _variants(
        base, rules, separate_syllables=separate_syllables
    )

    def heard_as(variant: str) -> tuple[str, ...]:
        return tuple(sounds(variant) if sounds else variant)

    right = {heard_as(a) for a in accepted}
    every = [*accepted, *(v for _, v in typical), *tail, *other, *([no_last] if no_last else [])]
    cache: dict[str, float] = _scored_at_once(every, score_many)

    def s(variant: str) -> float:
        if variant not in cache:
            cache[variant] = score(variant)
        return cache[variant]

    def best(variants: Sequence[str]) -> tuple[str, float]:
        scored = [(v, s(v)) for v in variants if heard_as(v) not in right]
        return max(scored, key=lambda x: x[1], default=("", -math.inf))

    good = _logsumexp([s(a) for a in accepted])
    reading = max(accepted, key=s)
    kinds: dict[str, str] = {}
    for kind, variant in typical:
        kinds.setdefault(variant, kind)
    hard = [v for v, k in kinds.items() if k not in soft]
    rival, rival_score = best(hard)
    stranger, stranger_score = best(other)
    margin = _diff(good, rival_score)
    margin_other = _diff(good, stranger_score)

    by_syllable = partial(
        _by_syllable, base=base, typical=(*hard, *tail), other=other, no_last=no_last,
        where=where, policy=policy, good=good, score=s, best=best,
    )  # fmt: skip

    def answer(
        outcome: Outcome, hints: tuple[str, ...] = (), *, unheard: bool = False
    ) -> CardDecision:
        return CardDecision(
            outcome, reading, None, _finite(margin), _finite(margin_other), hints=hints,
            unheard=unheard, syllables=() if unheard else by_syllable(),
        )  # fmt: skip

    def error(winner: str, kind: str, *, other_syllable: bool = False) -> CardDecision:
        return CardDecision(
            "error", winner, kind, _finite(margin), _finite(margin_other), other_syllable,
            syllables=by_syllable(),
        )  # fmt: skip

    heard_nothing = max([good, rival_score, stranger_score, *(s(v) for v in tail)])
    if heard_nothing == -math.inf:
        return answer("again", unheard=True)  # тишина: бот не расслышал
    shortest = min(len(heard_as(a)) for a in accepted)
    checked = [v for v in (*hard, *other) if heard_as(v) not in right] + tail
    heard = [v for v in checked if s(v) > -math.inf]
    if good == -math.inf and all(len(heard_as(v)) < shortest for v in heard):
        # верное невозможно: запись короче верного чтения — не расслышал
        return answer("again", unheard=True)
    if margin_other < policy.other_error:
        return error(stranger, OTHER_SYLLABLE, other_syllable=True)
    if margin < policy.error_margin:
        return error(rival, kinds[rival])
    outcome: Outcome = (
        "again" if margin_other < policy.other_again or margin < policy.pass_margin else "passed"
    )
    hints: list[str] = []
    if tail:  # «ясная гласная»: верная — засчитано, ясно другая — ошибка, почти не слышна — ещё раз
        last, last_score = best(tail)
        margin_last = _diff(good, last_score)
        if margin_last < policy.error_margin:
            return error(last, "vowel")
        if margin_last < policy.pass_margin:
            outcome = "again"
        elif no_last is not None and _diff(good, s(no_last)) < policy.pass_margin:
            outcome = "again"
            hints.append(LAST_VOWEL)
    for kind in sorted(soft & rules):
        soft_variants = [v for v, k in kinds.items() if k == kind]
        if _diff(good, best(soft_variants)[1]) < policy.pass_margin:
            hints.append(kind)
    return answer(outcome, tuple(hints))


def assess_syllables(base: str, syllables: Sequence[Syllable]) -> Assessment:
    """Оценка по слогам: балл — по всей строке, а каждая ошибка не шире своего слога (склейка
    соседних слогов не помещается в ``detected_errors``, ADR-0095)."""
    whole = assess(base, heard_line(base, syllables))
    several = count_syllables(base) > 1
    errors = []
    for unit, syllable in zip(_units(base), syllables, strict=True):
        if syllable.level == SYLLABLE_OK:
            continue
        for error in assess(syllable.text, syllable.heard).errors:
            position = unit.start + error.position
            at = syllable_at(base, position) if several else None
            errors.append(replace(error, position=position, syllable=at))
    return replace(whole, errors=tuple(errors))


# --- слог проверки → буква и слово книги (ADR-0095) -------------------------------------------

_SUKUN: Final = "ْ"
_SHADDA: Final = "ّ"
_KASRA: Final = "ِ"
_HAMZA: Final = "ء"
_HAMZA_SEATS: Final = frozenset("أإؤئآٱ")
# буква долготы → гласные (и танвин фатха), после которых она сама не читается согласным
_LENGTHENS: Final = {"ا": "\u064e\u064b", "ى": "\u064e\u064b", "و": "\u064f", "ي": "\u0650"}


@dataclass(frozen=True, slots=True)
class BookSyllable:
    """Слог так, как его видит ученик: слово строки, что нужно и что услышано."""

    word: str
    need: str
    heard: str


def _lengthens(letter: str, cluster: str, before: str) -> bool:
    """Буква долготы: ا ى و ي без своих знаков после «своей» гласной предыдущей буквы."""
    return cluster == letter and any(c in _LENGTHENS.get(letter, "") for c in before)


def _book_letters(text: str) -> list[tuple[str, str, str]]:
    """Буквы строки по порядку: (звук для сравнения, буква со знаками, слово). Хамза на любой
    подставке и «ا» с огласовкой (اِ) — звук «ء»; буква с шаддой — дважды, как у фонетизатора."""
    out = []
    for word in text.split():
        before = ""  # предыдущая буква слова со знаками
        for i, letter in enumerate(word):
            if unicodedata.category(letter) != "Lo":
                continue
            end = i + 1
            while end < len(word) and unicodedata.category(word[end]) == "Mn":
                end += 1
            cluster = word[i:end]
            lengthens = _lengthens(letter, cluster, before)
            before = cluster
            if lengthens:
                continue
            alef_vowel = letter == "ا" and any(c in SHORT_VOWELS for c in cluster)
            sound = _HAMZA if letter in _HAMZA_SEATS or alef_vowel else letter
            sound = "ت" if sound == "ة" else sound  # слитное чтение
            out += [(sound, cluster, word)] * (2 if _SHADDA in cluster else 1)
    return out


def _written(unit: _Unit, need: str) -> str:
    """Услышанный слог письмом книги: хамза — на подставке, без гласной — сукун."""
    letter = unit.letter
    if letter == _HAMZA:
        keeps_alef = need.startswith(("ا", "ٱ"))
        letter = need[0] if keeps_alef else "إ" if unit.vowel == _KASRA else "أ"
    shadda = _SHADDA if unit.count > 1 and _SHADDA in need else ""
    return letter + shadda + (unit.vowel or ("" if shadda else _SUKUN))


def in_book(text: str, syllables: Sequence[Syllable]) -> list[BookSyllable]:
    """Каждому слогу проверки — его букву и слово в тексте карточки. Фонетизатор склеивает
    соседние слова («أُزْ زَ» → «ززَ»): слог показывается по последней букве, на ней гласная."""
    book = _book_letters(text)
    units = [_units(s.text)[0] for s in syllables]
    sounds = [(unit.letter, n) for n, unit in enumerate(units) for _ in range(unit.count)]
    matcher = SequenceMatcher(
        a=[sound for sound, _, _ in book], b=[sound for sound, _ in sounds], autojunk=False
    )
    found: dict[int, int] = {}  # номер слога → номер его последней буквы в тексте
    for a, b, size in matcher.get_matching_blocks():
        for k in range(size):
            found[sounds[b + k][1]] = a + k
    out = []
    word = text.split(maxsplit=1)[0] if text.split() else text
    for n, (syllable, unit) in enumerate(zip(syllables, units, strict=True)):
        if n in found:
            _, need, word = book[found[n]]
        else:  # звука нет в тексте (стык слов) — пишем сам слог, слово — предыдущее
            need = _written(unit, "")
        heard = _units(syllable.heard)
        out.append(BookSyllable(word, need, _written(heard[-1], need) if heard else syllable.heard))
    return out
