"""Нажатия в виджете главной, у которых нет своей кнопки (ADR-0091, кусок A).

«▶ Начать / Продолжить» и буква на карте решаются здесь так же, как на главной кнопками, и
передаются дальше обычной кнопкой (``PageOpen`` / ``GoItem``) — экраны и проверки те же.
"""

from typing import Final

from aiogram import Bot, Dispatcher, Router
from aiogram.types import CallbackQuery, Update
from dishka import FromDishka

from muallim.application.use_cases.progress import GetProgress
from muallim.domain.curriculum import Curriculum
from muallim.domain.learner import Learner
from muallim.presentation.telegram import screens, texts
from muallim.presentation.telegram.callbacks import GoItem, HomeGo, LetterOpen, PageOpen

router: Final = Router(name="home_widget")


async def _press(cb: CallbackQuery, data: str, dispatcher: Dispatcher, bot: Bot) -> None:
    """Та же «кнопка» с другим действием: тот же номер нажатия, то же сообщение."""
    update = Update(update_id=0, callback_query=cb.model_copy(update={"data": data}))
    await dispatcher.feed_update(bot, update)


@router.callback_query(HomeGo.filter())
async def cb_home_go(
    cb: CallbackQuery,
    dispatcher: Dispatcher,
    bot: Bot,
    learner: FromDishka[Learner],
    cur: FromDishka[Curriculum],
    progress: FromDishka[GetProgress],
) -> None:
    """Как большая кнопка главной: новичку — скан первой страницы, иначе — карточка курсора."""
    p = await progress.execute(learner)
    item = p.continue_item or cur.first_item()
    fresh = p.attempts_total == 0 and item == cur.first_item()
    target = PageOpen(n=cur.page_of(item.id)[0].number) if fresh else GoItem(item_id=item.id)
    await _press(cb, target.pack(), dispatcher, bot)


@router.callback_query(LetterOpen.filter())
async def cb_letter_open(
    cb: CallbackQuery,
    callback_data: LetterOpen,
    dispatcher: Dispatcher,
    bot: Bot,
    cur: FromDishka[Curriculum],
) -> None:
    """Буква на карте — начало её урока-страницы."""
    letters = screens.alphabet_letters(cur)
    lesson = (
        screens.letter_lesson(cur, letters[callback_data.i])
        if 0 <= callback_data.i < len(letters)
        else None
    )
    if lesson is None or not lesson.items:
        await cb.answer(texts.STALE_BUTTON, show_alert=True)
        return
    page = cur.page_of(lesson.items[0].id)[0]
    await _press(cb, PageOpen(n=page.number).pack(), dispatcher, bot)
