"""Согласие, «Мои данные» и удаление (FR-09, FR-10)."""

from typing import Final

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka import FromDishka

from muallim.application.use_cases.learners import DeleteMyData, SetResearchConsent
from muallim.application.use_cases.progress import GetProgress
from muallim.application.use_cases.screen import ScreenState
from muallim.domain.curriculum import Curriculum
from muallim.domain.learner import Learner
from muallim.presentation.telegram import keyboards, screens, texts
from muallim.presentation.telegram.callbacks import Consent, DeleteData, Privacy
from muallim.presentation.telegram.display import Display, drop_sound, message_of
from muallim.presentation.telegram.screens import Screen

router: Final = Router(name="learner.data")


@router.callback_query(Privacy.filter())
async def cb_privacy(
    cb: CallbackQuery,
    display: FromDishka[Display],
    learner: FromDishka[Learner],
    screen_state: FromDishka[ScreenState],
) -> None:
    await screen_state.menu(learner)  # не карточка: голосовое здесь не оценивается
    if msg := message_of(cb):
        await drop_sound(display, msg)  # ушёл с карточки — автоэталон убрать
        await display.show(msg, screens.privacy(learner.research_consent, learner.pseudonym))
    await cb.answer()


@router.callback_query(Consent.filter())
async def cb_consent(
    cb: CallbackQuery,
    screen_state: FromDishka[ScreenState],
    callback_data: Consent,
    display: FromDishka[Display],
    learner: FromDishka[Learner],
    uc: FromDishka[SetResearchConsent],
    cur: FromDishka[Curriculum],
    progress: FromDishka[GetProgress],
) -> None:
    await screen_state.menu(learner)  # не карточка: голосовое здесь не оценивается
    await uc.execute(learner, callback_data.granted)
    await cb.answer(texts.CONSENT_SAVED_YES if callback_data.granted else texts.CONSENT_SAVED_NO)
    if msg := message_of(cb):
        if callback_data.then == "privacy":
            screen = screens.privacy(learner.research_consent, learner.pseudonym)
        else:
            screen = screens.home(cur, await progress.execute(learner))
        await display.show(msg, screen)


@router.callback_query(DeleteData.filter(F.confirmed.is_(False)))
async def cb_delete_ask(
    cb: CallbackQuery,
    display: FromDishka[Display],
    learner: FromDishka[Learner],
    screen_state: FromDishka[ScreenState],
) -> None:
    await screen_state.menu(learner)  # не карточка: голосовое здесь не оценивается
    if msg := message_of(cb):
        await display.show(msg, Screen(texts.DELETE_CONFIRM, keyboards.delete_confirm()))
    await cb.answer()


@router.callback_query(DeleteData.filter(F.confirmed.is_(True)))
async def cb_delete(
    cb: CallbackQuery,
    state: FSMContext,
    learner: FromDishka[Learner],
    uc: FromDishka[DeleteMyData],
) -> None:
    await uc.execute(learner)
    await state.clear()  # ожидание эталона забыто; экран удалён каскадом
    if msg := message_of(cb):
        await msg.edit_text(texts.DELETE_DONE)
    await cb.answer()
