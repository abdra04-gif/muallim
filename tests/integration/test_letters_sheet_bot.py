"""FR-52 (пакет В, круг 1, ADR-0062): шпаргалка букв через бота.

Карточка урока → «шпаргалка» (буквы по книге до урока) → 🔊 буквы → «◀️ Назад» на ту же карточку;
«🔤 Знаки» → шпаргалка до урока, где ученик остановился → «◀️ Назад» на «Знаки».
Настоящие обработчики, DI и SQLite (окружение — как в test_settings_bot); распознавание — заглушка.
"""

import pytest
from aiogram import Dispatcher
from dishka import AsyncContainer

from muallim.presentation.telegram import callbacks as cb
from muallim.presentation.telegram.callbacks import GoItem, Home, Signs
from tests.integration import test_settings_bot as settings_bot
from tests.integration.test_settings_bot import _on_home, _view

app = settings_bot.app  # окружение бота — та же фикстура (SQLite, DI, эталоны в tmp_path)

pytestmark = pytest.mark.integration

MIM_STEP = "L006-03"  # «مِ», урок 6 · Мим: до него по книге — ء ر ز
RA_HEAD = "L004-05"  # «رَ رِ رُ» — головная карточка урока ر


SHEET_LABEL = "📋 Шпаргалка букв"  # кнопку убрали (ADR-0097)


async def test_sheet_button_is_gone_everywhere_until_the_update(
    app: tuple[Dispatcher, AsyncContainer],
) -> None:
    """Автор 2026-12-11 (ADR-0097): шпаргалки нет на карточке, в «Подробнее» и в «Знаках»."""
    dp, _ = app
    person = await _on_home(dp)
    await person.press(GoItem(item_id=MIM_STEP))
    assert SHEET_LABEL not in _view(person)[1]
    await person.press(cb.Deep(item_id=MIM_STEP))
    assert all(not t.startswith(SHEET_LABEL) for t in _view(person)[1])
    await person.press(Home())
    await person.press(Signs())
    assert all(not t.startswith(SHEET_LABEL) for t in _view(person)[1])


async def test_new_learner_signs_have_no_sheet(app: tuple[Dispatcher, AsyncContainer]) -> None:
    dp, _ = app
    person = await _on_home(dp)
    await person.press(Signs())
    assert all(not t.startswith(SHEET_LABEL) for t in _view(person)[1])
