"""Сквозной путь ученика через настоящие обработчики aiogram (TD-FN-06, R-15).

Всё настоящее, кроме Telegram: диспетчер, роутер, DI-контейнер, сценарии, SQLite, заглушка
распознавания (ADR-0006). Вместо серверов Telegram — сессия, которая записывает вызовы API и
отвечает правдоподобными объектами. Так проверяется то, что раньше проверялось только руками
в Telegram: апдейт → обработчик → сценарий → БД → экран.
"""

from collections.abc import AsyncGenerator, AsyncIterator, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.filters.callback_data import CallbackData
from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageMedia,
    EditMessageText,
    GetFile,
    GetMe,
    SendMessage,
    SendPhoto,
    TelegramMethod,
)
from aiogram.types import (
    CallbackQuery,
    Chat,
    File,
    InlineKeyboardMarkup,
    Message,
    PhotoSize,
    Update,
    User,
    Voice,
)
from dishka import AsyncContainer
from dishka.integrations.aiogram import setup_dishka
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from muallim.application.ports.repositories import (
    AttemptRepository,
    LearnerProfileRepository,
    LearnerRepository,
)
from muallim.application.use_cases.curriculum import PublishCurriculum
from muallim.bootstrap.config import Settings
from muallim.bootstrap.di import create_container
from muallim.domain.curriculum import Curriculum, ItemKind
from muallim.infrastructure.db.engine import create_engine
from muallim.infrastructure.db.tables import interaction_events, metadata
from muallim.infrastructure.db.views import create_views
from muallim.presentation.telegram import texts
from muallim.presentation.telegram.callbacks import (
    Consent,
    DeleteData,
    Dispute,
    DisputeReason,
    GoItem,
    PageOpen,
    Profile,
    QuizAnswer,
)
from muallim.presentation.telegram.handlers import router
from muallim.presentation.telegram.widgets import SendWidget

pytestmark = pytest.mark.integration

BOT_USER = User(id=1, is_bot=True, first_name="Muallim", username="muallim_bot")
NOW = datetime(2026, 10, 17, 12, 0, tzinfo=UTC)


class FakeTelegram(BaseSession):
    """Сервер Telegram в памяти: каждый вызов API записывается, ответы — минимальные объекты."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod[Any]] = []
        self.shown: list[Message] = []  # все сообщения бота по порядку (новые и изменённые)
        self._next_id = 1000

    async def close(self) -> None:
        return None

    async def make_request(
        self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None
    ) -> Any:
        self.calls.append(method)
        if isinstance(method, GetMe):
            return BOT_USER
        if isinstance(method, GetFile):
            return File(file_id=method.file_id, file_unique_id="f", file_path="voice/1.oga")
        if isinstance(method, SendWidget):  # Bot API 10.4: виджет — сообщение с подписью
            self._next_id += 1
            markup = (
                method.reply_markup
                if isinstance(method.reply_markup, InlineKeyboardMarkup)
                else None
            )
            chat = Chat(id=int(method.chat_id), type="private")
            message = Message(
                message_id=self._next_id, date=NOW, chat=chat, from_user=BOT_USER,
                caption=method.caption, reply_markup=markup,
            ).as_(bot)  # fmt: skip
            self.shown.append(message)
            return message
        if isinstance(method, SendMessage | SendPhoto | EditMessageText | EditMessageMedia):
            message = self._message(method).as_(bot)
            self.shown.append(message)
            return message
        return True  # answerCallbackQuery, deleteMessage, editMessageReplyMarkup …

    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes, None]:
        yield b"OggS-fake-voice"  # декодирование — в адаптере модели; заглушке байты не важны

    def _message(
        self, method: SendMessage | SendPhoto | EditMessageText | EditMessageMedia
    ) -> Message:
        if isinstance(method, SendMessage | SendPhoto):
            self._next_id += 1
            message_id = self._next_id
        else:
            assert isinstance(method.message_id, int)
            message_id = method.message_id
        assert isinstance(method.chat_id, int)
        photo = None
        if isinstance(method, SendPhoto | EditMessageMedia):
            photo = [PhotoSize(file_id=f"p{message_id}", file_unique_id="p", width=1, height=1)]
        text = method.text if isinstance(method, SendMessage | EditMessageText) else None
        caption = (
            method.caption if isinstance(method, SendPhoto) else None
        ) or (
            method.media.caption if isinstance(method, EditMessageMedia) else None
        )  # fmt: skip
        markup = (
            method.reply_markup if isinstance(method.reply_markup, InlineKeyboardMarkup) else None
        )
        return Message(
            message_id=message_id,
            date=NOW,
            chat=Chat(id=method.chat_id, type="private"),
            from_user=BOT_USER,
            text=text,
            caption=caption,
            photo=photo,
            reply_markup=markup,
        )

    # --- что увидел ученик ---
    def texts(self) -> list[str]:
        return [m.text or m.caption or "" for m in self.shown]

    def alerts(self) -> list[str]:
        return [str(c.text) for c in self.calls if isinstance(c, AnswerCallbackQuery) and c.text]


@dataclass
class Learner:
    """Ученик в чате: пишет, присылает голосовые, нажимает кнопки на последнем экране бота."""

    dp: Dispatcher
    bot: Bot
    tg: FakeTelegram
    user: User
    sent: list[Message] = field(default_factory=list)
    _update_id: int = 0

    async def _feed(self, **payload: Any) -> None:
        self._update_id += 1
        await self.dp.feed_update(self.bot, Update(update_id=self._update_id, **payload))

    def _incoming(self, **content: Any) -> Message:
        self._update_id += 1
        chat = Chat(id=self.user.id, type="private")
        return Message(
            message_id=self._update_id, date=NOW, chat=chat, from_user=self.user, **content
        )

    async def write(self, text: str) -> None:
        await self._feed(message=self._incoming(text=text))

    async def voice(self, duration: int = 2) -> None:
        voice = Voice(file_id="v", file_unique_id="v", duration=duration)
        await self._feed(message=self._incoming(voice=voice))

    def last_screen(self) -> Message:
        """Последнее сообщение бота с кнопками — на нём ученик и нажимает."""
        with_buttons = [m for m in self.tg.shown if m.reply_markup is not None]
        assert with_buttons, "у бота нет ни одного экрана с кнопками"
        return with_buttons[-1].as_(self.bot)

    def button(self, kind: type[CallbackData]) -> str:
        markup = self.last_screen().reply_markup
        assert markup is not None
        prefix = kind.__prefix__ + ":"
        for row in markup.inline_keyboard:
            for b in row:
                if b.callback_data and b.callback_data.startswith(prefix):
                    return b.callback_data
        raise AssertionError(f"на экране нет кнопки {kind.__name__}")

    async def press(self, data: CallbackData | str) -> None:
        packed = data if isinstance(data, str) else data.pack()
        query = CallbackQuery(
            id=str(self._update_id),
            from_user=self.user,
            chat_instance="ci",
            data=packed,
            message=self.last_screen(),
        )
        await self._feed(callback_query=query)


@pytest.fixture
async def bot_app(tmp_path: Path) -> AsyncIterator[tuple[Dispatcher, AsyncContainer]]:
    url = f"sqlite+aiosqlite:///{tmp_path / 'bot.sqlite3'}"
    engine = create_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(metadata.create_all)
        await conn.run_sync(create_views)
    await engine.dispose()
    settings = Settings(
        bot_token=SecretStr("1:test"),
        database_url=SecretStr(url),
        asr_backend="stub",
        audio_dir=tmp_path / "audio",
        reference_audio_dir=tmp_path / "reference",
        recitations_dir=tmp_path / "recitations",
        teacher_ids="",
    )
    container = create_container(settings)
    async with container() as request:  # как при старте бота (main.py)
        await (await request.get(PublishCurriculum)).execute()
    dp = Dispatcher()
    dp.include_router(router)
    setup_dishka(container=container, router=dp, auto_inject=True)
    await (
        dp.emit_startup()
    )  # dishka внедряет зависимости в обработчики на старте (как start_polling)
    try:
        yield dp, container
    finally:
        await dp.emit_shutdown()
        await container.close()
        dp.sub_routers.remove(router)  # роутер модульный: отцепить для следующего теста
        router._parent_router = None


@pytest.fixture
def learner_factory(
    bot_app: tuple[Dispatcher, AsyncContainer],
) -> Callable[[int], Learner]:
    dp, _ = bot_app

    def make(telegram_id: int) -> Learner:
        tg = FakeTelegram()
        bot = Bot("1:test", session=tg)
        user = User(id=telegram_id, is_bot=False, first_name="Ученик", language_code="ru")
        return Learner(dp, bot, tg, user)

    return make


def _first_practice_item(curriculum: Curriculum) -> str:
    return next(i.id for lesson in curriculum.lessons for i in lesson.items if i.is_practice)


async def test_new_learner_consents_reads_disputes_and_deletes_data(
    bot_app: tuple[Dispatcher, AsyncContainer],
    learner_factory: Callable[[int], Learner],
    curriculum: Curriculum,
) -> None:
    _, container = bot_app
    ali = learner_factory(5001)

    # 1. /start: приветствие и согласие — до любой записи голоса (FR-09)
    await ali.write("/start")
    assert ali.tg.texts()[:2] == [texts.WELCOME, texts.CONSENT_TEXT]

    # 2. Согласие → анкета один раз (FR-44, FR-65): шесть экранов, имя — «как в Telegram»
    await ali.press(Consent(granted=True))
    assert texts.CONSENT_SAVED_YES in ali.tg.alerts()
    assert ali.tg.texts()[-1] == texts.PROFILE_NAME
    await _answer_profile(ali)
    assert ali.button(PageOpen)  # новичок на главной: «Начать» → скан с. 10 (ADR-0089)

    # 3. Открыть строку для чтения и прочитать её голосовым
    await ali.press(GoItem(item_id=_first_practice_item(curriculum)))
    await ali.voice()
    shown = ali.tg.texts()
    assert any(t.startswith(texts.LISTENING.split("{")[0]) for t in shown)
    assert texts.VERDICT_EXCELLENT in shown[-1]  # заглушка «слышит» ровно эталон

    async with container() as request:
        learners = await request.get(LearnerRepository)
        attempts = await request.get(AttemptRepository)
        saved = await learners.get_by_telegram_id(5001)
        assert saved is not None and saved.research_consent
        assert await attempts.count(saved.id) == 1  # попытка в БД (FR-06)

    # 4. «Бот ошибся» → причина → спасибо (FR-23)
    await ali.press(ali.button(Dispute))
    await ali.press(ali.button(DisputeReason))
    assert ali.tg.texts()[-1] == texts.DISPUTE_THANKS

    # 5. Удалить все данные (FR-10)
    await ali.press(DeleteData(confirmed=True))
    assert ali.tg.texts()[-1] == texts.DELETE_DONE
    async with container() as request:
        assert await (await request.get(LearnerRepository)).get_by_telegram_id(5001) is None


async def test_too_short_voice_is_rejected_without_attempt(
    bot_app: tuple[Dispatcher, AsyncContainer],
    learner_factory: Callable[[int], Learner],
) -> None:
    _, container = bot_app
    ali = learner_factory(5002)
    await ali.write("/start")
    await ali.voice(duration=0)
    replies = [c for c in ali.tg.calls if isinstance(c, SendMessage)]
    assert replies[-1].text == texts.VOICE_TOO_SHORT
    async with container() as request:
        saved = await (await request.get(LearnerRepository)).get_by_telegram_id(5002)
        assert saved is not None
        assert await (await request.get(AttemptRepository)).count(saved.id) == 0


async def test_text_instead_of_voice_is_only_a_hint(
    learner_factory: Callable[[int], Learner],
) -> None:
    """Текст вместо голосового — одна подсказка; главная заново не присылается (FR-50)."""
    ali = learner_factory(5003)
    await ali.write("/start")
    await ali.press(Consent(granted=False))
    before = len(ali.tg.shown)
    await ali.write("салам")
    assert [m.text or m.caption for m in ali.tg.shown[before:]] == [texts.SEND_VOICE]


def _profile_screens() -> list[tuple[str, Profile]]:
    """Экран анкеты и ответ на него; функция, а не константа — модуль собирается и без кода."""
    return [
        (texts.PROFILE_NAME, Profile(q="name", v="tg")),
        (texts.PROFILE_AGE, Profile(q="age", v="25_34")),
        (texts.PROFILE_GENDER, Profile(q="gender", v="f")),
        (texts.PROFILE_NATIVE, Profile(q="native", v="kk")),
        (texts.PROFILE_READING, Profile(q="reading", v="none")),
        (texts.PROFILE_PRAYER, Profile(q="prayer", v="regular")),
    ]


def _callbacks(ali: Learner) -> list[str]:
    markup = ali.last_screen().reply_markup
    assert markup is not None
    return [b.callback_data for row in markup.inline_keyboard for b in row if b.callback_data]


async def _answer_profile(ali: Learner) -> None:
    """Проходит все шесть экранов кнопками; каждый экран — тот, что ждёт ученик."""
    for text, answer in _profile_screens():
        assert ali.tg.texts()[-1] == text
        await ali.press(answer)


async def _profile_of(container: AsyncContainer, telegram_id: int) -> Any:
    async with container() as request:
        learner = await (await request.get(LearnerRepository)).get_by_telegram_id(telegram_id)
        assert learner is not None
        return await (await request.get(LearnerProfileRepository)).get(learner.id)


async def test_questionnaire_goes_screen_by_screen_and_saves_answers(
    bot_app: tuple[Dispatcher, AsyncContainer], learner_factory: Callable[[int], Learner]
) -> None:
    _, container = bot_app
    ali = learner_factory(5101)
    await ali.write("/start")
    await ali.press(Consent(granted=True))
    await _answer_profile(ali)
    profile = await _profile_of(container, 5101)
    assert profile is not None
    assert profile.display_name == "Ученик"  # имя из Telegram — одним нажатием
    assert (profile.age_group, profile.gender) == ("25_34", "f")
    assert (profile.native_language, profile.arabic_reading, profile.prayer) == (
        "kk", "none", "regular",
    )  # fmt: skip


async def test_name_can_be_typed(
    bot_app: tuple[Dispatcher, AsyncContainer], learner_factory: Callable[[int], Learner]
) -> None:
    _, container = bot_app
    ali = learner_factory(5106)
    await ali.write("/start")
    await ali.press(Consent(granted=True))
    await ali.write("Айша")
    assert ali.tg.texts()[-1] == texts.PROFILE_AGE
    profile = await _profile_of(container, 5106)
    assert profile is not None and profile.display_name == "Айша"


async def test_bad_name_is_asked_again(learner_factory: Callable[[int], Learner]) -> None:
    ali = learner_factory(5107)
    await ali.write("/start")
    await ali.press(Consent(granted=True))
    await ali.write("я" * 41)
    assert texts.PROFILE_NAME_WRONG in ali.tg.texts()
    await ali.write("Айша")  # вопрос остался на месте: правильное имя принимается
    assert ali.tg.texts()[-1] == texts.PROFILE_AGE


async def test_text_outside_name_step_is_not_taken_as_name(
    bot_app: tuple[Dispatcher, AsyncContainer], learner_factory: Callable[[int], Learner]
) -> None:
    _, container = bot_app
    ali = learner_factory(5108)
    await ali.write("/start")
    await ali.press(Consent(granted=True))
    await ali.press(Profile(q="name", v="skip"))
    before = len(ali.tg.shown)
    await ali.write("салам")  # сейчас вопрос про возраст, а не про имя
    assert texts.SEND_VOICE in [m.text or m.caption for m in ali.tg.shown[before:]]
    profile = await _profile_of(container, 5108)
    assert profile is not None and profile.display_name is None


async def test_questionnaire_is_asked_only_once(
    learner_factory: Callable[[int], Learner],
) -> None:
    ali = learner_factory(5109)
    await ali.write("/start")
    await ali.press(Consent(granted=True))
    await _answer_profile(ali)
    asked = ali.tg.texts().count(texts.PROFILE_NAME)

    await ali.write("/start")  # вернулся — анкеты больше нет, сразу главный экран
    assert ali.tg.texts().count(texts.PROFILE_NAME) == asked == 1
    assert ali.button(PageOpen)  # ещё не читал — «Начать» ведёт на скан с. 10


async def test_unfinished_questionnaire_resumes_at_next_question(
    learner_factory: Callable[[int], Learner],
) -> None:
    ali = learner_factory(5102)
    await ali.write("/start")
    await ali.press(Consent(granted=True))
    await ali.press(Profile(q="name", v="tg"))
    await ali.press(Profile(q="age", v="18_24"))  # ушёл, не ответив на пол
    await ali.write("/start")
    assert ali.tg.texts()[-1] == texts.PROFILE_GENDER  # продолжает, а не начинает заново


async def test_minor_is_asked_the_same_and_voice_is_kept(
    bot_app: tuple[Dispatcher, AsyncContainer], learner_factory: Callable[[int], Learner]
) -> None:
    _, container = bot_app
    kid = learner_factory(5103)
    await kid.write("/start")
    await kid.press(Consent(granted=True))
    await kid.press(Profile(q="name", v="tg"))
    await kid.press(Profile(q="age", v="u18"))
    assert kid.tg.texts()[-1] == texts.PROFILE_GENDER  # решение автора: младшим — те же вопросы
    async with container() as request:
        learner = await (await request.get(LearnerRepository)).get_by_telegram_id(5103)
        assert learner is not None and learner.research_consent  # голос сохраняется (ADR-0081)


async def test_old_questionnaire_button_does_not_break(
    learner_factory: Callable[[int], Learner],
) -> None:
    ali = learner_factory(5110)
    await ali.write("/start")
    await ali.press(Consent(granted=True))
    await ali.press("pf:1:ru:")  # кнопка анкеты прошлой версии (adult/lang/read)
    assert texts.STALE_BUTTON in ali.tg.alerts()
    assert ali.tg.texts()[-1] == texts.PROFILE_NAME  # экран не сломан


async def test_declined_consent_skips_questionnaire(
    learner_factory: Callable[[int], Learner],
) -> None:
    ali = learner_factory(5104)
    await ali.write("/start")
    await ali.press(Consent(granted=False))
    assert texts.PROFILE_NAME not in ali.tg.texts()
    assert ali.button(PageOpen)  # «Начать» → скан с. 10 (ADR-0089)


# ---------- устаревшие и подделанные кнопки «Закрепления» (ревью пакета Б, круг 1) ----------
def _letter_item(curriculum: Curriculum) -> str:
    return next(
        i.id for lesson in curriculum.lessons for i in lesson.items if i.kind is ItemKind.LETTER
    )


async def _quiz_events(container: AsyncContainer) -> int:
    async with container() as request:
        session = await request.get(AsyncSession)
        rows = await session.execute(
            select(func.count()).where(interaction_events.c.event == "quiz_answered")
        )
        return int(rows.scalar_one())


async def test_old_quiz_button_gets_stale_alert(
    bot_app: tuple[Dispatcher, AsyncContainer], learner_factory: Callable[[int], Learner]
) -> None:
    """Кнопка ответа из сообщения до выкладки (без поля k) не молчит, а говорит «устарела»."""
    _, container = bot_app
    async with container() as request:
        item = _letter_item(await request.get(Curriculum))
    ali = learner_factory(5101)
    await ali.write("/start")
    await ali.press(Consent(granted=False))
    await ali.press(f"qa:{item}:0:5:1")
    assert texts.STALE_BUTTON in ali.tg.alerts()


@pytest.mark.parametrize(("answer", "picked"), [("0" * 32, 0), ("f" * 32, 1), ("zz", 0)])
async def test_forged_quiz_answer_is_rejected_and_not_logged(
    bot_app: tuple[Dispatcher, AsyncContainer],
    learner_factory: Callable[[int], Learner],
    answer: str,
    picked: int,
) -> None:
    """Чужой или выдуманный вопрос (ADR-0066: в кнопке — id строки ``quiz_answers``) —
    «устарела», в данные исследования не пишется."""
    _, container = bot_app
    ali = learner_factory(5102)
    await ali.write("/start")
    await ali.press(Consent(granted=False))
    await ali.press(QuizAnswer(a=answer, p=picked))
    assert texts.QUIZ_STALE in ali.tg.alerts()  # вопрос закрепления, не карточка урока
    assert await _quiz_events(container) == 0
