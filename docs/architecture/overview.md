# Архитектура

## 1. Контекст
![Контекст](diagrams/01-context.svg)

Ученик общается с ботом в Telegram. Бот берёт уроки из `curriculum/*.yaml`, проверяет голос
моделью MostafaMaroof способом «варианты карточки» (ADR-0088; Muaalem выключена настройкой `checker`,
код остаётся), сохраняет результаты в PostgreSQL. Исследователь работает с данными через
CLI `muallim-research`, разметчик получает CSV-очереди.

## 2. Слои
![Слои](diagrams/02-layers.svg)

| Слой | Папка | Главные файлы |
|---|---|---|
| domain | `src/muallim/domain/` | `assessment.py` (сравнение фонем, типы ошибок), `policy.py` (пороги), `curriculum.py`, `learner.py`, `attempt.py`, `phonetics.py`, `arabic.py` (строка на буквы и слова, сопоставление с эталоном — FR-54, ADR-0070) |
| application | `src/muallim/application/` | `use_cases/*.py` (сценарии), `ports/*.py` (протоколы; `LessonLinks` — ссылки на видеоурок, ADR-0082; `BookPages` — картинки страниц книги, ADR-0084), `feedback.py` (полный текст каждой ошибки для БД), `breakdown.py` (разбор попытки группами для экрана — FR-54, ADR-0070), `transcription.py` |
| infrastructure | `src/muallim/infrastructure/` | `db/` (таблицы, репозитории), `asr/` (MostafaMaroof `maroof.py` — порты `CardListener` и `SuraListener`; границы аятов суры — `align.py` (CTC-выравнивание); общий фонетизатор `phonetizer.py`, перевод в звуки модели `maroof_script.py`, CTC `ctc.py`; Muaalem — выключена; заглушки `stub.py`), `audio/` (ffmpeg, файлы), `curriculum/` (YAML; `lesson_links.py` — читает `curriculum/lesson_links.yaml`, провайдер в `bootstrap/di.py`), `erasures.py` (журнал удалений, ADR-0054) |
| presentation | `src/muallim/presentation/telegram/` | `handlers/` (по темам: команды, навигация, данные, эталон и жалоба, голосовое), `annotation.py`, `errors.py` (перехват сбоев), `display.py` (показ экранов; что на экране — в БД, сценарий `use_cases/screen.py`, ADR-0061; начало занятия убрано ADR-0089), `keyboards.py`, `views.py`, `texts.py`, `learner.py`, `widgets.py` и `assets/widgets/`, `handlers/home_widget.py` (главная виджетом, ADR-0091) |
| research | `src/muallim/research/` | `reports.py`, `annotation.py`, `dataset.py`, `integrity.py` (сверка БД и файлов), `erasures.py` (повтор журнала удалений) |
| bootstrap | `src/muallim/bootstrap/` | `config.py`, `di.py` (вся «склейка»), `main.py`, `research_cli.py`, `widget_answers.py` (ответы на нажатия в виджете), `console.py` (проверка в терминале `muallim --test`, ADR-0045) |

Правила проверяются автоматически (ADR-0002): `uv run lint-imports`.

### 2.1. Смысловые области
![Контексты](diagrams/07-contexts.svg)

Слои отвечают на вопрос «кто от кого зависит», а области — «о чём этот код» (bounded contexts, DDD).
Одно и то же в разных областях называется по-разному: строка книги в **Обучении** становится эталоном
в **Оценке** и попыткой в **Исследовании**. Поэтому, например, `domain/assessment.py` ничего не знает
об уроках, а отчёты ничего не знают о Telegram.

| Область | За что отвечает | Чего не делает |
|---|---|---|
| Обучение по книге | порядок книги, строки, правила, прогресс, закрепление | не оценивает чтение |
| Эталоны | образец «как правильно»: запись учителя главнее готовых записей (ар-Раи) и аятов (аль-Афаси) | не хранит голос учеников |
| Оценка чтения | фонемы → ошибки → вердикт → объяснение по-русски | не знает, кто ученик и что он согласился |
| Ученик и согласие | псевдоним, согласие, удаление; Telegram ID — только здесь | не хранит результатов |
| Исследование | попытка с полным следом решения, жалобы, разметка, отчёты, датасет | не показывает ничего ученику |

Термины областей — `docs/glossary.md`. Как области появлялись — `design-iterations.md`.

## 3. Обработка голосового
![Голосовое](diagrams/03-voice-sequence.svg)

## 4. Данные
![ER](diagrams/04-er.svg) — подробно: `docs/data/data-dictionary.md`.

## 5. Как добавить…
| Что | Куда | Пример |
|---|---|---|
| новое правило оценки | `domain/assessment.py` + тест в `tests/unit/test_assessment.py` | новый `ErrorKind` |
| новый сценарий | `application/use_cases/` → зарегистрировать в `bootstrap/di.py` → обработчик | интервальное повторение |
| новую модель | для карточек — класс с `listen` (порт `CardListener`: баллы вариантов, решение — `domain/card_check.py`, ADR-0088); для прежней проверки — `recognize`/`recognize_sura` (`PronunciationRecognizer`, `SuraRecognizer`, ADR-0076 п. 10); всё в `infrastructure/asr/` → выбор в `di.py` (`checker`) | дообученная MostafaMaroof — новая ревизия `MODEL_REVISION` |
| новый мессенджер / веб | новая папка в `presentation/` | `presentation/web/` |
| поле в БД | `infrastructure/db/tables.py` → `make migration m="..."` → `docs/data/data-dictionary.md` | |
| отчёт | `analytics/sql/NN_название.sql` | |
| урок | `curriculum/course.ru.yaml` (только человек) | урок «Суры» → `make syllables`, проверить картинки, поставить `status` (ADR-0077) |
| язык объяснений | `curriculum/lexicon.<код>.yaml` + `feedback.<код>.yaml`, `enabled: true` | узбекский |
| эталонную запись | `curriculum/audio/<id>.ogg` + строка в `SOURCES.md` | `L02-01.ogg` |

Проверка на практике (пробная замена модели, слабые места): `change-scenarios.md`.

## 6. Технологии
| Что | Чем | Почему |
|---|---|---|
| Язык | Python 3.12 | экосистема ML и aiogram |
| Telegram | aiogram 3 | асинхронный, типизированный |
| DI | dishka | области видимости APP/REQUEST, интеграция с aiogram (SRC-008) |
| БД | PostgreSQL 16 + SQLAlchemy 2 Core + Alembic | ADR-0004 |
| Распознавание | MostafaMaroof (wav2vec2, transformers) — по умолчанию; quran-muaalem — выключена (`checker=muaalem` — откат) | SRC-169, SRC-002, ADR-0088 |
| Пакеты | uv | быстрый, lock-файл |
| Качество | pytest, ruff, mypy --strict, import-linter, pip-audit, gitleaks | NFR-MNT-*, NFR-SEC-* |

Схемы: исходники `diagrams/*.mmd`, картинки `*.svg`/`*.png` — `make diagrams`.
