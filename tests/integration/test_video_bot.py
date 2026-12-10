"""FR-56 (ADR-0074): ролик «🎬 Как произносить» через настоящие обработчики aiogram.

Решения автора 2026-10-25: где для текста карточки есть ролик — только ролик: на карточке нет 🔊,
есть «🎬 Как произносить»; автозвук над карточкой (настройка 🔊, ADR-0061) заменяется автороликом,
голосовое не уходит; после попытки — ролик. Где ролика нет — всё как было (FR-20). Ролик уходит
``send_video`` (``supports_streaming``, размеры и длительность); второй раз — по ``file_id`` из
памяти ``Display`` (ключ ``video:<ключ ролика>``); устаревший ``file_id`` — загрузить файлом
заново. Авторолик — при каждом открытии карточки, как автозвук. Сбой отправки — карточка всё равно
показана, в лог — предупреждение, события нет. Каждый успешный показ — событие ``video_played``
{video, item_id | letter, from}.

Автор 2026-12-01: кнопок 🎬 и авторолика нет (в кадрах русская транскрипция); кнопка из старого
сообщения отвечает «устарела» и ничего не присылает.

Настоящие DI и SQLite; ролики — временная папка с фальшивым mp4 (``Settings.video_dir``),
распознавание — заглушка, «Как читается» — подменён (как в test_settings_bot.py).
"""

from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import (
    AnswerCallbackQuery,
    SendAudio,
    SendVideo,
    SendVoice,
    TelegramMethod,
)
from aiogram.types import Chat, Message, Video
from dishka import AsyncContainer
from dishka.integrations.aiogram import setup_dishka
from pydantic import SecretStr

from muallim.application.ports.recognition import Recognition
from muallim.application.use_cases.curriculum import PublishCurriculum
from muallim.bootstrap.config import PROJECT_ROOT, Settings
from muallim.bootstrap.di import create_container
from muallim.infrastructure.asr.reading import QuranReadingGuide
from muallim.infrastructure.asr.stub import StubRecognizer
from muallim.infrastructure.db.engine import create_engine
from muallim.infrastructure.db.tables import metadata
from muallim.infrastructure.db.views import create_views
from muallim.presentation.telegram import texts
from muallim.presentation.telegram.callbacks import GoItem, LettersSheet, Watch
from muallim.presentation.telegram.handlers import router
from tests.fakes import ScriptedReadingGuide
from tests.integration.test_bot_flow import BOT_USER, NOW, Learner
from tests.integration.test_settings_bot import (
    VoiceTelegram,
    _buttons,
    _events,
    _on_home,
    _set,
)

pytestmark = pytest.mark.integration

RA = "L004-02"  # رَ — эталон есть (файл учителя), ролик есть
RI = "L004-03"  # رِ — эталона нет, ролик есть
RA_LINE = "L004-06"  # رَرْ رِرْ رُرْ أَرْ إِرْ أُرْ — у строки ролика нет
MA = "L006-02"  # مَ — эталон есть, ролика нет
MIM = "L006"
SECONDS = 4.29
FAKE_MP4 = b"\x00\x00\x00\x18ftypmp42-fake"


class VideoTelegram(VoiceTelegram):
    """Ещё и ролики: ответ — сообщение с ``video.file_id``; ``fail_video`` — Telegram отказал."""

    fail_video = False
    stale_file_ids = False  # Telegram не узнаёт file_id (сменился бот, файл удалён)

    def __init__(self) -> None:
        super().__init__()
        self.video_ids: list[int] = []  # номера сообщений с роликом
        self.rejected: list[SendVideo] = []  # отклонённые отправки

    async def make_request(
        self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None
    ) -> Any:
        if isinstance(method, SendVideo):
            if self.stale_file_ids and isinstance(method.video, str):
                self.rejected.append(method)
                raise TelegramBadRequest(
                    method=method, message="Bad Request: wrong file identifier/HTTP URL specified"
                )
            if self.fail_video:
                self.rejected.append(method)
                raise TelegramBadRequest(method=method, message="Bad Request: file is too big")
            self.calls.append(method)
            self._next_id += 1
            self.video_ids.append(self._next_id)
            assert isinstance(method.chat_id, int)
            video = Video(
                file_id=f"vid{self._next_id}", file_unique_id="u", width=1280, height=720,
                duration=4,
            )  # fmt: skip
            return Message(
                message_id=self._next_id, date=NOW, chat=Chat(id=method.chat_id, type="private"),
                from_user=BOT_USER, video=video,
            ).as_(bot)  # fmt: skip
        return await super().make_request(bot, method, timeout)


def _video_dir(root: Path) -> Path:
    """Ролики слогов رَ, رِ и тройка буквы ر (тексты — curriculum/course.ru.yaml)."""
    root.mkdir()
    rows = []
    for text, letter, name in (
        ("رَ", "", "ra.mp4"),
        ("رِ", "", "ri.mp4"),
        ("رَ رِ رُ", "ر", "ra3.mp4"),
    ):
        (root / name).write_bytes(FAKE_MP4 + name.encode())
        rows.append(
            f"- text: {text}\n" + (f"  letter: {letter}\n" if letter else "")
            + f"  file: {name}\n  seconds: {SECONDS}\n  width: 1280\n  height: 720\n"
            "  status: ok\n  source: SRC-144\n  picture: SRC-148\n"
            "  origin: curriculum/audio/library/1e3d7cd47ac8f84d.ogg\n"
        )  # fmt: skip
    (root / "videos.yaml").write_text("".join(rows), encoding="utf-8")
    return root


@pytest.fixture
async def app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[Dispatcher, AsyncContainer]]:
    monkeypatch.setattr(
        QuranReadingGuide, "phonemes", lambda self, text: ScriptedReadingGuide().phonemes(text)
    )
    url = f"sqlite+aiosqlite:///{tmp_path / 'bot.sqlite3'}"
    engine = create_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(metadata.create_all)
        await conn.run_sync(create_views)
    await engine.dispose()
    reference = tmp_path / "reference"
    reference.mkdir()
    for item_id in (RA, MA):  # у обеих карточек есть звук «как правильно»
        (reference / f"{item_id}.ogg").write_bytes(b"OggS-teacher-reference")
    settings = Settings(
        bot_token=SecretStr("1:test"), database_url=SecretStr(url), asr_backend="stub",
        audio_dir=tmp_path / "audio", reference_audio_dir=reference,
        recitations_dir=tmp_path / "recitations", video_dir=_video_dir(tmp_path / "video"),
        log_file=None,
    )  # fmt: skip
    container = create_container(settings)
    async with container() as request:
        await (await request.get(PublishCurriculum)).execute()
    dp = Dispatcher()
    dp.include_router(router)
    setup_dishka(container=container, router=dp, auto_inject=True)
    await dp.emit_startup()
    try:
        yield dp, container
    finally:
        await dp.emit_shutdown()
        await container.close()
        dp.sub_routers.remove(router)
        router._parent_router = None


@pytest.fixture(autouse=True)
def _videos_in_fake_telegram(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ученики из test_settings_bot (``_on_home``) получают Telegram, который принимает ролики."""
    import tests.integration.test_settings_bot as settings_bot  # noqa: PLC0415

    monkeypatch.setattr(settings_bot, "VoiceTelegram", VideoTelegram)


@pytest.fixture
def key(tmp_path: Path) -> Callable[[str], str]:
    """Ключ ролика по тексту — как его выдаёт библиотека роликов бота."""
    from muallim.infrastructure.video.library import VideoLibrary  # noqa: PLC0415

    library = VideoLibrary.load(tmp_path / "video")

    def of(text: str) -> str:
        found = library.for_text(text)
        assert found is not None, text
        return found

    return of


def _videos(person: Learner) -> list[SendVideo]:
    return [c for c in person.tg.calls if isinstance(c, SendVideo)]


def _sounds(person: Learner) -> list[TelegramMethod[Any]]:
    return [c for c in person.tg.calls if isinstance(c, SendVoice | SendAudio)]


def _labels(person: Learner) -> list[str]:
    return [t for t, _ in _buttons(person)]


def test_videos_are_read_from_curriculum_video_by_default() -> None:
    assert Settings.model_fields["video_dir"].default == PROJECT_ROOT / "curriculum" / "video"


# ---------- карточка ----------
async def test_card_with_video_has_no_video_button(
    app: tuple[Dispatcher, AsyncContainer],
) -> None:
    """Автор 2026-12-01: роликов «Как произносить» нет (в кадрах русская транскрипция). Ссылки на
    видеоуроки — только в «Подробнее» (ADR-0098)."""
    dp, _ = app
    ali = await _on_home(dp)
    await ali.press(GoItem(item_id=RA))
    assert not [t for t in _labels(ali) if "🎬" in t]  # ролики — только в «Подробнее» (ADR-0098)
    assert texts.LISTEN_BUTTON in _labels(ali)  # запись учителя в этой проверке есть


async def test_auto_reference_on_card_with_video_sends_sound_not_video(
    app: tuple[Dispatcher, AsyncContainer],
) -> None:
    """Авторолика над карточкой нет; автозвука тоже (ADR-0084: «Автозвук» всегда выключен)."""
    dp, container = app
    ali = await _on_home(dp)
    await _set(container, ali.user.id, auto_reference=True)
    await ali.press(GoItem(item_id=RA))
    assert _videos(ali) == []
    assert _sounds(ali) == []
    assert await _events(container, "video_played") == []


def _old_button(key: str, source: str = "card") -> Watch:
    """Кнопка 🎬 из сообщения, отправленного до решения 2026-12-01."""
    return Watch(v=key, src=source, item_id=RA)


async def test_old_video_button_sends_nothing_and_says_stale(
    app: tuple[Dispatcher, AsyncContainer],
    key: Callable[[str], str],
) -> None:
    """Кнопка 🎬 из старого сообщения: ролик с русской транскрипцией не приходит (2026-12-01)."""
    dp, container = app
    ali = await _on_home(dp)
    await ali.press(GoItem(item_id=RA))
    await ali.press(_old_button(key("رَ")))
    assert _videos(ali) == []
    assert await _events(container, "video_played") == []
    answers = [c for c in ali.tg.calls if isinstance(c, AnswerCallbackQuery)]
    assert answers[-1].show_alert is True
    assert answers[-1].text == texts.STALE_BUTTON


async def test_auto_off_sends_no_video(app: tuple[Dispatcher, AsyncContainer]) -> None:
    dp, container = app
    ali = await _on_home(dp)
    await ali.press(GoItem(item_id=RA))
    assert _videos(ali) == [] and _sounds(ali) == []
    assert await _events(container, "video_played") == []


# ---------- после попытки ----------
async def test_result_after_attempt_has_no_video_button(
    app: tuple[Dispatcher, AsyncContainer],
) -> None:
    dp, container = app
    ali = await _on_home(dp)
    await ali.press(GoItem(item_id=RA))
    await ali.voice()
    assert not [t for t in _labels(ali) if "🎬" in t], _buttons(ali)
    assert _videos(ali) == []
    assert await _events(container, "video_played") == []


# ---------- шпаргалка ----------
async def test_sheet_has_no_video_buttons(app: tuple[Dispatcher, AsyncContainer]) -> None:
    """Решение автора 2026-10-25 (уточнение): в шпаргалке роликов нет."""
    dp, _ = app
    ali = await _on_home(dp)
    await ali.press(LettersSheet(lesson_id=MIM))
    assert not [t for t, _ in _buttons(ali) if "🎬" in t], _buttons(ali)


# ---------- устаревшая кнопка ----------
async def test_button_of_removed_video_sends_nothing_and_logs_nothing(
    app: tuple[Dispatcher, AsyncContainer],
) -> None:
    """Ролика с таким ключом больше нет (``bad`` после перезапуска): «кнопка устарела»."""
    dp, container = app
    ali = await _on_home(dp)
    await ali.press(GoItem(item_id=RA))
    await ali.press(_old_button("0" * 16))
    assert _videos(ali) == []
    assert await _events(container, "video_played") == []
    answers = [c for c in ali.tg.calls if isinstance(c, AnswerCallbackQuery)]
    assert answers[-1].show_alert is True
    assert answers[-1].text == texts.STALE_BUTTON


# ---------- разбор ошибки (FR-54) ----------
async def test_breakdown_of_line_has_no_video_button(
    app: tuple[Dispatcher, AsyncContainer], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ошибка ر → ل в строке книги: в разборе 🎬 нет — ролики только на карточках алфавита."""
    heard = "رَرْ لِرْ رُرْ أَرْ إِرْ أُرْ"

    async def recognize(self: StubRecognizer, audio: bytes, text: str) -> Recognition:
        return Recognition(
            heard=heard, references=(("waqf", text),), model_version="stub", audio_duration_ms=0
        )

    monkeypatch.setattr(StubRecognizer, "recognize", recognize)
    dp, _ = app
    ali = await _on_home(dp)
    await ali.press(GoItem(item_id=RA_LINE))
    await ali.voice()
    assert not [t for t, _ in _buttons(ali) if "🎬" in t], _buttons(ali)
