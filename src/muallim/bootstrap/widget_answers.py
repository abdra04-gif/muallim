"""Не отвечать Telegram на «нажатия» из виджета (ADR-0091).

Нажатие в виджете бот превращает в обычную кнопку (``presentation/telegram/widgets.py``) с номером
``widget:…``. Обработчики кнопок отвечают ``answerCallbackQuery``, но такого запроса нет —
на виджет уже ответили ``answerWidgetQuery``. Здесь этот лишний ответ гасится на уровне HTTP-клиента
бота; поэтому код — в сборке бота, а не в обработчиках. Всплывающее окно (``show_alert``) на виджет
показать нечем — его текст уходит ученику сообщением, иначе нажатие выглядело бы пустым.
"""

from aiogram import Bot
from aiogram.client.session.middlewares.base import (
    BaseRequestMiddleware,
    NextRequestMiddlewareType,
)
from aiogram.methods import AnswerCallbackQuery, Response, TelegramMethod
from aiogram.methods.base import TelegramType

from muallim.presentation.telegram.widgets import SYNTHETIC


class SkipSyntheticAnswers(BaseRequestMiddleware):
    async def __call__(
        self,
        make_request: NextRequestMiddlewareType[TelegramType],
        bot: Bot,
        method: TelegramMethod[TelegramType],
    ) -> Response[TelegramType]:
        if isinstance(method, AnswerCallbackQuery) and method.callback_query_id.startswith(
            SYNTHETIC
        ):
            if method.show_alert and method.text:
                chat_id = method.callback_query_id.removeprefix(SYNTHETIC).split(":", 1)[0]
                await bot.send_message(int(chat_id), method.text, parse_mode=None)
            return Response[TelegramType](ok=True, result=True)
        return await make_request(bot, method)


def skip_synthetic_answers(bot: Bot) -> None:
    bot.session.middleware(SkipSyntheticAnswers())
