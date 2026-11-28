"""Показ экранов в одном сообщении (ADR-0024): кнопки меняют экран на месте, чат не растёт.

Новое сообщение — только для /команд и результата голосового; у предыдущего экрана кнопки
убираются, чтобы не путаться. Память ``Display`` — кэш file_id картинок и номер текущего экрана
чата; один объект на контейнер DI (bootstrap/di.py), поэтому два бота не мешают друг другу.
Сбрасывается при перезапуске — это не данные исследования. Там же — file_id роликов
«🎬 Как произносить» (ключ ``video:<ключ ролика>``, ADR-0074).
"""

import logging
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Final

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramNotFound
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InaccessibleMessage,
    InputMediaPhoto,
    Message,
)

from muallim.application.ports.storage import Video
from muallim.presentation.telegram.screens import Screen
from muallim.presentation.telegram.widgets import SendWidget, load_html

logger: Final = logging.getLogger(__name__)


def message_of(cb: CallbackQuery) -> Message | None:
    msg = cb.message
    return None if msg is None or isinstance(msg, InaccessibleMessage) else msg


async def drop_sound(display: "Display", msg: Message) -> None:
    """Ученик ушёл с карточки в меню: автоэталон над ней больше не нужен (TD-FN-93 п. 1)."""
    if msg.bot is not None:
        await display.drop_sound(msg.bot, msg.chat.id)


@dataclass
class Display:
    file_ids: dict[str, str] = field(default_factory=dict)  # ключ картинки → Telegram file_id
    last_screen: dict[int, int] = field(default_factory=dict)  # чат → сообщение текущего экрана
    # чат → автоголосовое эталона над карточкой (ADR-0061); после перезапуска забывается — и
    # старое голосовое просто остаётся в чате
    sounds: dict[int, int] = field(default_factory=dict)
    # Telegram отказал виджетам насовсем (боту нельзя, нет метода, битый файл) — до перезапуска
    # не пробуем: иначе каждая главная удаляла бы сообщение и делала лишний запрос
    widgets_off: bool = False

    def keep_sound(self, chat_id: int, message_id: int) -> None:
        self.sounds[chat_id] = message_id

    async def drop_sound(self, bot: Bot, chat_id: int) -> None:
        """Убрать прошлое автоголосовое: ученик ушёл с карточки, над которой оно было."""
        old = self.sounds.pop(chat_id, None)
        if old is not None:
            with suppress(TelegramBadRequest):
                await bot.delete_message(chat_id, old)

    async def send_video(self, bot: Bot, chat_id: int, video: Video) -> Message:
        """Ролик (ADR-0074): первый раз — файлом, дальше — по file_id. Telegram не узнал
        file_id (другой бот, файл удалён) — забыть его и загрузить файлом заново."""
        name = f"video:{video.key}"
        cached = self.file_ids.get(name)
        if cached:
            try:
                return await self._video(bot, chat_id, video, cached)
            except TelegramBadRequest as error:
                logger.info("file_id ролика %s не подошёл (%s) — загружаю файлом", video.key, error)
                self.file_ids.pop(name, None)
        upload = BufferedInputFile(video.data, filename=f"{video.key}.mp4")
        msg = await self._video(bot, chat_id, video, upload)
        if msg.video:
            self.file_ids[name] = msg.video.file_id
        return msg

    @staticmethod
    async def _video(
        bot: Bot, chat_id: int, video: Video, file: str | BufferedInputFile
    ) -> Message:
        return await bot.send_video(
            chat_id, file, supports_streaming=True, width=video.width, height=video.height,
            duration=round(video.seconds),
        )  # fmt: skip

    def _photo(self, screen: Screen) -> str | BufferedInputFile:
        assert screen.image is not None  # noqa: S101
        cached = self.file_ids.get(screen.image_key) if screen.image_key else None
        return cached or BufferedInputFile(screen.image, filename="screen.png")

    def _remember(self, screen: Screen, msg: Message) -> None:
        if screen.image_key and msg.photo:
            self.file_ids[screen.image_key] = msg.photo[-1].file_id

    async def _retire(self, bot: Bot, chat_id: int, new_id: int) -> None:
        old = self.last_screen.get(chat_id)
        self.last_screen[chat_id] = new_id
        if old and old != new_id:
            with suppress(TelegramBadRequest):  # сообщение удалено или уже без кнопок
                await bot.edit_message_reply_markup(
                    chat_id=chat_id, message_id=old, reply_markup=None
                )

    async def send(self, bot: Bot, chat_id: int, screen: Screen, widget: bool = True) -> Message:
        """Экран — одним сообщением; с ``details`` — двумя, кнопки у второго (оно и есть экран).
        С ``widget`` — виджетом (Bot API 10.4, ADR-0091); не вышло — обычным экраном."""
        if widget and (sent := await self._send_widget(bot, chat_id, screen)):
            await self._retire(bot, chat_id, sent.message_id)
            return sent
        keyboard = None if screen.details else screen.keyboard
        if screen.image is not None:
            msg = await bot.send_photo(
                chat_id, self._photo(screen), caption=screen.caption, reply_markup=keyboard
            )
            self._remember(screen, msg)
        else:
            msg = await bot.send_message(chat_id, screen.caption, reply_markup=keyboard)
        if screen.details:
            msg = await bot.send_message(chat_id, screen.details, reply_markup=screen.keyboard)
        await self._retire(bot, chat_id, msg.message_id)
        return msg

    async def _send_widget(self, bot: Bot, chat_id: int, screen: Screen) -> Message | None:
        """Виджет с подписью и кнопками экрана (запасной путь для приложений без виджетов)."""
        if screen.widget is None or self.widgets_off:
            return None
        try:
            sent = await bot(
                SendWidget(
                    chat_id=chat_id,
                    html=load_html(screen.widget.name),
                    chat_data=screen.widget.chat_data,
                    caption=screen.caption,
                    reply_markup=screen.keyboard,
                )
            )
        except (TelegramAPIError, ValueError, OSError) as error:
            # сеть, 429 и 5xx — временно: в следующий раз пробуем снова
            self.widgets_off = isinstance(error, (TelegramNotFound, ValueError, OSError)) or (
                isinstance(error, TelegramBadRequest) and "WIDGET" in str(error)
            )
            logger.warning("Виджет %s не отправлен (%s) — обычный экран", screen.widget.name, error)
            return None
        return sent if isinstance(sent, Message) else None

    async def show(self, msg: Message, screen: Screen) -> None:
        """Заменить экран в том же сообщении; если тип не совпадает — новое вместо старого."""
        bot = msg.bot
        assert bot is not None  # noqa: S101
        if sent := await self._send_widget(bot, msg.chat.id, screen):
            with suppress(TelegramBadRequest):  # старое — только когда новое уже в чате
                await msg.delete()
            await self._retire(bot, msg.chat.id, sent.message_id)
            return
        if screen.details:  # не правится на месте: новое сообщение
            with suppress(TelegramBadRequest):
                await msg.delete()
            await self.send(bot, msg.chat.id, screen, widget=False)
            return
        try:
            if screen.image is not None and msg.photo:
                media = InputMediaPhoto(
                    media=self._photo(screen), caption=screen.caption, parse_mode="HTML"
                )
                edited = await msg.edit_media(media, reply_markup=screen.keyboard)
                if isinstance(edited, Message):
                    self._remember(screen, edited)
                self.last_screen[msg.chat.id] = msg.message_id
                return
            if screen.image is None and msg.text:
                await msg.edit_text(screen.caption, reply_markup=screen.keyboard)
                self.last_screen[msg.chat.id] = msg.message_id
                return
        except TelegramBadRequest as error:
            if "not modified" in str(error):
                return
            logger.info("Экран не изменить на месте (%s) — отправляю заново", error)
        with suppress(TelegramBadRequest):
            await msg.delete()
        await self.send(bot, msg.chat.id, screen, widget=False)
