# Статус трассировки (сгенерировано `make trace`, не править руками)

Сформирован: 2026-12-09T18:30:02+00:00. Матрицы: `docs/requirements/traceability.md`, `docs/research/traceability.md` (ADR-0036).

## Отпечаток версии
Записывайте в паспорт рисунка или таблицы (`docs/thesis/figures.md`) и рядом с отчётом.

| Часть | SHA-256 (16 знаков) | Файлов |
|---|---|---|
| код | `bf53f79a44aca320` | 139 |
| программа (книга) | `02338a279ba3d9d3` | 4 |
| SQL-отчёты | `6b1ab1a4c8f54ab3` | 12 |
| миграции | `6634a4175e9181c8` | 17 |
| зависимости | `e33bf9dd0f3b4cc1` | 1 |
| предрегистрация | `b6be8f65c97aa656` | 1 |

## Требования
Проверено зелёными тестами: **81 из 83**.

| ID | Тесты из матрицы | Сейчас |
|---|---|---|
| FR-01 | `tests/architecture/test_book.py`, `tests/unit/test_curriculum_content.py`, `tests/unit/test_screens.py` | ✅ |
| FR-02 | `tests/unit/test_curriculum_model.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-03 | `tests/integration/test_bot_flow.py` | ✅ |
| FR-04 | `tests/integration/test_reading_guide.py`, `tests/unit/test_assessment.py`, `tests/unit/test_phonetizer_script.py`, `tests/unit/test_policy.py` | ✅ |
| FR-05 | `tests/unit/test_feedback.py` | ✅ |
| FR-06 | `tests/integration/test_bot_flow.py`, `tests/integration/test_sql_repositories.py` | ✅ |
| FR-07 | `tests/unit/test_use_cases.py` | ✅ |
| FR-08 | `tests/unit/test_use_cases.py` | ✅ |
| FR-09 | `tests/integration/test_bot_flow.py`, `tests/integration/test_sql_repositories.py`, `tests/integration/test_sura_audio_privacy.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-10 | `tests/integration/test_bot_flow.py`, `tests/integration/test_erasures.py`, `tests/integration/test_sql_repositories.py`, `tests/integration/test_sura_audio_privacy.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-11 | `tests/integration/test_research.py` | ✅ |
| FR-12 | `tests/unit/test_use_cases.py` | ✅ |
| FR-13 | `tests/integration/test_research.py` | ✅ |
| FR-14 | `tests/integration/test_research.py`, `tests/unit/test_metrics.py` | ✅ |
| FR-17 | `tests/integration/test_annotator_bot.py`, `tests/integration/test_annotators_sql.py`, `tests/unit/test_annotation.py` | ✅ |
| FR-20 | `tests/integration/test_reference_audio.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-21 | `tests/integration/test_console_beginner.py`, `tests/unit/test_no_russian_readings.py`, `tests/unit/test_transcription.py` | ✅ |
| FR-22 | `tests/unit/test_feedback_languages.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-23 | `tests/integration/test_bot_flow.py`, `tests/integration/test_constraints.py`, `tests/integration/test_research.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-24 | `tests/integration/test_sql_repositories.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-25 | `tests/integration/test_console_beginner.py`, `tests/integration/test_staff_bot.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-26 | `tests/integration/test_data_tools.py`, `tests/integration/test_di.py` | ✅ |
| FR-27 | `tests/architecture/test_migrations.py`, `tests/integration/test_data_tools.py` | ✅ |
| FR-28 | `tests/integration/test_data_tools.py`, `tests/integration/test_postgres.py` | ✅ |
| FR-29 | — | нет автотестов |
| FR-30 | `tests/integration/test_reference_audio.py`, `tests/integration/test_teacher_bot.py`, `tests/unit/test_screens.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-31 | `tests/unit/test_screens.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-32 | `tests/unit/test_curriculum_model.py`, `tests/unit/test_screens.py` | ✅ |
| FR-33 | `tests/unit/test_no_russian_readings.py`, `tests/unit/test_render.py` | ✅ |
| FR-34 | `tests/unit/test_curriculum_content.py` | ✅ |
| FR-35 | `tests/integration/test_sql_repositories.py`, `tests/integration/test_sura_readings_sql.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-36 | `tests/unit/test_curriculum_content.py` | ✅ |
| FR-37 | `tests/unit/test_curriculum_content.py`, `tests/unit/test_screens.py` | ✅ |
| FR-38 | `tests/unit/test_render.py`, `tests/unit/test_screens.py` | ✅ |
| FR-39 | `tests/unit/test_quiz.py`, `tests/unit/test_screens.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-40 | `tests/integration/test_audio_decode.py`, `tests/integration/test_reference_audio.py` | ✅ |
| FR-41 | `tests/unit/test_book_start.py`, `tests/unit/test_curriculum_content.py` | ✅ |
| FR-42 | `tests/integration/test_di.py` | ✅ |
| FR-43 | `tests/integration/test_reading_guide.py`, `tests/unit/test_feedback.py`, `tests/unit/test_no_russian_readings.py`, `tests/unit/test_phonetizer_script.py`, `tests/unit/test_screens.py`, `tests/unit/test_send.py`, `tests/unit/test_syllables.py`, `tests/unit/test_transcription.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-44 | `tests/integration/test_bot_flow.py`, `tests/integration/test_sql_repositories.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-45 | `tests/integration/test_returning_learner_bot.py`, `tests/unit/test_book_start.py` | ✅ |
| FR-46 | `tests/unit/test_new_screens.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-47 | `tests/unit/test_new_screens.py` | ✅ |
| FR-48 | `tests/unit/test_readable_images.py` | ✅ |
| FR-49 | `tests/integration/test_console_beginner.py`, `tests/integration/test_returning_learner_bot.py`, `tests/integration/test_sound_manifest_merge.py`, `tests/unit/test_beginner_screens.py`, `tests/unit/test_quiz.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-50 | `tests/integration/test_console_beginner.py`, `tests/integration/test_staff_bot.py`, `tests/unit/test_beginner_screens.py`, `tests/unit/test_staff.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-51 | `tests/integration/test_learner_settings_sql.py`, `tests/integration/test_reminders.py`, `tests/integration/test_screen_state.py`, `tests/integration/test_settings_bot.py`, `tests/unit/test_reminder_setting.py`, `tests/unit/test_settings_rules.py`, `tests/unit/test_settings_screens.py` | ✅ |
| FR-52 | `tests/integration/test_letters_sheet_bot.py`, `tests/unit/test_letters_sheet.py`, `tests/unit/test_no_russian_readings.py` | ✅ |
| FR-53 | `tests/integration/test_quiz_answers_sql.py`, `tests/integration/test_quiz_bot.py`, `tests/unit/test_no_russian_readings.py`, `tests/unit/test_quiz.py`, `tests/unit/test_quiz_ladder.py`, `tests/unit/test_quiz_practice.py`, `tests/unit/test_quiz_screens.py` | ✅ |
| FR-54 | `tests/integration/test_yaml_loader.py`, `tests/unit/test_arabic_text.py`, `tests/unit/test_error_groups.py`, `tests/unit/test_no_russian_readings.py`, `tests/unit/test_readable_images.py`, `tests/unit/test_result_breakdown_screen.py`, `tests/unit/test_transcription.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-55 | `tests/integration/test_metrics_report.py`, `tests/integration/test_pilot_report.py`, `tests/unit/test_metrics_ci.py`, `tests/unit/test_pilot_metrics.py` | ✅ |
| FR-56 | `tests/integration/test_video_bot.py`, `tests/integration/test_video_library.py`, `tests/unit/test_articulation_video.py`, `tests/unit/test_no_russian_readings.py` | ✅ |
| FR-57 | `tests/architecture/test_learner_texts.py`, `tests/integration/test_audio_decode.py`, `tests/integration/test_sura_bot.py`, `tests/unit/test_sura.py`, `tests/unit/test_sura_audio.py`, `tests/unit/test_sura_reading.py`, `tests/unit/test_sura_screens.py` | ✅ |
| FR-58 | `tests/integration/test_sura_bot.py`, `tests/integration/test_sura_readings_sql.py`, `tests/unit/test_sura_reading.py` | ✅ |
| FR-59 | `tests/integration/test_settings_bot.py`, `tests/integration/test_sura_bot.py`, `tests/unit/test_settings_screens.py`, `tests/unit/test_sura.py`, `tests/unit/test_sura_reading.py`, `tests/unit/test_sura_screens.py` | ✅ |
| FR-60 | `tests/integration/test_sura_audio_privacy.py`, `tests/integration/test_sura_readings_sql.py` | ✅ |
| FR-61 | `tests/integration/test_di.py`, `tests/integration/test_syllable_bot.py`, `tests/integration/test_syllable_library.py`, `tests/unit/test_ayah_card.py`, `tests/unit/test_ayah_number.py`, `tests/unit/test_ayah_render.py`, `tests/unit/test_no_russian_readings.py`, `tests/unit/test_syllables_merge.py` | ✅ |
| FR-62 | `tests/architecture/test_migrations.py`, `tests/integration/test_annotator_bot.py`, `tests/integration/test_annotator_marks_bot.py`, `tests/integration/test_annotators_sql.py`, `tests/integration/test_metrics_report.py`, `tests/integration/test_research.py`, `tests/integration/test_sql_repositories.py`, `tests/unit/test_annotation_marks.py`, `tests/unit/test_cell_metrics.py` | ✅ |
| FR-63 | `tests/architecture/test_migrations.py`, `tests/integration/test_annotator_marks_bot.py`, `tests/integration/test_annotators_sql.py`, `tests/integration/test_metrics_report.py`, `tests/integration/test_research.py`, `tests/unit/test_annotation_marks.py`, `tests/unit/test_annotation_v3.py`, `tests/unit/test_cell_metrics.py` | ✅ |
| FR-65 | `tests/integration/test_bot_flow.py`, `tests/integration/test_cohorts.py`, `tests/integration/test_console_beginner.py`, `tests/integration/test_sql_repositories.py`, `tests/unit/test_use_cases.py` | ✅ |
| FR-66 | `tests/integration/test_deep_bot.py`, `tests/integration/test_settings_bot.py`, `tests/integration/test_widget_bot.py`, `tests/unit/test_deep_screens.py`, `tests/unit/test_screens.py`, `tests/unit/test_settings_screens.py`, `tests/unit/test_widgets.py` | ✅ |
| FR-67 | `tests/integration/test_deep_bot.py`, `tests/unit/test_deep_screens.py`, `tests/unit/test_lesson_links.py`, `tests/unit/test_no_russian_readings.py` | ✅ |
| FR-68 | `tests/unit/test_nav_layout.py` | ✅ |
| FR-70 | `tests/architecture/test_card_check_rules.py`, `tests/architecture/test_migrations.py`, `tests/integration/test_again_bot.py`, `tests/integration/test_again_sql.py`, `tests/integration/test_di_card_listener.py`, `tests/integration/test_di_sura_listener.py`, `tests/integration/test_maroof_cards.py`, `tests/integration/test_sura_ayah_output_sql.py`, `tests/integration/test_sura_wait_bot.py`, `tests/unit/test_again_not_counted.py`, `tests/unit/test_align.py`, `tests/unit/test_card_check.py`, `tests/unit/test_card_policy.py`, `tests/unit/test_card_recitation.py`, `tests/unit/test_card_score_many.py`, `tests/unit/test_card_texts_final.py`, `tests/unit/test_ctc.py`, `tests/unit/test_ctc_batch.py`, `tests/unit/test_maroof_book_cards.py`, `tests/unit/test_maroof_listener.py`, `tests/unit/test_maroof_script.py`, `tests/unit/test_maroof_sura.py`, `tests/unit/test_maroof_sura_final.py`, `tests/unit/test_sura_maroof.py`, `tests/unit/test_sura_screens.py` | ✅ |
| FR-69 | — | нет автотестов |
| NFR-TR-01 | `tests/unit/test_curriculum_content.py` | ✅ |
| NFR-TR-02 | `tests/architecture/test_docs.py` | ✅ |
| NFR-TR-03 | `tests/architecture/test_db_scripts.py`, `tests/integration/test_audio_store.py`, `tests/integration/test_integrity.py`, `tests/integration/test_sura_audio_privacy.py` | ✅ |
| NFR-TR-04 | `tests/architecture/test_hooks.py` | ✅ |
| NFR-REL-02 | `tests/architecture/test_logging.py`, `tests/integration/test_audio_decode.py`, `tests/integration/test_metrics_report.py`, `tests/unit/test_use_cases.py` | ✅ |
| NFR-ACC-01 | `tests/integration/test_metrics_report.py`, `tests/unit/test_metrics.py` | ✅ |
| NFR-SEC-01 | `tests/architecture/test_hooks.py` | ✅ |
| NFR-SEC-08 | `tests/architecture/test_db_scripts.py`, `tests/integration/test_postgres_roles.py` | ✅ |
| NFR-SEC-02 | `tests/integration/test_research.py` | ✅ |
| NFR-SEC-03 | `tests/integration/test_audio_store.py` | ✅ |
| NFR-SEC-04 | `tests/integration/test_sql_repositories.py` | ✅ |
| NFR-MNT-01 | `tests/architecture/test_layers.py`, `tests/architecture/test_presentation_state.py`, `tests/integration/test_teacher_bot.py` | ✅ |
| NFR-MNT-03 | `tests/architecture/test_migrations.py` | ✅ |
| NFR-SEC-06 | `tests/architecture/test_dep_check.py` | ✅ |
| NFR-MNT-06 | `tests/architecture/test_learner_texts.py` | ✅ |
| NFR-MNT-07 | `tests/integration/test_console.py` | ✅ |
| NFR-SEC-07 | `tests/architecture/test_logging.py`, `tests/unit/test_logs.py` | ✅ |
| NFR-TR-05 | `tests/architecture/test_docs.py` | ✅ |

## Исследование
Строк в матрице: 34 — считается ✅ 9, частично 🟡 5, нет ❌ 15, данных не собираем 5.
