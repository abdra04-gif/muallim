"""Хранилище аудиозаписей и роликов."""

from dataclasses import dataclass
from typing import Protocol

from muallim.domain.split import Part


class AudioStore(Protocol):
    async def save(self, audio: bytes, part: Part = Part.TRAIN) -> str:
        """Сохраняет запись и возвращает её SHA-256 (адресация по содержимому).

        ``part`` — учёба или тест (TD-FN-174): тестовые записи лежат в закрытой части."""

    async def delete(self, sha256: str) -> None:
        """Удаляет запись из любой части (удаление данных ученика)."""

    async def read(self, sha256: str) -> bytes | None:
        """Запись по SHA-256 из любой части (для разметчика); None — файла нет."""


class SplitSalt(Protocol):
    """Соль деления на учёбу и тест (TD-FN-174): создаётся один раз, лежит в закрытой части."""

    def get(self) -> bytes: ...

    def fingerprint(self) -> str:
        """SHA-256 соли — в журнал исследования до первого обучения (предрегистрация 0.7)."""


class ReferenceAudioLibrary(Protocol):
    """Эталонные записи «как правильно» по id карточки (ADR-0018)."""

    def has(self, item_id: str) -> bool: ...

    async def get(self, item_id: str) -> bytes | None: ...

    async def save(self, item_id: str, audio: bytes) -> None:
        """Записать эталон (режим учителя). ValueError — недопустимый id."""


@dataclass(frozen=True, slots=True)
class Video:
    """Ролик «🎬 Как произносить» (FR-56, ADR-0074): mp4 и то, что Telegram просит указать."""

    key: str
    data: bytes
    seconds: float
    width: int
    height: int


class ArticulationVideoLibrary(Protocol):
    """Ролики артикуляции по тексту карточки и по букве (ролик-тройка), ADR-0074."""

    def for_text(self, text: str) -> str | None:
        """Ключ ролика для текста карточки; None — ролика нет."""

    def for_letter(self, letter: str) -> str | None:
        """Ключ ролика-тройки буквы; None — нет.

        В разборе и шпаргалке пока не используется (ADR-0074)."""

    async def get(self, key: str) -> Video | None:
        """Ролик по ключу; None — ключ неизвестен (ролик убран или отклонён)."""


class LessonLinks(Protocol):
    """Ссылки на видеоурок (ADR-0082): по уроку, иначе общая; нет годной ссылки — None."""

    def for_lesson(self, lesson_id: str) -> str | None: ...

    def extras(self, lesson_id: str) -> tuple[tuple[str, str], ...]:
        """Ещё ролики урока: ``(подпись кнопки, ссылка)``; пусто, если их нет (ADR-0098)."""


class BookPages(Protocol):
    """Картинки страниц книги SRC-040 (автор 2026-11-08: «📄 Страница книги» в «Подробнее»)."""

    def has(self, page: int) -> bool:
        """Есть ли картинка страницы ``page`` (нумерация книги)."""

    async def get(self, page: int) -> bytes | None:
        """JPEG страницы; None — нет файла."""
