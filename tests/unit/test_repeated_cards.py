"""Одна и та же картинка два шага подряд не показывается (автор 2026-12-11, ADR-0099).

Пример: с. 10, шаги 10 и 11 — «إِ» как правило и «إِ» как слог. Тексты правил ученику не видны,
поэтому правило, за которым идёт карточка с тем же текстом, пропускается. Похожие знаки
(أَ / إِ / أُ — разные огласовки и хамзы) сравниваются побуквенно и повторами не считаются.
"""

from itertools import pairwise

import pytest

from muallim.domain.curriculum import Curriculum, LessonItem
from muallim.presentation.telegram import render, screens


@pytest.fixture(autouse=True)
def _captions_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render, "available", lambda: False)


def _walk(c: Curriculum) -> list[LessonItem]:
    """Шаги так, как их проходит ученик: «▶️ Дальше» от первой карточки до конца книги."""
    out = [c.first_item()]
    while (following := screens._around(c, out[-1])[1]) is not None:
        out.append(following)
    return out


def test_page_10_steps_10_and_11_are_not_the_same_picture(curriculum: Curriculum) -> None:
    caption = screens.card(curriculum, curriculum.item("L003-06"), False, False).caption
    assert "шаг 5 из 8" in caption  # из 16 карточек: алфавит — один экран, четыре повтора пропущены
    assert "8" in screens.page_intro(curriculum, curriculum.page(10), None).caption


def test_nobody_sees_the_same_text_twice_in_a_row(curriculum: Curriculum) -> None:
    walk = _walk(curriculum)
    assert len(walk) > 800  # дошли почти до конца книги
    twins = [(a.id, b.id) for a, b in pairwise(walk) if a.text == b.text]
    assert not twins, twins


def test_only_rules_before_an_identical_card_are_hidden(curriculum: Curriculum) -> None:
    shown = {i.id for i in _walk(curriculum)}
    lessons = {les.id: les for les in curriculum.lessons}
    hidden = [
        i
        for les in curriculum.lessons
        if les.section != "alphabet"  # строки алфавита — один экран (ADR-0097)
        for i in les.items
        if i.id not in shown
    ]
    assert {i.id for i in hidden} >= {"L003-03", "L003-05", "L003-07", "L003-09"}
    for item in hidden:
        nxt = curriculum.next_item(item.id)
        assert item.kind.value == "rule" and nxt is not None and nxt.text == item.text, item.id
        assert item in lessons[curriculum.locate(item.id)[0].id].items


def test_similar_but_different_signs_are_not_hidden(curriculum: Curriculum) -> None:
    """أَ / إِ / أُ — разные карточки: все три слога и последняя строка остаются."""
    shown = {i.id for i in _walk(curriculum)}
    assert {"L003-04", "L003-06", "L003-08", "L003-10", "L003-11"} <= shown
