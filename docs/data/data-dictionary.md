# Словарь данных

Описание каждой таблицы и поля. Источник истины — `src/muallim/infrastructure/db/tables.py`;
при изменении схемы обновляется и этот файл (проверяет агент architecture-guardian), и создаётся
миграция. Схема связей: ![ER](../architecture/diagrams/04-er.svg)

**Категории данных:** 🔴 персональные · 🟡 псевдонимизированные · 🟢 не персональные.

## `learners` — ученики
| Поле | Тип | Описание | Кат. |
|---|---|---|---|
| `id` | UUID, PK | внутренний постоянный идентификатор | 🟡 |
| `telegram_user_id` | bigint, уникальный | Telegram ID; **не выгружается** в исследовательские данные | 🔴 |
| `pseudonym` | varchar(16), уникальный | `L-` + 8 hex-символов из `id`; единственный идентификатор в отчётах и датасете | 🟡 |
| `language` | varchar(8) | язык Telegram-клиента (для будущей локализации) | 🟢 |
| `current_item_id` | varchar(32) | открытая карточка, например `L18-01` (id из `curriculum/course.ru.yaml`) | 🟢 |
| `research_consent` | bool | текущее согласие на хранение записей (история — в `consents`) | 🟢 |
| `blocked_bot` | bool | ученик заблокировал бота (зарезервировано) | 🟢 |
| `feedback_language` | varchar(8), null | язык объяснений (ADR-0017); пока только русский — команда /language скрыта (ADR-0022), значение не меняется | 🟢 |
| `created_at` | timestamptz (UTC) | дата регистрации | 🟢 |

## `learner_profiles` — анкета ученика (FR-44, FR-65, ADR-0038, ADR-0081)
**С 2026-12-01 не пополняется (ADR-0094).** Одна строка на ученика (миграции 0004, 0013). Заполнялась по одному ответу после согласия на
исследование; ответ не перезаписывается; пропущенный вопрос запоминается и не задаётся снова.
Удаляется вместе с учеником (CASCADE). Только кнопки (имя — в `learner_names`). Имени здесь нет.
| Поле | Тип | Описание | Кат. |
|---|---|---|---|
| `learner_id` | UUID, PK → learners, CASCADE | чья анкета | 🟡 |
| `age_group` | varchar(8), null | `u18` / `18_24` / `25_34` / `35_44` / `45_54` / `55_plus`; null — не отвечал; у прежних «нет 18» — `u18` | 🔴 |
| `gender` | varchar(1), null | `m` / `f` | 🔴 |
| `native_language` | varchar(8), null | `ru` / `kk` / `tt` / `other` | 🔴 |
| `arabic_reading` | varchar(16), null | `none` / `some_letters` / `slow_syllables` / `fluent` — как читает по-арабски | 🟡 |
| `prayer` | varchar(16), null | `no` / `sometimes` / `regular` — совершает ли намаз | 🔴 |
| `skipped` | JSON, список | вопросы, на которых нажали «Пропустить» (`name`, `age`, …) | 🟢 |
| `questionnaire_version` | varchar(16) | версия вопросов (`QUESTIONNAIRE_VERSION`) | 🟢 |
| `answered_at` | timestamptz (UTC) | последний ответ | 🟢 |

## `learner_names` — имя из анкеты (FR-65, ADR-0081)
**С 2026-12-01 не пополняется (ADR-0094).** Одна строка на ученика, только если назвал имя. **Прямое ПДн**: в `v_*`, отчёты и выгрузки не входит,
роль `muallim_reader` её не читает (`scripts/db/roles.sql`); исследователь находит ученика по
номеру `L-…` командой `muallim-research learner`. Удаляется вместе с учеником (CASCADE).
| Поле | Тип | Описание | Кат. |
|---|---|---|---|
| `learner_id` | UUID, PK → learners, CASCADE | чьё имя | 🟡 |
| `display_name` | varchar(40) | «как обращаться»: из Telegram одной кнопкой или написал сам | 🔴 |

## `learner_settings` — настройки ученика и состояние экрана (FR-51, TD-FN-90, ADR-0061)
Одна строка на ученика (миграция 0008); нет строки — умолчания, как бот работал до настроек.
Удаляется вместе с учеником (CASCADE). Telegram ID нет — роль просмотра видит таблицу целиком.
Данные работы сервиса, не исследования: согласие на исследование не нужно. Даты — **местные**
(по `utc_offset_min`), время — минуты местных суток. Экрана настроек и рассылки напоминаний пока
нет — поля выбора хранятся с умолчаниями.
| Поле | Тип | Описание | Кат. |
|---|---|---|---|
| `learner_id` | UUID, PK → learners, CASCADE | чьи настройки | 🟡 |
| `how_to_read` | varchar(16), CHECK, по умолч. `spoiler` | не используется с 2026-12-01 (ADR-0096: настройки «Как читается» и подписей нет); раньше `spoiler` / `shown` / `hidden` (ADR-0029); удалить колонку — миграцией, решение человека | 🟢 |
| `auto_reference` | bool, по умолч. false | присылать эталон голосовым перед карточкой (В5) | 🟢 |
| `daily_opening` | bool, по умолч. true | не используется с ADR-0089 (начало занятия убрано); колонку удалить отдельной миграцией, TD-FN-173 | 🟢 |
| `large_font` | bool, по умолч. false | крупный шрифт картинок (ADR-0059) | 🟢 |
| `research_block` | bool, по умолч. false | не используется с ADR-0082: ничего не включает (блок видят только учитель и разметчик); колонку удалить отдельной миграцией | 🟢 |
| `reminder_minute` | smallint, null, CHECK 0…1439 | минута местных суток для напоминания; null — выключено | 🟢 |
| `utc_offset_min` | smallint, CHECK −720…840, по умолч. 180 | смещение от UTC в минутах по ответу «который у тебя час?»; до ответа — UTC+3 (В3). Не город и не геопозиция | 🟡; 180 у ученика, который не отвечал, — умолчание, а не его часовой пояс. Не выгружается в датасет и отчёты (ADR-0061) |
| `screen_item_id` | varchar(32), null | карточка на экране; `sura:N:text\|look\|memory` — сура целиком (по тексту / наизусть, текст ещё виден / наизусть после «Готов», ADR-0076 п. 9); null — меню (голосовое не оценивается, FR-50) | 🟢 |
| `screen_opening` | bool, по умолч. false | не используется с ADR-0089; удалить миграцией, TD-FN-173 | 🟢 |
| `opening_resume_item` | varchar(32), null | не используется с ADR-0089; удалить миграцией, TD-FN-173 | 🟢 |
| `opening_day` | date, null | не используется с ADR-0089; удалить миграцией, TD-FN-173 | 🟢 |
| `opening_skipped_on` | date, null | не используется с ADR-0089; удалить миграцией, TD-FN-173 | 🟢 |
| `reminder_sent_on` | date, null | местная дата последнего напоминания (не больше одного в день) | 🟢 |
| `updated_at` | timestamptz (UTC) | последнее сохранение | 🟢 |

## `consents` — журнал согласий
Каждое «да»/«нет» — новая строка; ничего не перезаписывается.
| Поле | Тип | Описание |
|---|---|---|
| `id` | int, PK | |
| `learner_id` | UUID → learners, CASCADE | |
| `kind` | varchar(32) | сейчас только `research_audio` |
| `granted` | bool | дал / отозвал |
| `text_version` | varchar(32) | версия текста согласия (`CONSENT_TEXT_VERSION`) |
| `at` | timestamptz | когда |

## `attempts` — попытки чтения (основная единица данных)
| Поле | Тип | Описание |
|---|---|---|
| `id` | UUID, PK | |
| `learner_id` | UUID → learners, CASCADE | |
| `item_id` | varchar(32) | карточка из `curriculum/course.ru.yaml` |
| `curriculum_version` | varchar(32) | `version` из YAML на момент попытки |
| `model_version` | varchar(128) | пакет модели, версия, короткая ревизия модели на Hugging Face (`@01a1ef9`, с 2026-10-31, TD-FN-121) и параметры чтения; `stub` — заглушка, исключается из отчётов |
| `reference_phonemes` | text | эталон, по которому оценено (лучший из вакф/васл); у карточек с 2026-12-01 при неверных слогах — слитное чтение |
| `heard_phonemes` | text | что распознала модель; у карточек MostafaMaroof — победивший вариант, с 2026-12-01 при неверных слогах — строка, собранная из вариантов по слогам (не выход модели целиком) |
| `score` | smallint 0–100 | сходство последовательностей фонем (`difflib.SequenceMatcher.ratio`) |
| `verdict` | varchar(16) | `excellent` / `passed` / `failed` / `again` — «прочитай ещё раз»: с 2026-12-01 у карточек только пустая запись или короче чтения, раньше — и сомнение модели; с той же даты зачёт по доле верных слогов (ADR-0095), уровни слогов — `model_output.syllables` (`text`, `level` ok / doubt / error, `heard`) (миграция 0015, FR-70; пороги — `domain/policy.py`) |
| `audio_sha256` | varchar(64), null | хеш записи; `null` — согласия не было |
| `audio_duration_ms` | int, null | длительность записи |
| `processing_ms` | int | время распознавания и оценки (NFR-PERF-01) |
| `created_at` | timestamptz | |
| `reference_variant` | varchar(16), null | по какому эталону оценено: `wasl` / `waqf` (ADR-0019) |
| `candidates` | JSON, null | все эталоны: `[{"variant", "reference", "score"}]` |
| `model_output` | JSON, null | сырые данные модели сверх строки фонем (для отладки и дообучения): `phonemes` — строка; `phonemes_full` — `{"text", "probs": [числа], "ids": [числа]}`, уверенность по каждой фонеме; `sifat_full` — список `{"phonemes_group", <признак>: {"text", "prob", "idx"} \| null}`. У попыток до 2026-10-23 `phonemes_full`/`sifat_full` — строка `repr()` с `tensor(…)` (TD-FN-99); у `tikraar` модель отдаёт `prob = 2.0` — не вероятность |
| `policy` | JSON, null | пороги на момент решения: `{"pass_threshold", "excellent_threshold"}` |
| `app_version` | varchar(64), null | версия кода: `0.2.0+a1b2c3d[-dirty]` |
| `feedback_language` | varchar(8), null | на каком языке показано объяснение |
| `split` | varchar(8), по умолч. `train` | учёба или тест: `train` / `test`, по хешу номера попытки с солью (≈ 30 % — тест; TD-FN-174, ADR-0090, предрегистрация 0.7, миграция 0017). Голос тестовой попытки — в закрытой части, агенту не виден. Старые строки — `train`, пока их не разложит команда шага 3 |

Поля следа решения пусты у попыток до миграции 0002.

## `curriculum_items` — снимок учебной программы (ADR-0023)
Пишется ботом при старте: одна строка на карточку каждой версии программы. Нужен, чтобы любую
попытку связать со страницей и строкой книги и с тем текстом, который видел ученик, даже после
правок `course.ru.yaml`. Если контент изменён без новой `version`, бот не запустится.

| Поле | Тип | Описание | Кат. |
|---|---|---|---|
| `curriculum_version` | varchar(32), PK | версия программы (= `attempts.curriculum_version`) | 🟢 |
| `item_id` | varchar(32), PK | id карточки (= `attempts.item_id`) | 🟢 |
| `lesson_id` | varchar(16) | урок, `L18` | 🟢 |
| `lesson_number` | smallint | номер урока по порядку книги | 🟢 |
| `lesson_title` | varchar(128) | название урока, как в меню бота | 🟢 |
| `position` | smallint | номер карточки в уроке, с 1 | 🟢 |
| `kind` | varchar(16) | `letter` / `line` / `word` | 🟢 |
| `text` | text | арабский текст карточки | 🟢 |
| `note` | text | пометка книги, например «Обратите внимание: пары похожих слов» | 🟢 |
| `source_id` | varchar(16), null | источник, `SRC-040` | 🟢 |
| `page` | smallint, null | страница книги | 🟢 |
| `line` | smallint, null | строка на странице (`book/README.md`) | 🟢 |
| `verified` | boolean | сверено человеком с книгой | 🟢 |
| `published_at` | timestamptz | когда версия впервые записана в БД | 🟢 |

## Представления (views) для просмотра — `src/muallim/infrastructure/db/views.py`
Только чтение. Telegram ID в них нет — только псевдоним. Открывать в DBeaver, VS Code (расширение PostgreSQL), psql или `notebooks/db.py` (`docs/data/browsing.md`, `docs/data/sql-guide.md`). Здесь — главные поля; все колонки — в `views.py`.

| Представление | Строка = | Главные поля |
|---|---|---|
| `v_attempts` | попытка | `pseudonym`, `item_id`, `lesson_id`, `page`, `line`, `item_text`, `item_note`, `score`, `verdict`, `errors`, `disputed`, `annotations`, `audio_sha256`, `model_version` |
| `v_learner_cohorts` | ученик (FR-65) | `pseudonym`, `research_consent`, `age_group`, `gender`, `native_language`, `arabic_reading`, `prayer`, `attempts`, `errors`, `avg_score`, `first_attempt_at`, `last_attempt_at` (настоящая модель, без заглушки; имени и Telegram ID нет) |
| `v_errors` | найденная ошибка | `pseudonym`, `item_id`, `page`, `line`, `item_text`, `kind`, `expected`, `heard`, `position`, `syllable`, `message`, `score`, `label` (последняя метка попытки, не этой ошибки; ADR-0055), `disputed`, `audio_sha256` |

## `detected_errors` — ошибки, найденные системой
У карточек с 2026-12-01 (ADR-0095) ошибка не шире своего слога, и сюда входят и **сомнения** модели:
уровень слога — в `attempts.model_output.syllables.level`.
| Поле | Тип | Описание |
|---|---|---|
| `id` | int, PK | |
| `attempt_id` | UUID → attempts, CASCADE | |
| `ordinal` | smallint | порядок в ответе ученику |
| `kind` | varchar(32) | тип из `domain.assessment.ErrorKind`: `letter_substitution`, `vowel_substitution`, `sound_substitution`, `fragment_substitution`, `madd_too_short`, `vowel_missing`, `shadda_missing`, `sound_missing`, `madd_too_long`, `extra_sound` |
| `position` | smallint | индекс в `reference_phonemes` |
| `syllable` | smallint, null | номер слога; `null` для односложных карточек |
| `expected` / `heard` | varchar(16) | что должно было прозвучать / что прозвучало |
| `message` | text | полное объяснение каждой ошибки (`feedback.<язык>.yaml`); ученику с FR-54 не показывается — на экране разбор группами (ADR-0070), у карточек с 2026-12-01 — строки о слогах (ADR-0095) |

## `annotations` — разметка человеком
| Поле | Тип | Описание |
|---|---|---|
| `id` | int, PK | |
| `attempt_id` | UUID → attempts, CASCADE | |
| `annotator` | varchar(64) | **код** разметчика (A1, T2), не имя; латиница, цифры, `-`, `_` |
| `label` | varchar(32) | с 2.0: `agree` (бот услышал верно), `fix` (исправлено), `audio_unusable`, `off_task`; метки 1.0 (`correct`, `false_alarm`, …) в метрики не входят |
| `corrected_phonemes` | text, null | что прозвучало на самом деле (Quran Phonetic Script): при `agree` — то, что услышал бот, при `fix` — исправленное; `null` — `audio_unusable` / `off_task` |
| `comment` | text | свободный текст разметчика: столбец пакета Excel или «Комментарий» в Telegram (FR-62) — уходит со следующим ответом на запись; пусто — не писал |
| `guide_version` | varchar(16) | версия руководства по разметке |
| `created_at` | timestamptz | |
| `source` | varchar(16), null | откуда метка: `excel` (пакет `tasks.csv`) или `telegram` (кнопки в боте, FR-17); `null` — метки до миграции 0005 (все из Excel) |
| `seconds_spent` | int, null | секунд от показа записи до ответа — только Telegram; при исправлении фонем — до отправки исправления |
| `self_corrected` | boolean, null | ученик ошибся и сам перечитал верно — отдельная категория (руководство 2.1, ADR-0043); только при `agree`/`fix`; `null` — метки до миграции 0006 (не спрашивали) |
| `entry` | varchar(16), null | как введено «что прозвучало» (FR-62, ADR-0079): `cells` — клетками в Telegram (отметки — в `annotation_marks`), `phonemes` — фонемами (пакет Excel, «Фонемы вручную»); `null` — метки до миграции 0011, «Плохая запись», «Читал не то» |
| `phonemes_source` | varchar(16), null | откуда строка `corrected_phonemes` (FR-63, ADR-0080, миграция 0012): `typed` — введена (Excel `fix`, «Фонемы вручную»); `marks` — собрана из отметок; `confirmed` — «Бот прав» (Excel `agree`) — подсказана ботом; `reference` — «Чисто»; `null` — метки до 0012 или строки нет. Для обучения надёжнее `typed` и `marks` |

При `entry = 'cells'` `label` считается сам: `agree` — чтение по учителю совпало с тем, что услышал
бот; `corrected_phonemes` у `fix` бывает `null`, если отметки не сводятся к фонемам (огласовка,
мадд, таджвид и т. п., ADR-0079).

Строки не изменяются и не удаляются при исправлении: исправленная метка — новая строка, в
метриках и датасете берётся **последняя метка каждого разметчика** на попытку (история
сохраняется). Удаляются вместе с попыткой (CASCADE) и при отзыве согласия на запись голоса.

## `annotation_marks` — отметки учителя по клеткам (FR-62, ADR-0079)
| Поле | Тип | Описание |
|---|---|---|
| `id` | int, PK | |
| `annotation_id` | int → annotations, CASCADE, индекс | метка, к которой относится отметка |
| `cell` | smallint | номер клетки с 0 (в порядке чтения) |
| `layout` | varchar(16) | `syllables` — слоги аята суры (`curriculum/syllables/ayat.yaml`), `letters` — буквы со знаками |
| `char_start`, `char_end` | smallint | позиция кусочка в тексте пункта (`curriculum_items.text`) — не зависит от пересборки `ayat.yaml` |
| `piece` | text | кусочек, как его видел учитель |
| `kind` | varchar(32) | вид ошибки. Главные (FR-63; `madd` — на главном с 2026-11-07, TD-FN-150): `letter`, `missing`, `vowel`, `extra`, `shadda`, `sukun`, `madd`; прочие («Ещё»): `tafkhim`, `ghunna`, `qalqala`, `halting`, `wrong_stop`; `shadda_sukun` — прежний вид (до 0012), на экране не предлагается |
| `heard` | varchar(4), null | что прозвучало на этом месте (фонема); смысл зависит от вида (FR-63): `letter` — согласная; `vowel` — гласная (َ ِ ُ, кроме написанной в слоге) или `-` («никакой»); `sukun` — гласная; `extra` — добавленный звук; `missing` — пропущенный звук, `null` — весь слог; `shadda`, `madd` и прочие виды — `null`. У видов с вопросом `null` ещё и «не знаю». До миграции 0014 — `heard_letter` |
| `bot_flagged` | boolean | стояла ли на клетке «!» бота (оценка эффекта подсказки, `preregistration.md` §5) |

Строка — одна отметка «клетка × вид»; в одной клетке может быть несколько видов. Метрики по
клеткам (`research/metrics.py`) считают, где ошибку нашла модель, заново из `attempts.heard_phonemes`,
а не из `bot_flagged`.

## `annotators` — разметчики по приглашению, вошедшие по `/annotate` и отозванные (FR-17, ADR-0041, ADR-0072)
| Поле | Тип | Описание |
|---|---|---|
| `code` | varchar(64), PK | код разметчика (A1, A2…), не имя; при входе по `/annotate` — следующий номер, коды не переиспользуются |
| `telegram_user_id` | bigint, unique, null | привязан приглашением или входом по `/annotate`; **персональные данные** — только для проверки доступа, в выгрузки не попадает |
| `created_at` | timestamptz | |
| `revoked_at` | timestamptz, null | доступ закрыт (`muallim-research annotator-revoke`); действует и на разметчиков из `ANNOTATOR_IDS` |

Разметчики из `ANNOTATOR_IDS` (настройки) здесь не хранятся, пока их не отзовут.

## `annotator_invites` — приглашения в разметку (FR-17, ADR-0041)
| Поле | Тип | Описание |
|---|---|---|
| `id` | int, PK | |
| `code_digest` | varchar(64), unique | SHA-256 кода приглашения (без регистра, дефисов и пробелов); **сам код не хранится** |
| `annotator` | varchar(64) | для какого кода разметчика |
| `created_at`, `expires_at` | timestamptz | действует сутки |
| `used_at` | timestamptz, null | погашено при входе (один раз); неиспользованные удаляются при отзыве |

## Ограничения в самой БД (ADR-0055)
- `attempts.verdict` ∈ excellent / passed / failed / again (again — с миграции 0015; откат превращает его в failed); `annotations.label` ∈ agree / fix / audio_unusable / off_task и метки 1.0 (correct, false_alarm, missed_error, wrong_error); `annotations.source` ∈ excel / telegram или NULL; `annotations.entry` ∈ cells / phonemes или NULL; `annotation_marks.layout` ∈ syllables / letters, `annotation_marks.kind` — 13 видов `MarkKind` (миграции 0011 и 0012), уникально `(annotation_id, cell, kind)`; `annotations.phonemes_source` ∈ typed / marks / confirmed / reference или NULL (миграция 0012); `learner_reports.reason` ∈ read_correctly / wrong_error / other.
- `sura_reading_ayahs.outcome` ∈ clean / pronunciation / forgot_part / skipped / not_reached / again (CHECK `ck_sura_reading_ayahs_outcome_values`; again — с миграции 0016, откат превращает его в pronunciation и удаляет `model_output`).
- Уникально: `detected_errors(attempt_id, ordinal)`; `learner_reports(attempt_id, learner_id)` — одна жалоба ученика на попытку.
- `annotations.detected_error_id` удалено миграцией 0007.
- `learner_settings` (миграция 0008): `how_to_read` ∈ spoiler / shown / hidden (не используется, ADR-0096); `reminder_minute` NULL или 0…1439; `utc_offset_min` −720…840; одна строка на ученика (PK `learner_id`).

## `learner_reports` — жалобы «бот ошибся» (ADR-0020)
| Поле | Тип | Описание |
|---|---|---|
| `id` | int, PK | |
| `attempt_id` | UUID → attempts, CASCADE | оспоренная попытка |
| `learner_id` | UUID → learners, CASCADE | кто оспорил (только свою попытку) |
| `reason` | varchar(32) | `read_correctly` / `wrong_error` / `other` |
| `created_at` | timestamptz | |

## `quiz_answers` — ответы «🧠 Закрепления» (FR-53, ADR-0066, миграция 0009)
Одна строка — один показанный вопрос: пишется при показе, ответ дописывается в неё же один раз
(повторное нажатие — «кнопка устарела»). Строка без ответа (`answered_at` NULL) — вопрос показан, но не
отвечен; `answered_at` есть, а `correct`, `picked`, `attempt_id` — NULL: пропущен кнопкой «Не могу сейчас
говорить/слушать» (не ошибка). `answered_at − shown_at` у вопроса, к которому вернулись позже, может быть в днях. Ступени
и сроки повторения не хранятся — вычисляются из этих строк (`domain/quiz.py`, M-19).
| Поле | Тип | Описание |
|---|---|---|
| `id` | UUID, PK | его `hex` — в кнопке ответа (`qa:<id>:<вариант>`) |
| `learner_id` | UUID → learners, CASCADE | удаляется вместе с учеником |
| `round_no` | int | номер раунда ученика (1, 2, …); `UNIQUE (learner_id, round_no, position)` — одно место, один вопрос |
| `position` | smallint ≥ 1 | место в раунде (1–10, `QUIZ_ROUND`) |
| `step` | smallint 1–3 | ступень: 2 — слышу (🔊 → арабский слог), 3 — читаю голосом; 1 — узнаю (кириллица) — только в строках правила `v2`, с `v3` её нет (ADR-0096) |
| `letter_id` | varchar(32) | буква — id головной карточки урока (`L007-05` = ت); для профиля ошибок по буквам (модель усвоения отложена в докторантуру, ADR-0078) |
| `item_id` | varchar(32) | что было на экране: слог (`L007-03`) на ступенях 1–2 (с `v3` — 2), строка буквы на 3 |
| `vowel` | smallint 0–2 | огласовка: 0 фатха, 1 кясра, 2 дамма |
| `options` | JSON | варианты в том порядке, как показаны; на ступени 3 — пусто |
| `answer` | smallint | индекс верного варианта; на ступени 3 — −1 |
| `picked` | smallint 0–3, NULL | что нажал ученик; NULL — не отвечал или ступень 3 |
| `correct` | bool, NULL | верно ли; на ступени 3 — вердикт попытки не `failed` (M-01); NULL — не отвечен или пропущен |
| `attempt_id` | UUID → attempts, SET NULL | попытка чтения на ступени 3 |
| `reason` | varchar(16) | почему выбран вопрос: `retry`, `due`, `mistake`, `new`, `old` |
| `shown_at` | timestamptz | когда показан |
| `answered_at` | timestamptz, NULL | когда ответил; время ответа = `answered_at − shown_at` |
| `curriculum_version` | varchar(32) | версия программы при показе |
| `rule` | varchar(8) | версия правила отбора (`v2` — ADR-0066; `v3` с 2026-12-01 — без ступени ①, ADR-0096) |

## `sura_readings` — чтения сур целиком и наизусть (FR-57…FR-60, ADR-0076, миграция 0010)
Одна строка — одно голосовое со всей сурой. Подробности — в трёх таблицах ниже (по аятам, кускам записи,
событиям), связаны по `reading_id`; одно чтение — одна попытка в отчётах. Удаляется вместе с учеником.
Отдельная часть данных: в главные цифры RQ-1/RQ-2 по строкам книги не входит.
| Поле | Тип | Описание |
|---|---|---|
| `id` | UUID, PK | |
| `learner_id` | UUID → learners, CASCADE | |
| `sura` | smallint | номер суры (1–114) |
| `mode` | varchar(8) | `text` — по тексту («📖 Вся сура»), `memory` — наизусть («🧠 Наизусть») |
| `attempt_number` | int ≥ 1 | какая по счёту попытка этой суры в этом режиме |
| `days_since_last` | int, NULL | дней с прошлого чтения суры целиком в любом режиме; NULL — впервые |
| `studied_by_text` | bool | все уроки суры были пройдены до этого чтения |
| `clean_ayahs`, `total_ayahs` | smallint | сколько аятов чистые / всего (итог для отчётов; тот же расчёт, что в `sura_reading_ayahs`) |
| `score` | smallint 0–100 | сходство по всей суре без самоисправлений |
| `passed` | bool | все аяты чистые: по тексту — зачёт уроков, наизусть — отметка «знаю наизусть» (✅ в списке сур) |
| `credited` | JSON | id карточек, засчитанных этим чтением (только `text` и `passed`); учитываются в лучших баллах строк |
| `reference_phonemes`, `heard_phonemes` | text | эталон суры и услышанное целиком |
| `audio_sha256` | varchar(64), NULL | запись — только с согласия; при отзыве согласия обнуляется |
| `audio_duration_ms`, `processing_ms` | int | длина записи, время проверки |
| `model_version`, `curriculum_version`, `app_version` | varchar | версии, принявшие решение (ADR-0019) |
| `policy` | JSON, NULL | порог `GradingPolicy` (`pass_threshold`, `excellent_threshold`), по которому оценено (ADR-0019; порог под вопросом — TD-FN-116) |
| `created_at` | timestamptz | |
| `split` | varchar(8), по умолч. `train` | учёба или тест, как у попыток (по хешу номера чтения с солью; суры делятся так же — автор 2026-11-21; TD-FN-174, миграция 0017) |

## `sura_reading_ayahs` — аяты в чтении суры (FR-60)
| Поле | Тип | Описание |
|---|---|---|
| `reading_id` | UUID → sura_readings, CASCADE, PK | |
| `ayah` | smallint, PK | номер аята в суре |
| `item_id` | varchar(32) | карточка аята в программе |
| `outcome` | varchar(16) | `clean`, `pronunciation`, `forgot_part`, `skipped`, `not_reached`, `again` — «прочитай ещё раз», MostafaMaroof не уверена (миграция 0016, FR-70 ч. 7; откат → `pronunciation`) |
| `score` | smallint 0–100 | балл аята (у `again` — 0) |
| `forgotten_words`, `extra_words`, `pronunciation_errors` | smallint | сколько забыто слов, лишних слов, ошибок произношения |
| `reference_phonemes`, `heard_phonemes` | text | эталон аята и услышанное в нём (на MostafaMaroof — верное чтение и победивший вариант; у `again` услышанное пусто) |
| `model_output` | JSON, NULL | решение аята на MostafaMaroof (миграция 0016, FR-70 ч. 7): `outcome`, `margin`, `margin_other`, `winner`, `kind`, `other_syllable`, `hints`, `unheard`, `syllables` (уровни слогов, ADR-0095; на исход аята не влияют), `second_pass` (был ли второй проход — аят вырезан и услышан отдельно); у чтений Muaalem — NULL |

## `sura_reading_chunks` — куски записи 6–10 с (FR-60; на MostafaMaroof, ADR-0088, кусок = отрезок аята, найденный выравниванием)
Строка для разметки и датасета (TD-FN-115): кусок можно вырезать из записи по `start_ms`–`end_ms`.
| Поле | Тип | Описание |
|---|---|---|
| `reading_id` | UUID → sura_readings, CASCADE, PK | |
| `ordinal` | smallint, PK | порядок куска (с 1) |
| `start_ms`, `end_ms` | int | границы куска в записи |
| `first_ayah`, `last_ayah` | smallint, NULL | какие аяты покрывает; NULL — только басмала или тишина |
| `heard_phonemes` | text | что услышано в куске |

## `sura_reading_events` — события чтения суры (FR-60)
Где забывают и где ошибаются: одна строка — одна ошибка, заминка или самоисправление.
| Поле | Тип | Описание |
|---|---|---|
| `reading_id` | UUID → sura_readings, CASCADE, PK | |
| `ordinal` | smallint, PK | порядок события |
| `kind` | varchar(16) | `pronunciation`, `forgot_word`, `extra`, `self_corrected` (не ошибка), `pause` (не ошибка) |
| `ayah` | smallint | номер аята |
| `word` | smallint, NULL | слово в аяте (с нуля) |
| `expected`, `heard` | text | что нужно и что прозвучало |
| `error_kind` | varchar(32), NULL | вид ошибки произношения (как `detected_errors.kind`) |
| `duration_ms` | int, NULL | длина молчания (`pause`) |

## `interaction_events` — журнал действий
| Поле | Тип | Описание |
|---|---|---|
| `id` | int, PK | |
| `learner_id` | UUID → learners, SET NULL | после удаления ученика событие остаётся обезличенным |
| `event` | varchar(48) | `learner_registered`, `consent_changed` (payload: `granted`, `audio_deleted`), `item_opened`, `attempt_assessed`, `recognition_failed` (payload: `item_id`, `stage` = `decode` / `model`, `processing_ms`; без текста ошибки), `sura_read` (payload: `sura`, `mode`, `clean`, `total`, `passed`), `sura_recognition_failed` (payload: `sura`, `mode`, `stage`, `processing_ms`; ADR-0076), `reference_played`, `reference_recorded`, `video_played` (ролик «🎬 Как произносить», FR-56, ADR-0074; payload: `video` — ключ ролика (имя mp4 без расширения из `curriculum/video/videos.yaml`), `item_id` карточки, `from` = `card` / `auto` / `after` (`breakdown` / `sheet` и `letter` — только со старых кнопок; ролики там больше не показываются, ADR-0074); только после успешной отправки в Telegram), `deep_opened` (открыт экран «📖 Углублённо», ADR-0082; payload: `item_id`), `attempt_disputed`, `quiz_skipped` (payload: `letter_id`, `item_id`, `step`, `position`), `quiz_answered` (payload: `letter_id`, `item_id`, `step`, `vowel`, `position`, `correct`; до ADR-0066 — `item_id`, `vowel`, `correct`; источник правды — `quiz_answers`), `feedback_language_set`, `learner_deleted`; разметка (FR-17, `learner_id` — сам разметчик): `annotation_shown`, `annotation_submitted` (payload: `annotator`, `attempt_id`, `status`), `annotator_invite_redeemed`, `annotator_invite_failed` (для ограничения подбора кода) |
| `payload` | JSON | только ID карточек, баллы, флаги; **никогда** — текст сообщений |
| `created_at` | timestamptz | |

## Вне БД
| Что | Где | Описание |
|---|---|---|
| Аудиозаписи | `data/audio/<2 символа>/<sha256>.ogg` | оригинал из Telegram (OGG/Opus), права 0600 |
| Учебная программа | `curriculum/course.ru.yaml` | версия → `attempts.curriculum_version` |
| Объяснения на языках | `curriculum/lexicon.<язык>.yaml`, `curriculum/feedback.<язык>.yaml` | язык → `attempts.feedback_language` |
| Эталонные записи | `curriculum/audio/<id>.ogg` | источник — `curriculum/audio/SOURCES.md` |
| Аяты по слогам (FR-61, ADR-0077) | `curriculum/syllables/ayat.yaml` | генерирует `make syllables` (`scripts/syllables/`); строка — точный текст пункта урока «Суры», `status` (`unchecked` / `ok` / `bad`, ставит человек), `words` — клетки [кусочек, подпись]; `moshaf` — `MOSHAF_PARAMS`. **Не входит в `curriculum.version`**: какую карточку видел ученик, по попытке не восстановить (TD-FN-120) |
| Пакеты разметки | `data/annotation/<код>_<дата>/` | `tasks.csv` (UTF-8 с BOM) + `audio/` — копии голосов; удалить после загрузки |
| Выгрузки датасета | `data/exports/<дата>/` | `manifest.jsonl` + `truth.csv`/`predictions.csv` (Iqra'Eval) + `phonemes.csv` (итог по каждому звуку для каждого разметчика, ADR-0056; `docs/data/browsing.md`) + `audio/` |
| Журнал удалений | `data/erasures/erasures.jsonl` | вне БД (ADR-0054): строка — время UTC, `delete` / `withdraw` / `grant`, UUID ученика; пишется до commit, повторяется после восстановления |
| Резервные копии | `data/backups/<дата>/` | `db.dump` + `audio.tar.gz` + `erasures.jsonl` + `SHA256SUMS`; неудачная — с суффиксом `-FAILED` |

> **2026-11-08 (ADR-0084):** `learner_settings.auto_reference` больше не используется — всегда выкл. (удалить колонку — миграцией, решение человека); `research_block` — блока «Для исследования» нет ни у кого; при `how_to_read = spoiler` подпись под слогами на картинке видна (скрыта только при `hidden`); анкета без «Пропустить» — новые `skipped` не появляются.
