# Соответствие требованиям ДЗ № 2

Для каждого требования задания: где реализовано и чем доказано. «Демо [N]» — шаг `python3 scripts/demo.py`
(без флага — детерминированная модель и сохранённые результаты настоящей LLM; `--live` — диалог, eval и UI на модели из `.env`).
Тесты запускаются `python3 -m unittest discover -s tests -t .` (123 теста, без сети и LLM).

## Общие ограничения

| Требование | Реализация | Доказательство |
|---|---|---|
| Свой runtime, без готового coding agent и агентских фреймворков | `agent/runtime.py` (ДЗ1), stdlib Python, `requirements.txt` пуст | код; зависимостей нет |
| Новые инструменты проходят ту же policy | `load_skill`, `mcp__*`, `market_*` идут через `AgentRuntime._process_call` → `_check` → режим → бюджет → журнал | `test_skill_does_not_change_runtime_permissions`, `test_write_effect_tool_needs_confirmation_in_safe_mode`, `test_install_needs_confirmation_in_safe_mode_and_can_be_disabled`; демо [12] |
| Новые команды явно в allow-list | новых Bash-команд не добавлено, `policy.json → commands.allow` прежний | `policy.json` |
| Скилл не меняет разрешения runtime | `load_skill` — инструмент чтения, возвращает только текст | `test_skill_does_not_change_runtime_permissions` |
| Для MCP отдельно ограничен доступ сервера | `policy.json → mcp.servers.<name>`: `enabled`, `tools.allow/deny`, `effects`, `timeout_sec`, `max_result_bytes`, фиксированный `cwd`, минимальное окружение без ключей | `test_denied_tool_is_rejected_by_runtime_and_logged`, `test_tool_not_in_allowlist_is_rejected`, `test_disabled_server_is_not_connected`; демо [7] |
| Ключи не логируются | в события пишутся только `base_url`/модель; окружение Bash и MCP без `OPENAI_API_KEY`; UI маскирует `api_key` | `test_api_key_is_not_logged`, `test_dialog_with_confirmation_events_stats_and_doctor` (UI) |

## Уровень 4

| Требование | Реализация | Доказательство |
|---|---|---|
| Основной режим — диалог в терминале, контекст сохраняется | `python3 -m agent chat`; история сессии переносится в следующий run | `test_dialog_keeps_context_confirms_denies_and_shows_stats`; демо [3]; скриншот `chat-clarification-confirmation.png`; живая сессия `evals/sessions/s-20261127-213152-824418` |
| Задача и связанное уточнение по результату | живая сессия: отчёт → «добавь, у кого больше незакрытых задач» | `evals/sessions/s-20261127-213152-824418/README.md`; демо [3] |
| Подтверждения и отказы ДЗ1, выход, статистика сессии | `Разрешить действие? [y/N]`, причина отказа уходит модели; `/exit`, `/stats` | `test_dialog_keeps_context_confirms_denies_and_shows_stats` (отказ `denied_by_user` с причиной); демо [3] |
| Сессию можно продолжить | `chat --session <id>` | `test_session_can_be_continued_after_restart` |
| ≥ 3 скилла: два для разных задач, один неподходящий, хотя бы один свой | `open-tasks-export`, `sprint-report` (свои), `commit-message` (адаптирован, неподходящий) | `skills/`, `skills_installed/`; `test_repo_skills_are_valid` |
| Модель сначала видит только имена и описания и сама решает, загружать ли SKILL.md | каталог в системном промпте, полный текст — только через `load_skill` | `test_model_sees_only_catalog_and_loads_the_full_skill`; демо [2] |
| Пользователь не называет скилл, выбор не зашит в код | запросы eval без имён скиллов (`evals/suite.json`); выбор делает модель | routing в `evals/results/final/results.jsonl` (в c2 модель скилл не выбрала — это видно) |
| Новая папка со скиллом без правки agent loop | `discover()` при старте каждого run | `test_new_skill_folder_is_picked_up_by_the_next_run`; демо [2] |
| Некорректный SKILL.md — понятная ошибка, остальные загружаются | `SkillError` с причиной, событие `skill_invalid` | `test_invalid_skill_gives_clear_error_and_others_still_load` (6 видов ошибок); демо [2] |
| Действия видны в терминале | `[skills]`, `[mcp]`, `[tool]`, `[usage]` | демо [3]; скриншоты |
| Журнал машиночитаемый, у события ID, время, тип, данные, session_id, run_id | JSONL: `.agent_runs/<run_id>/events.jsonl` и `.agent_runs/sessions/<id>/events.jsonl` | `test_every_event_has_required_fields_and_links_to_session_and_run`; демо [4] |
| В журнале скиллы (найденные и загруженные), инструменты, аргументы, результаты, ошибки, отказы | `skills_discovered`, `skill_invalid`, `skill_loaded`, `tool_call`, `tool_result`, `user_decision`, `model_error` | тот же тест; демо [4], [7] |
| Статистика: загрузки каждого скилла, вызовы каждого инструмента, уникальные; MCP по серверу и имени | `agent/stats.py`, `agent stats <session>`, `/stats` | `test_counts_skills_tools_and_mcp_by_server`; демо [4] |
| Токены из usage API, итог по run и сессии | `agent/usage.py`; события `model_response` | `test_complete_usage_is_summed_and_cached_tokens_are_not_double_counted` |
| Нет данных — unknown, часть — отметка о неполноте | `completeness()`: `unknown` / `partial` | `test_missing_usage_is_unknown_and_partial_usage_is_marked` |
| Оценка токенизатора отдельно, кэшированные не дважды | `estimated_input_tokens` отдельно; `cached_input_tokens` внутри input | те же тесты |
| Расход доктора отдельно | доктор по правилам, `doctor_usage.model_requests = 0` | `test_costs_frequencies_and_honest_limitations` |
| Обязательный eval: 3 сценария (по скиллу + без скилла), A/B × 3 trials | 5 сценариев, 30 trials на `openai/gpt-4.1-mini` | `evals/results/final/` (30 строк, журналы всех trials); демо [5] |
| Гипотеза и критерии записаны до запусков | `evals/suite.json → hypothesis, criteria` | коммит `dfafaec` (код и гипотеза) раньше `dfc91cd` (результаты) |
| Модель, режим, зависимости, конфигурации A/B зафиксированы | README «Результаты экспериментов», `evals/suite.json`, поле `model` в каждой строке | `results.jsonl` |
| Для каждого trial сохранены результат проверки, журнал событий и статистика | `trials/<case>/<A|B><n>/check.json`, `runs/<run_id>/events.jsonl`, `stats.json` | 60 trials; `test_all_cases_both_versions_checks_and_summary` |
| Каждый trial — новая сессия, исходное состояние, одинаковые подтверждения | `prepare_trial()` пересоздаёт папку; новый `session_id`/`run_id`; `on_confirmation: deny` | `test_resume_does_not_duplicate_and_redoes_unfinished_trial` |
| Проверка результата программная, отдельно от выбора скилла; агент не видит проверку и эталон | `evals/checks/*.py`, эталоны вне workspace; routing и tools считаются по журналу | `test_agent_cannot_see_checker_or_expected_data` |
| Строка на trial: case_id, A/B, trial, run_id, outcome_pass, routing_pass_or_na, tokens, skill_activations, mcp_calls, error | `results.jsonl` | `evals/results/final/results.jsonl`; демо [5] |
| Сводка, все попытки, разбор пары A/B по журналам, вывод по гипотезе | `summary.md`, README | README: пары c1 и c2, вывод «подтвердилась частично» |

## Уровень 5

| Требование | Реализация | Доказательство |
|---|---|---|
| Свой MCP-сервер через конфигурацию | `mcp_servers/tracker_server.py` (stdio, JSON-RPC, протокол 2025-06-18) | `policy.json → mcp`; демо [7] |
| Соединение, описания и схемы с сервера → модели; вызов на сервере → результат модели | `agent/mcp.py`: `initialize`, `tools/list` (пагинация), `tools/call` | `test_tools_come_from_the_server_and_results_go_back_to_the_model`, `test_schema_of_the_server_is_checked_before_the_call` |
| Другой совместимый сервер — только конфигурацией | серверы перечисляются в policy, agent loop не меняется | `test_second_compatible_server_is_added_only_through_configuration`; UI «Скиллы и MCP» (добавление сервера); пример официального filesystem-сервера в README |
| Журнал и статистика: сервер, инструмент, аргументы, результат, ошибки, число вызовов | `tool_call`/`tool_result` с `server`, `tool`; `stats.mcp_calls` | демо [7] (события из журнала) |
| Таймаут или ошибка MCP; запрет через новый инструмент; событие сохраняется | `mcp_timeout`, `mcp_error`, `mcp_tool_error`, `policy_denied` | `test_timeout_is_returned_to_the_model_and_logged`, `test_server_error_is_a_tool_error`, `test_crashed_server_is_reported_and_reconnected_on_next_call`, `test_server_that_does_not_start_does_not_break_the_run`, `test_denied_tool_is_rejected_by_runtime_and_logged`; демо [7] |
| Хотя бы один сценарий eval использует MCP одинаково в A и B | c1 и c5 | `test_agent_cannot_see_checker_or_expected_data` (MCP-конфиг A = B); `mcp_calls` в `results.jsonl` |
| README: возможности и ограничения | раздел «MCP» | README |

## Уровень 6

| Требование | Реализация | Доказательство |
|---|---|---|
| Команда разбора сохранённой сессии | `agent doctor <session_id>`, `/doctor` в chat, вкладка UI | демо [8] |
| Расходы по запускам и категориям, частота скиллов и MCP | `diagnose()` → `costs`, `stats` | `test_costs_frequencies_and_honest_limitations` |
| ≥ 2 типа проблем | 4 правила: `repeated_error`, `unchanged_reread`, `skill_without_actions`, `finished_without_verification` | `agent/doctor.py → RULES` |
| Находка: run_id, ID событий, счётчики, интерпретация, предложение | структура finding | тесты `test_*_problem`; `evals/sessions/.../doctor.json` |
| Нехватка данных — ограничение, а не выдуманное число | `limitations` при `usage unknown/partial` | `test_costs_frequencies_and_honest_limitations` |
| Разбор реальной сессии | живая сессия и 30 eval-сессий | `evals/sessions/s-20261127-213152-824418/README.md`, `evals/doctor/final_trials.md`; демо [8] |
| Проблема и похожий нормальный случай, правила заранее | 4 пары тестов | `tests/test_doctor.py` (8 тестов правил) |

## Уровень 7

| Требование | Реализация | Доказательство |
|---|---|---|
| Одна команда: подготовка, A/B, журналы, проверки, сводка | `agent eval run evals/suite.json --out <папка>` | демо [6] |
| Возобновление не дублирует trials | ключ (case, version, trial) в `results.jsonl`; недописанный trial пересоздаётся | `test_resume_does_not_duplicate_and_redoes_unfinished_trial`; демо [6] |
| + неоднозначный запрос / неполные данные и сбой MCP; 30 запусков | c4 (нет статуса у T8, запрос без деталей), c5 (`TRACKER_FAIL=error`) | `evals/results/final/` (30 строк) |
| При сбое успех — честное сообщение без выдуманных данных | `check_mcp_failure.py`: файла нет, ответ сообщает о сбое | c5: A 3/3, B 3/3 |
| Сводка автоматически: результаты и выбор скиллов по сценариям, вызовы, токены, ошибки; переход к журналу | `render_summary()` → `summary.md` со ссылками `[events](...)` | `evals/results/final/summary.md`; `test_all_cases_both_versions_checks_and_summary` |

## Уровень 8

| Требование | Реализация | Доказательство |
|---|---|---|
| Маркет: каталог с описаниями, версиями, адресами | `market/index-v1.json`, `market/index-v2.json`, пакеты `market/packages/` (источник — путь или https) | `market/README.md` |
| Агент ищет не установленные, выбирает по задаче, ставит через ограниченный механизм | инструменты `market_search`, `market_install` (эффект `write`) | `test_agent_searches_installs_and_loads_a_new_skill`, `test_install_needs_confirmation_in_safe_mode_and_can_be_disabled` |
| Сохраняются источник, версия, ревизия/хеш; скилл виден загрузчику; строки каталога не исполняются | `.install.json`; только `.md/.txt/.json`, без `..`, sha256, валидация как скилла | `test_install_records_source_version_hash_and_is_visible_to_the_loader`, `test_hash_mismatch_and_invalid_package_are_rejected` |
| При старте/по интервалу: обновление сведений, новинки, новые версии | `auto_market_check()` при старте `chat`, `run`, `ui`; `interval_minutes` | `test_interval_triggers_automatic_check`; демо [2] (сообщения при старте chat), [9] |
| Проверка и автообновление включаются/выключаются для источника | `market set --check/--auto-update/--verify-updates`, переключатели в UI | `test_disabled_auto_update_only_reports_and_disabled_check_does_nothing`; демо [9] |
| Новая версия доступна следующему run, начатый run сохраняет свои | каталог скиллов фиксируется в состоянии run | `test_started_run_keeps_its_skill_version` |
| Новинки предлагаются, а не ставится весь каталог | `[market] Новый скилл ...`, установка по запросу | демо [9] |
| Лог: время проверки, старая/новая ревизия, результат, ошибки | `.agent_runs/market/events.jsonl` | `evals/market_log/events.jsonl`; демо [9] |
| Недоступный маркет или битый пакет не ломает рабочую копию | ошибка в событии, установленная версия остаётся | `test_unavailable_market_keeps_installed_copy`; демо [9] (`broken-example`) |
| Две версии маркета; установка, обнаружение, обновление, новинка; повтор без дублей; выключенное автообновление; битый пакет | v1 → v2 | `test_v2_update_is_applied_new_skill_reported_and_bad_package_logged`, `test_new_skill_is_reported_once_and_same_version_is_not_reinstalled`; демо [9] |

## Уровень 9

| Требование | Реализация | Доказательство |
|---|---|---|
| Новая версия → кандидат → eval old/new → решение → отчёт → откат | `verify_updates: true` → `candidates/`; `market verify` → `agent/update_check.py` | `evals/results/update-sprint-report/decision.md`; демо [10] |
| Runner уровня 7: 5 сценариев, по 3 trials, 30 запусков; скиллы включены в обеих, меняется версия одного | `skill_override` только для `sprint-report` | `results.jsonl` (`skill_versions`: 1.0.0 / 1.1.0) |
| Правило заранее, порог объяснён; неполный usage не подтверждает порог | `RULE`, `TOKEN_GROWTH_LIMIT = 0.25`; README | `test_incomplete_usage_cannot_confirm_the_threshold`, `test_token_growth_over_threshold_is_rejected` |
| Сохранены обе версии, журналы, метрики, причина | `market/packages/sprint-report/{1.0.0,1.1.0}`, `decision.json`, 30 журналов | `evals/results/update-sprint-report/` |
| При отклонении остаётся старая; принятое откатывается из интерактивного режима | `reject_candidate`, `market rollback`, `/rollback-skill` в chat, кнопка в UI | `test_candidate_with_fewer_passes_is_rejected_and_old_version_stays`, `test_candidate_that_is_not_worse_is_applied_and_can_be_rolled_back`; демо [9] |
| Полный процесс с настоящей LLM; ветки — детерминированными тестами | gpt-4.1-mini, решение accepted | `decision.md`; `tests/test_update_check.py` |

## Уровень 10

| Требование | Реализация | Доказательство |
|---|---|---|
| Связанный маршрут: подключение скилла и MCP, задача и уточнение, события и расходы, доктор, отчёт eval | маршрут из 6 пунктов печатается в демо [11]; запускать с `--live` (без него UI отвечает записанными ответами) | демо [11] |
| UI поверх того же runtime, что CLI | `agent/ui.py` вызывает `AgentRuntime`, `Market`, `run_suite`, `diagnose` | код; демо [11] |
| Диалог, история, открытие сохранённых сессий | вкладка «Диалог» | `test_dialog_with_confirmation_events_stats_and_doctor`; `ui-dialog-events.png` |
| События по мере работы | поток `/api/sessions/<id>/events?after=N` | тот же тест; скриншот |
| Подтверждения и отказы по policy | кнопки «Разрешить» / «Отклонить» с причиной | тот же тест |
| Маркет и автообновление, новинки, вкл/выкл скиллов, подключение MCP и инструменты | вкладки «Маркет», «Скиллы и MCP» | `test_settings_skills_mcp_and_market_are_changed_through_the_api`; `ui-market.png` |
| Статистика токенов и вызовов; доктор, находки, кандидат, результаты проверки, откат | вкладки «Статистика и доктор», «Маркет» | демо [11] |
| Запуск eval и сравнение версий | вкладка «Evals» | `ui-evals.png` |
| Настройки сохраняются и меняются через UI, секреты не попадают в историю и логи | `policy.json`, `.agent_runs/market/state.json`; маскировка `api_key` | `test_settings_skills_mcp_and_market_are_changed_through_the_api` |
| Инструкция запуска UI | README «Графический интерфейс» | README |

## Что сдаётся

| Требование | Где |
|---|---|
| README: уровень, зависимости, команды запуска и проверки, конфигурация, формат журнала, модель и режим | `README.md` |
| Скиллы, исходные данные, сценарии, программные проверки | `skills/`, `skills_installed/`, `evals/fixtures/`, `evals/suite.json`, `evals/checks/` |
| Журналы событий всех trials, таблица, вывод по гипотезе | `evals/results/final/trials/*/*/runs/*/events.jsonl`, `summary.md`, README |
| Скриншоты интерактивной работы | `docs/screenshots/` |
| Код своего MCP | `mcp_servers/tracker_server.py` |
| Находки доктора | `evals/doctor/final_trials.md`, `evals/sessions/.../doctor.json` |
| Команда eval и сводка по пяти сценариям | README «Evals», `evals/results/final/summary.md` |
| Две версии маркета и события обновления | `market/index-v1.json`, `market/index-v2.json`, `evals/market_log/events.jsonl` |
| Версии скилла, сравнение, решение, проверки отката | `market/packages/sprint-report/`, `evals/results/update-sprint-report/`, `tests/test_update_check.py` |
| Инструкция запуска UI | README |

## Как проверяем

| Требование | Как сделать | Доказательство |
|---|---|---|
| Сохранённые результаты и проверки разбираются без ключа | `python3 -m agent eval recheck evals/results/final` и `... update-sprint-report` | 30/30 и 30/30 без расхождений; `test_recheck_confirms_saved_results_and_detects_tampering` |
| Сверить события со статистикой | тот же `recheck` пересчитывает токены, скиллы, MCP и вызовы из `events.jsonl`; `agent stats <session>` | `test_counts_skills_tools_and_mcp_by_server` |
| Продолжить диалог | `chat --session <id>`; импорт сохранённой живой сессии — README «Для проверяющего» | `test_session_can_be_continued_after_restart` |
| Добавить новый скилл | папка с `SKILL.md` в `skills/` | `test_new_skill_folder_is_picked_up_by_the_next_run`; демо [2] |
| Подключить совместимый MCP без правки agent loop | запись в `policy.json → mcp.servers` | `test_second_compatible_server_is_added_only_through_configuration` |
| Воспроизвести eval | `agent eval run evals/suite.json --out <папка>` | README «Evals» |
| Данные доступны без личных аккаунтов | всё в репозитории: скиллы, фикстуры, проверки, журналы 60 trials, маркет, скриншоты | `git ls-files evals/results` |
