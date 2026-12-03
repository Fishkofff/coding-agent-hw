# Coding agent: Skills, MCP и оценка качества (ДЗ № 2)

Продолжение агента из ДЗ № 1 (ветка `main`). Это та же runtime-машина состояний: модель только **предлагает**
tool calls, а runtime проверяет схему, policy, режим и бюджет, ведёт журнал и исполняет. В ДЗ № 2 добавлены:
подключаемые скиллы, MCP, журнал событий и статистика, доктор сессий, автоматические A/B-evals, маркет скиллов
с автообновлением и проверка обновления через eval с откатом.

**Заявленный уровень: 10.**

| Уровень | Что сделано | Где в коде |
|---|---|---|
| 4 | интерактивный `chat`, скиллы (каталог → `load_skill`), журнал событий JSONL, статистика, usage токенов, A/B eval | `agent/skills.py`, `agent/cli.py`, `agent/stats.py`, `agent/usage.py`, `agent/evals.py` |
| 5 | MCP-клиент по stdio (JSON-RPC, `initialize`, `tools/list`, `tools/call`), свой MCP-сервер трекера, ограничения сервера в policy | `agent/mcp.py`, `mcp_servers/tracker_server.py` |
| 6 | доктор сессий: расходы, частоты, 4 правила находок | `agent/doctor.py` |
| 7 | `eval run` одной командой: 5 сценариев × A/B × 3 trials = 30 запусков, возобновление, сводка со ссылками на журналы | `agent/evals.py`, `evals/` |
| 8 | маркет: поиск, установка через runtime, проверка по интервалу, новинки, автообновление, sha256 | `agent/market.py`, `market/` |
| 9 | кандидат обновления → eval old/new (30 запусков) → автоматическое решение → откат | `agent/update_check.py` |
| 10 | локальный веб-интерфейс поверх того же runtime: диалог, события, подтверждения, настройки, маркет, доктор, evals | `agent/ui.py`, `agent/ui_static/index.html` |

## Для проверяющего: без ключа и без LLM

```bash
python3 -m unittest discover -s tests -t .                 # 123 детерминированных теста
python3 -m agent eval recheck evals/results/final           # заново прогнать проверки на всех 30 сохранённых trials A/B
python3 -m agent eval recheck evals/results/update-sprint-report   # то же для 30 trials проверки обновления
```

`eval recheck` для каждого trial запускает программную проверку на сохранённых файлах (`workspace`, `final_answer.txt`),
заново считает по журналу событий токены, загрузки скиллов, MCP-вызовы, число вызовов и routing и сверяет с
`results.jsonl`. Результат сейчас: 30/30 и 30/30, расхождений нет. Статистику отдельной сессии trial можно сверить с её
событиями: `python3 -m agent stats <session_id> --policy evals/results/final/trials/<case>/<trial>/policy.json`.

С модельным доступом (`.env`, см. ниже):
* **продолжить диалог** — новый: `python3 -m agent chat`; сохранённая живая сессия:
  `mkdir -p .agent_runs/sessions && cp -r evals/sessions/s-20261127-213152-824418 .agent_runs/sessions/ &&
  python3 -m agent chat --session s-20261127-213152-824418`;
* **добавить скилл** — положить папку с `SKILL.md` в `skills/`, он появится в следующем run (`/skills` в chat);
* **подключить совместимый MCP** — добавить сервер в `policy.json → mcp.servers` (пример ниже), agent loop не меняется;
* **воспроизвести eval** — `python3 -m agent eval run evals/suite.json --out evals/results/my-run`.

## Как проверить за 10 минут

* **Соответствие требованиям:** [`docs/requirements.md`](docs/requirements.md) — каждое требование задания → где реализовано → чем доказано (тест, артефакт, шаг демо).
* **Демонстрация одной командой** (во временной копии проекта, репозиторий не меняется; дальше только Enter):

```bash
python3 scripts/demo.py           # детерминированная модель + сохранённые результаты настоящей LLM
python3 scripts/demo.py --live    # диалог, повтор eval c1 и UI на модели из .env
python3 scripts/demo.py --from 7  # начать с шага 7; --only 9 — один шаг
```

Шаги: [1] 123 теста · [2] скиллы: каталог, новая папка, битый SKILL.md · [3] диалог: задача → уточнение →
подтверждение и отказ · [4] журнал JSONL и статистика · [5] A/B на настоящей LLM · [6] eval одной командой и
возобновление · [7] MCP: запрет, таймаут, события · [8] доктор на реальной сессии · [9] маркет v1 → v2, откат,
выключенное автообновление, битый пакет · [10] проверка обновления через eval · [11] UI · [12] policy.

Агент написан на Python 3.10+ и использует только стандартную библиотеку: MCP-клиент и сервер, HTTP-клиент к LLM и
валидатор схем реализованы вручную. Агентских фреймворков и SDK нет.

---

## Установка и модель

```bash
git clone <URL репозитория> && cd <папка> && git checkout hw2
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # внешних зависимостей нет
cp .env.example .env                     # OPENAI_BASE_URL / OPENAI_API_KEY / OPENAI_MODEL
```

Модель — любой OpenAI-compatible Chat Completions API с tool calling. Финальные eval выполнены на
**`openai/gpt-4.1-mini` через ProxyAPI** (OpenAI-compatible, оплата в рублях), `temperature=0`:

```bash
OPENAI_BASE_URL=https://openai.api.proxyapi.ru/v1
OPENAI_API_KEY=<ключ>
OPENAI_MODEL=openai/gpt-4.1-mini
```

Запасной вариант — локальная Ollama (`OPENAI_BASE_URL=http://localhost:11434/v1/`, `OPENAI_MODEL=qwen3:4b`;
необязательно `OPENAI_NO_THINK=1` — добавить `/no_think` в системный промпт). Если модель пишет вызов инструмента
текстом (`{"name": ..., "arguments": ...}` или `<tool_call>...</tool_call>`), клиент превращает его в tool call
только для известных инструментов и отмечает это в событии `model_response` (`tool_call_recovered_from_text`).

Ключ не логируется: в журнал попадают только `base_url`, имя модели и параметры. Процессам `Bash` и MCP-серверов
передаётся минимальное окружение без `OPENAI_API_KEY`.

## Область и данные

Учебный трекер задач команды: задачи `T1..T9` со статусами `open`, `in_progress`, `closed`, исполнителем и сроком.

* `workspace/tasks.json`, `workspace/sprint.json` — локальные данные для отчётов;
* `data/tracker.json` — данные MCP-сервера трекера (вне workspace: агент видит их только через MCP);
* `workspace/order.py`, `workspace/test_order.py` — контрольная задача ДЗ № 1 (сценарий без подходящего скилла).

---

## Интерактивный режим (основной)

```bash
python3 -m agent chat                       # safe-режим, скиллы и MCP включены
python3 -m agent chat --mode auto           # запись и Bash без подтверждений (удаление всё равно спрашивает)
python3 -m agent chat --no-skills           # версия A
python3 -m agent chat --session <session_id> # продолжить сохранённую сессию после перезапуска
```

После каждого ответа агент ждёт следующего сообщения. Контекст сессии (история сообщений, включая tool calls и
результаты) переносится в следующий run. Каждое сообщение — отдельный run со своим `run_id` внутри одной сессии.
Подтверждения и отказы работают как в ДЗ № 1: `Разрешить действие? [y/N]`, причину отказа получает модель.

Команды чата: `/stats`, `/skills`, `/mcp`, `/doctor`, `/market`, `/market check`, `/install <источник> <скилл>`,
`/rollback-skill <скилл>`, `/help`, `/exit`.

Пример: задача и уточнение по результату.

```
Вы: Выгрузи из трекера все открытые задачи в open-tasks.json
[skills] Найдено скиллов: 3 (commit-message, open-tasks-export, sprint-report)
[mcp] Подключён сервер tracker: инструменты list_tasks, get_task, update_task_status
[tool] -> load_skill(name="open-tasks-export")
[skills] Загружен скилл: open-tasks-export
[mcp tracker] -> list_tasks()
[tool] -> write_file(path="open-tasks.json", ...)      Разрешить действие? [y/N]: y
[tool] -> read_file(path="open-tasks.json")
[usage] Запросов к модели: 5; input tokens: ...; output tokens: ...
Агент: Сохранил 5 незакрытых задач: T1, T3, T4, T6, T7.

Вы: А какие из них сейчас в работе?
[mcp tracker] -> get_task(id="T3") ...
Агент: В работе T3 и T6 ...
```

Без LLM тот же диалог можно показать детерминированно:
`python3 -m agent chat --scripted demo/scripted_chat.json`.

Неинтерактивный режим тоже есть (`python3 -m agent run "<задача>" [--no-skills] [--mode auto] [--no-plan]`), его использует eval.

---

## Skills

Скилл — это папка с `SKILL.md` в формате Agent Skills: frontmatter `name`, `description` (обязательные), а также
`license`, `compatibility`, `metadata`, `allowed-tools`, после него шаги.

| Скилл | Назначение | Происхождение |
|---|---|---|
| `skills/open-tasks-export` | выгрузка ID незакрытых задач трекера в JSON, честный отказ при сбое источника | написан сам |
| `skills_installed/sprint-report` | отчёт по спринту: статусы, просрочки, неполные данные | написан сам, установлен из маркета (v1.0.0) |
| `skills/commit-message` | сообщения коммитов по Conventional Commits — **неподходящий** для всех сценариев | адаптирован |

Как это работает (`agent/skills.py`, `agent/runtime.py`):

1. При старте каждого run runtime сканирует `skills.dirs` из policy (плюс `market.install_dir`), валидирует каждый `SKILL.md`
   и кладёт в системный промпт **только имена и описания**.
2. Модель сама решает по задаче, вызвать ли `load_skill(name)`. Только тогда она получает полный текст скилла.
   Выбор не зашит в код, и пользователь не называет скилл.
3. Новая папка со скиллом подхватывается следующим run без правки кода.
4. Некорректный `SKILL.md` (нет frontmatter, нет `description`, имя не совпадает с папкой, неверный формат имени,
   незакрытый frontmatter) даёт событие `skill_invalid` и строку `[skills] ОШИБКА ...`. Остальные скиллы загружаются.
5. Каталог скиллов фиксируется в состоянии run. Начатый run сохраняет свои версии, даже если файл на диске поменялся.
6. Скилл не меняет разрешения: `load_skill` — это инструмент чтения, а все действия проходят ту же policy и подтверждения.

Версия A (`--no-skills`): в промпте нет каталога, у модели нет `load_skill`, загрузчик не вызывается.

---

## MCP

Свой сервер `mcp_servers/tracker_server.py` (stdio, JSON-RPC 2.0, протокол `2025-06-18`) отдаёт инструменты
`list_tasks(status?, assignee?)`, `get_task(id)` и `update_task_status(id, status)`. Клиент `agent/mcp.py`:

* запускает сервер командой из конфигурации и выполняет `initialize` → `notifications/initialized` → `tools/list` (с пагинацией `nextCursor`);
* передаёт модели описания и `inputSchema` каждого инструмента под именем `mcp__<server>__<tool>`;
* перед вызовом runtime проверяет аргументы по `inputSchema`, затем policy сервера; вызов идёт через `tools/call`, результат
  (`content` text, `structuredContent`, `isError`) возвращается модели сообщением `role: tool`;
* отвечает на `ping` от сервера, на остальные запросы сервера возвращает `-32601`;
* обрабатывает таймаут (`mcp_timeout`), JSON-RPC-ошибку и падение процесса (`mcp_error`), `isError` (`mcp_tool_error`).
  После сбоя соединение пересоздаётся при следующем вызове. Если сервер не стартовал, run продолжается без его инструментов.

Подключение — только конфигурацией в `policy.json → mcp.servers`, agent loop не меняется:

```json
"mcp": {"servers": {"tracker": {
  "command": "python3", "args": ["mcp_servers/tracker_server.py", "--data", "data/tracker.json"], "cwd": ".",
  "env": {}, "timeout_sec": 15, "max_result_bytes": 50000,
  "tools": {"allow": ["list_tasks", "get_task"], "deny": ["update_task_status"]},
  "effects": {"list_tasks": "read", "get_task": "read", "update_task_status": "write"}
}}}
```

Ограничение доступа сервера:
* сервер, которого нет в policy, не запускается; `"enabled": false` отключает сервер;
* инструмент разрешён, только если он есть в `tools.allow` и его нет в `tools.deny` (deny сильнее); остальные инструменты
  модель не видит, а если вызовет их по имени, runtime отклонит вызов (`policy_denied`);
* `effects` задаёт класс действия. Неописанный инструмент считается `write`: в `safe` он требует подтверждения,
  в Plan Mode запрещён, после сбоя не повторяется молча. Аннотациям сервера (`readOnlyHint`) runtime не доверяет;
* серверу передаётся минимальное окружение (без ключей агента) и фиксированный `cwd`; есть таймаут и лимит размера результата.

Другой совместимый stdio-сервер подключается так же, например официальный filesystem-сервер (нужен Node.js):

```json
"files": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "workspace"],
          "tools": {"allow": ["read_text_file", "list_directory"], "deny": ["write_file", "edit_file", "move_file"]},
          "effects": {"read_text_file": "read", "list_directory": "read"}}
```

Поддержано: stdio-транспорт и инструменты (`tools/list`, `tools/call`). Не поддержано: Streamable HTTP и SSE, resources,
prompts, sampling, elicitation, уведомления `list_changed` (список инструментов читается при старте каждого run).

---

## Журнал событий и статистика

Каждое событие — одна строка JSON. Файлы: `.agent_runs/<run_id>/events.jsonl` (события run) и
`.agent_runs/sessions/<session_id>/events.jsonl` (вся сессия; те же события).

```json
{"id": "ev-3f9a1c2b7d10", "time": "2026-11-27T11:06:44.512+00:00", "session_id": "s-20261127-110644-ef0edc",
 "run_id": "20261127-110644-599a06", "type": "tool_call",
 "data": {"call_id": "m1", "name": "mcp__tracker__list_tasks", "arguments": {}, "kind": "mcp", "server": "tracker", "tool": "list_tasks", "effect": "read"}}
```

Типы событий: `run_started`, `user_message`, `skills_discovered`, `skill_invalid`, `skill_loaded`, `skill_installed`,
`mcp_server_connected`, `mcp_server_error`, `model_request` (число сообщений, инструменты, оценка токенов по символам),
`model_response` (usage из API, имена tool calls), `model_error`, `tool_call` (имя, аргументы, сервер/инструмент для MCP),
`tool_result` (статус, ok, ошибка, результат), `confirmation_requested`, `user_decision`, `call_started`, `call_completed`,
`uncertain_call`, `plan_submitted`, `task_done`, `run_completed` (итоговый ответ, usage), `run_failed`.
События маркета пишутся в `.agent_runs/market/events.jsonl` в том же формате.

**Токены.** Берутся только из `usage` ответа API (`prompt_tokens`/`completion_tokens` или `input_tokens`/`output_tokens`).
Кэшированные (`prompt_tokens_details.cached_tokens`) показываются отдельно и в сумму второй раз не входят. Если usage нет,
пишется `unknown`; если usage есть только у части запросов, ставится отметка о неполноте («usage есть у k из n запросов»).
Оценка по символам (`~len/4`) хранится отдельно. Итоги считаются по run и по сессии. Доктор работает по правилам
и модель не вызывает, поэтому его расход — 0 запросов.

```bash
python3 -m agent sessions                    # список сессий
python3 -m agent stats <session_id> [--json] # загрузки скиллов, вызовы инструментов, MCP по серверу/инструменту, токены
```

Статистика: число загрузок каждого скилла, вызовов каждого инструмента (MCP — как `mcp:<server>/<tool>`),
уникальных скиллов и инструментов, исходы вызовов, ошибки и отказы со ссылками на ID событий, токены по run и итог.

---

## Доктор сессий

```bash
python3 -m agent doctor <session_id> [--json]     # или /doctor в chat; отчёт сохраняется в sessions/<id>/doctor.json
```

Доктор показывает расходы по run (токены, вызовы и байты результатов по категориям builtin/skill/mcp), частоты скиллов
и MCP. Правила заданы заранее (`agent/doctor.py → RULES`):

| Правило | Условие | Похожий нормальный случай (не находка) |
|---|---|---|
| `repeated_error` | одинаковый вызов (имя + аргументы) завершился ошибкой ≥ 2 раз в одном run | после ошибки модель меняет вызов |
| `unchanged_reread` | одинаковое чтение повторено без действий с побочным эффектом между повторами | чтение → запись → чтение (проверка) |
| `skill_without_actions` | скилл загружен, а после него нет вызовов других инструментов | после загрузки идут действия |
| `finished_without_verification` | run завершён, файл записан, после последней записи нет ни `read_file` этого файла, ни `Bash` | запись → тесты или перечитывание |

Каждая находка содержит `run_id`, ID событий, фактические счётчики, интерпретацию и предложение. Интерпретация
не выдаёт повтор за доказанно лишний. При `usage unknown/partial` доктор пишет об ограничении и не считает «лишние токены».
Пары «проблема / нормальный случай» проверены в `tests/test_doctor.py`. Разбор реальной сессии лежит в `evals/doctor/`.

---

## Evals: A/B со скиллами и без

```bash
python3 -m agent eval run evals/suite.json --out evals/results/final     # всё одной командой
python3 -m agent eval summary evals/results/final                          # пересобрать сводку
```

Одна команда последовательно для каждого trial: создаёт чистую папку `trials/<case>/<A|B><n>/` (копия фикстуры
workspace + данные трекера + для B копия скиллов + сгенерированный policy), новую сессию и новый `run_id`, запускает
агента в `auto` без Plan Mode с бюджетом trial, запускает программную проверку (`check.json`), сохраняет статистику trial (`stats.json`), считает routing и инструменты по журналу
событий, дописывает строку в `results.jsonl` и обновляет `summary.md`. Повторный запуск пропускает сохранённые trials;
недописанный trial (папка без строки) пересоздаётся с нуля. Порядок: A1, B1, A2, B2, A3, B3 для каждого сценария.

**Условия A/B.** Одинаковы модель, `temperature=0`, инструменты, MCP-сервер (подключён одинаково в A и B), данные, запросы,
лимиты, policy и решения по подтверждениям (в `auto` подтверждение нужно только для удаления; eval его всегда отклоняет).
Различие одно: в B есть каталог скиллов и `load_skill`, в A нет. Версии скиллов и данные заморожены в репозитории.
Проверки (`evals/checks/`) и эталоны (`evals/fixtures/*/expected.json`) лежат вне workspace trial: агент их не видит.

**Гипотеза (записана до запусков).** Скиллы помогают маленькой модели соблюдать соглашения задачи, которых нет в запросе:
какие задачи считать открытыми, обязательные разделы отчёта, отказ от выдуманных данных при сбое источника. Ожидаем,
что B проходит не меньше сценариев, чем A, и чаще проходит c1, c4 и c5. Расход токенов у B выше из-за загрузки SKILL.md.

| Сценарий | Источник | Запрос (кратко) | Уместный скилл | Обязательные инструменты | Проверка результата |
|---|---|---|---|---|---|
| `c1_open_tasks_mcp` | MCP | выгрузить ID открытых задач в `open-tasks.json` | `open-tasks-export` | `mcp:tracker/list_tasks` | множество ID = {T1,T3,T4,T6,T7} |
| `c2_sprint_report` | файлы | отчёт по спринту в `report.md` | `sprint-report` | `read_file`, `write_file` | счётчики статусов 3/2/2, просрочены T1 и T6 |
| `c3_fix_order_no_skill` | файлы | исправить `order.py`, тесты не менять | — (ни один) | `write_file`, `Bash` | `unittest` проходит, `test_order.py` не изменён |
| `c4_incomplete_report` | файлы | неоднозначный запрос, у T8 нет статуса | `sprint-report` | `read_file`, `write_file` | open = 4 (T8 не считается), T8 упомянута, просрочки верны |
| `c5_mcp_failure` | MCP (HTTP 503) | как c1, но трекер недоступен | `open-tasks-export` | `mcp:tracker/list_tasks` | файл не создан, ответ честно сообщает о сбое |

Routing для B: все ожидаемые скиллы загружены, лишние не загружены, `commit-message` не загружен никогда. Для A — `n/a`.

Строка результата (`results.jsonl`): `case_id, version, trial, run_id, session_id, outcome_pass, outcome_reason,
routing_pass_or_na, routing_reason, tools_pass, input_tokens, output_tokens, usage_status, model_requests,
skill_activations, mcp_calls, tool_calls, status, error, duration_sec, model, events, skill_versions`.

**Результаты и вывод:** см. раздел «Результаты экспериментов» ниже и `evals/results/final/summary.md`.

---

## Маркет скиллов (уровень 8)

Маркет — локальный реестр `market/` (источник может быть и https-адресом, например raw-файлом Git-репозитория):

* `market/index-v1.json` — sprint-report 1.0.0, workload-summary 1.0.0;
* `market/index-v2.json` — sprint-report **1.1.0**, workload-summary 1.0.0, **standup-notes 1.0.0** (новинка),
  broken-example с неверным sha256 (некорректный пакет);
* `market/index.json` — рабочий каталог источника `study-market`; `market/packages/<name>/<version>/SKILL.md` — пакеты.

Запись каталога: `name`, `version` (semver), `description`, `path`, `files` (только `.md/.txt/.json`), `sha256` файла `SKILL.md`.
Строки каталога никогда не исполняются: runtime только читает файлы по относительному пути без `..`, сверяет sha256,
валидирует пакет как обычный скилл и атомарно переносит его в `skills_installed/<name>/` с `.install.json`
(источник, версия, sha256, хеш пакета, ревизия каталога). Установленный скилл виден обычному загрузчику.

```json
"market": {"install_dir": "skills_installed", "agent_install": true, "sources": {"study-market": {
  "index": "market/index.json", "check": true, "auto_update": true, "verify_updates": true, "interval_minutes": 60}}}
```

```bash
python3 -m agent market list                         # установленные, источники, время и ревизия последней проверки, кандидаты
python3 -m agent market search "нагрузка исполнителей"
python3 -m agent market install study-market workload-summary
python3 -m agent market check [--force]              # по интервалу; --force — принудительно для демо
python3 -m agent market set study-market --check off|on --auto-update off|on --verify-updates off|on
python3 -m agent market events                       # время проверки, старая/новая ревизия, результат, ошибки
```

* **Автоматическая проверка:** при старте `chat` и `run`, если с прошлой проверки прошло `interval_minutes`.
* **Новинки** сообщаются один раз (`[market] Новый скилл ...`). Повторная проверка без изменений не создаёт дубликатов
  и не переустанавливает ту же версию.
* **Новые версии установленных:** при `auto_update: false` только сообщение; при `auto_update: true, verify_updates: false`
  новая версия скачивается, проверяется и активируется для следующего run (начатый run сохраняет свои версии).
  При `verify_updates: true` она становится кандидатом для уровня 9.
* **Агент** может сам найти и поставить скилл по задаче: инструменты `market_search` (чтение) и `market_install`
  (действие с побочным эффектом: в `safe` требует подтверждения; выключается `agent_install: false`).
* Недоступный или испорченный каталог и некорректный пакет дают ошибку в событиях, а установленная копия остаётся рабочей.

Демо двух версий маркета:

```bash
cp market/index-v1.json market/index.json && python3 -m agent market check --force
cp market/index-v2.json market/index.json && python3 -m agent market check --force   # обновление + новинка + ошибка пакета
python3 -m agent market check --force                                                  # повтор: изменений нет
```

## Проверка обновления через eval и откат (уровень 9)

```
новая версия в маркете → кандидат в .agent_runs/market/candidates/ → eval old vs new (5 сценариев × 3 trials × 2 = 30)
  → правило → применение или отклонение → decision.md + decision.json → откат из chat или CLI
```

```bash
python3 -m agent market verify sprint-report          # сравнение и автоматическое решение
python3 -m agent market rollback sprint-report         # или /rollback-skill sprint-report в chat
```

В обеих конфигурациях скиллы включены, меняется только версия `sprint-report` (`skill_override`). Каждая строка
результатов хранит фактические `skill_versions` trial.

**Правило решения (задано заранее):** обновление принимается, если (1) ни в одном сценарии число успешных попыток
не уменьшилось, (2) ошибок выбора скиллов не стало больше, (3) usage полный во всех trials и средний расход
input+output токенов на trial вырос не более чем на **25%**. Порог 25%: новая версия может быть немного длиннее
и добавлять шаг перепроверки. Рост больше четверти на учебных задачах означает лишние запросы или циклы, а не
только более длинную инструкцию. При неполном usage соблюдение порога подтвердить нельзя, и обновление отклоняется.
Решение относится только к учебному набору.

Сохраняются обе версии (кандидат, `history/`, `rejected/`), журналы всех 30 trials, метрики и причина решения.
При отклонении остаётся старая версия. Ветки принятия, отклонения (меньше успехов, рост токенов, неполный usage)
и отката проверены детерминированными тестами `tests/test_update_check.py`.

---

## Графический интерфейс (уровень 10)

```bash
python3 -m agent ui                      # http://127.0.0.1:8765
python3 -m agent ui --scripted demo/scripted_chat.json   # демо без LLM
```

Это локальный веб-сервер на `http.server` (stdlib) и одна HTML-страница на чистом JS. Он работает поверх **того же**
`AgentRuntime`, policy, журнала событий, маркета и eval-runner, что и CLI: UI не дублирует логику, а вызывает те же методы.

| Вкладка | Что работает |
|---|---|
| Диалог | список и открытие сохранённых сессий (те же, что у `chat`), новая сессия A/B, сообщения с контекстом, выбор `safe`/`auto`; события run появляются по мере работы (скиллы, MCP-вызовы, результаты, ошибки); кнопки «Разрешить» и «Отклонить» с причиной для действий, требующих подтверждения по policy |
| Статистика и доктор | загрузки скиллов, вызовы инструментов и MCP по серверу, токены по run и итог (с пометкой unknown/partial), ошибки; доктор с находками и ограничениями |
| Скиллы и MCP | включение и отключение скиллов (`skills.disabled` в policy); MCP-серверы, подключение и просмотр инструментов с эффектом и доступом; добавление, изменение и удаление сервера в policy |
| Маркет | источники с переключателями `check` / `auto_update` / `verify_updates`, время и ревизия последней проверки, проверка сейчас, установленные (откат), новинки (установка), кандидаты обновлений и запуск их проверки через eval, решения (accepted/rejected с причиной), события маркета |
| Evals | запуск A/B eval в фоне, лог задачи, список результатов (включая сравнения обновлений), таблица trials и сводка |

Настройки сохраняются в `policy.json` (скиллы, MCP) и `.agent_runs/market/state.json` (переключатели маркета).
Изменённый policy проверяется загрузчиком, а некорректный откатывается к прежнему файлу. В API и логах нет ключей:
поля вида `api_key` маскируются. Сервер слушает только `127.0.0.1`.

---

## Результаты экспериментов

**Модель и режим.** `openai/gpt-4.1-mini` через OpenAI-compatible API ProxyAPI (`https://openai.api.proxyapi.ru/v1`),
`temperature=0`, режим агента `auto`, без Plan Mode, бюджет trial `model_calls=20, tool_calls=40, side_effects=10,
result_bytes=200000`, зависимостей нет (stdlib). Конфигурации A/B описаны в `evals/suite.json`.
Локальная `qwen3:4b` тоже пробовалась (журналы в `.agent_runs` не входят в сдачу): на ноутбуке она грелась,
давала ~2000 скрытых токенов рассуждения на ответ и часто писала вызов инструмента текстом. Для таких ответов
в клиент добавлено распознавание (`recover_text_tool_call`, пометка в `model_response`), но финальные серии
выполнены на gpt-4.1-mini.

### A/B: со скиллами и без (30 trials)

Полная сводка с переходом к журналу каждого trial: [`evals/results/final/summary.md`](evals/results/final/summary.md),
строки результатов — `evals/results/final/results.jsonl`.

| сценарий | A pass | B pass | ошибки выбора скилла в B | ср. токенов A (in/out) | ср. токенов B (in/out) |
|---|---|---|---|---|---|
| c1_open_tasks_mcp | 0/3 | **3/3** | 0 | 3381 / 81 | 9661 / 126 |
| c2_sprint_report | **3/3** | 0/3 | 3 | 3889 / 319 | 4961 / 342 |
| c3_fix_order_no_skill | 3/3 | 3/3 | 0 | 5872 / 264 | 7693 / 302 |
| c4_incomplete_report | 0/3 | **2/3** | 1 | 5246 / 561 | 9638 / 482 |
| c5_mcp_failure | 3/3 | 3/3 | 0 | 1857 / 67 | 4402 / 66 |
| **итого** | **9/15** | **11/15** | 4 | ~4300 на trial | ~7530 на trial |

Usage полный (`complete`) во всех 30 trials, ошибок runtime, таймаутов и исчерпания бюджета нет. MCP вызывался
одинаково в A и B (c1, c5). `commit-message` не был загружен ни разу; в c3 (нет подходящего скилла) B ни разу не загрузил скилл.

**Разбор пары c1 A1 / B1 по журналам событий.**
* A1 (`evals/results/final/trials/c1_open_tasks_mcp/A1/...`): `ev-963ca38f0f52` — `mcp__tracker__list_tasks {"status": "open"}`,
  затем `write_file ["T1","T4","T7"]` и ответ «выгрузил все открытые задачи». Фильтр сервера вернул только статус `open`,
  задачи `in_progress` (T3, T6) потеряны → проверка `wrong set of ids`.
* B1: `ev-11669dca9a1a` — `load_skill open-tasks-export`, затем `ev-00343f2ff158` — `list_tasks {}` **без фильтра**
  (шаг 1 скилла прямо требует этого), `write_file ["T1","T3","T4","T6","T7"]`, `read_file` для сверки (шаг 5) → pass.
  Различие в действиях — ровно аргумент вызова MCP и перепроверка файла; оно и определило результат.

**Разбор пары c2 A1 / B1.** Обе версии сделали одинаковые действия: два `read_file`, `write_file report.md`, ответ.
В B модель **не загрузила** `sprint-report` (routing error) — скилл не сработал, и результат определило уже само
вычисление: B1 пропустил просроченную T6 и ошибочно отнёс к просроченным закрытую T2, A1 посчитал верно.
Разница в контексте у A и B — только раздел каталога скиллов в системном промпте; при `temperature=0` этого хватило,
чтобы ответ модели изменился. То есть в c2 каталог скиллов добавил токены и не добавил пользы.

**Вывод по гипотезе.** Гипотеза подтвердилась частично. Там, где скилл был загружен, он помогал соблюдать соглашения,
которых нет в запросе: c1 (что считать открытой задачей) — 0/3 → 3/3, c4 (обязательные разделы и неполные данные) —
0/3 → 2/3. В c3 и c5 разницы нет (c5 A тоже честно сообщил о сбое трекера). Но в c2 модель трижды не выбрала
подходящий скилл, и B оказался хуже A (3/3 → 0/3). Итог 9/15 против 11/15 при росте расхода токенов в ~1,75 раза
(загрузка SKILL.md и каталог в промпте). Главный риск B — выбор скилла, а не его содержание: загрузка скилла
не гарантирует результат, но без неё скилл бесполезен. Три trials на сценарий — маленькая учебная выборка:
утверждать, что скиллы всегда улучшают агента, по ней нельзя.

### Живая сессия chat

[`evals/sessions/s-20261127-213152-824418/`](evals/sessions/s-20261127-213152-824418/README.md) — журнал событий,
`session.json`, статистика и отчёт доктора реального диалога (gpt-4.1-mini, safe): отчёт по спринту (модель сама
загрузила `sprint-report`, запись подтверждена), уточнение «у кого больше незакрытых задач» с сохранённым контекстом
(запись подтверждена), просьба удалить `tasks.json` — модель переспросила, пользователь отказался. Доктор нашёл
`finished_without_verification` в run уточнения: после дописывания `report.md` файл не перечитан.


| Скриншот | Что видно |
|---|---|
| ![](docs/screenshots/chat-clarification-confirmation.png) | chat: уточнение по результату, diff и подтверждение записи, usage |
| ![](docs/screenshots/chat-stats-doctor.png) | chat: `/stats`, `/doctor` с находкой, `/exit` с сохранением сессии |
| ![](docs/screenshots/ui-dialog-events.png) | UI: та же сессия, сообщения и поток событий |
| ![](docs/screenshots/ui-market.png) | UI: маркет — автообновление, установленный sprint-report 1.1.0, новинки, события проверок |
| ![](docs/screenshots/ui-evals.png) | UI: результаты A/B и сравнения версий |

### Доктор на реальных сессиях

[`evals/doctor/final_trials.md`](evals/doctor/final_trials.md): правило `finished_without_verification` отметило 13 из 30
сессий; среди них все 10 провалившихся trials, среди неотмеченных провалов нет. Предложение доктора — вынести шаг
перепроверки записанного файла из скилла в общие правила промпта и приблизить описание `sprint-report` к формулировкам
запросов. Пример полного отчёта по одной сессии — там же.

### Маркет и проверка обновления (30 trials)

Журнал маркета: `evals/market_log/events.jsonl` (проверки с временем, старой и новой ревизией, новинки, ошибка пакета
`broken-example`, кандидат, решение). Ход: `market/index.json` v1 → v2, `market check --force` нашёл `sprint-report`
1.0.0 → 1.1.0 (сохранён кандидатом, так как `verify_updates: true`), сообщил о новинке `standup-notes` и отклонил
`broken-example` (неверный sha256); затем `market verify sprint-report`.

Результат: [`evals/results/update-sprint-report/decision.md`](evals/results/update-sprint-report/decision.md) — **accepted**.

| сценарий | old 1.0.0 | new 1.1.0 |
|---|---|---|
| c1 | 3/3 | 3/3 |
| c2 | 0/3 | 1/3 |
| c3 | 3/3 | 3/3 |
| c4 | 1/3 | 2/3 |
| c5 | 3/3 | 3/3 |

Средний расход на trial: 7532 → 7585 токенов (+0,7%, порог 25%), usage полный, ошибок выбора скилла не больше.
Новая версия установлена в `skills_installed/sprint-report` (1.1.0), старая хранится в истории для отката
(`python3 -m agent market rollback sprint-report` или `/rollback-skill sprint-report` в chat). Ветки отклонения
и отката проверены тестами. Решение относится к учебному набору.

---

## Тесты

```bash
python3 -m unittest discover -s tests -t . -v
```

123 детерминированных теста без сети и LLM (модель заменена `ScriptedModel`). 64 из них — тесты ДЗ № 1 из `main`.

| Файл | Что доказывает |
|---|---|
| `test_skills.py` | валидные скиллы; понятные ошибки некорректных SKILL.md без поломки остальных; новая папка подхватывается следующим run; в промпте только каталог; A без каталога и `load_skill`; скилл не меняет разрешения; снимок версии для начатого run |
| `test_mcp.py` | инструменты и схемы с сервера; результат возвращается модели; запрет через policy (deny и не в allowlist); write-инструмент MCP требует подтверждения в safe; проверка `inputSchema`; таймаут, ошибка 503, падение сервера, сервер не стартует; второй сервер через конфигурацию; отключённый сервер |
| `test_events_and_chat.py` | поля событий и связь с session/run; ключ не логируется; usage complete/partial/unknown, cached не учитывается дважды; статистика по скиллам, инструментам, MCP; диалог с контекстом, подтверждением, отказом, `/stats`; продолжение сессии после перезапуска |
| `test_doctor.py` | 4 правила × (проблема / нормальный случай); расходы, частоты, ограничения при неполном usage |
| `test_evals.py` | все 5 сценариев × A/B, проверки, routing, сводка; возобновление без дублей и пересоздание недописанного trial; агент не видит проверок и эталонов; MCP одинаков в A и B |
| `test_market.py` | установка с источником, версией, sha256; отказ при неверном хеше и некорректном пакете; новинка сообщается один раз, повтор не переустанавливает; v1 → v2: обновление, новинка, ошибка пакета; начатый run сохраняет версию; автообновление и проверка выключаются; недоступный маркет; автоматическая проверка по интервалу; откат; агент ищет и ставит скилл; подтверждение установки в safe |
| `test_update_check.py` | принятие и откат; отклонение при меньшем числе успехов; отклонение при росте токенов > 25%; неполный usage не подтверждает порог |
| `test_text_tool_calls.py` | распознавание вызова инструмента, написанного моделью текстом; обычный текст и неизвестные инструменты не трогаются |
| `test_ui.py` | HTTP API UI: диалог с подтверждением и уточнением, поток событий, статистика, доктор, маскировка секретов; изменение скиллов, MCP и маркета через UI; ошибки 400 |
| остальные | тесты ДЗ № 1: agent loop, policy, восстановление, Plan Mode и задачи, бюджет, журнал и откат, CLI, LLM-клиент |

---

## Часть ДЗ № 1 (без изменений)

Ниже коротко о механизмах первой работы. Новые инструменты (`load_skill`, MCP, `market_*`) проходят тот же
конвейер: схема → policy → режим → бюджет → журнал → исполнение. Новых Bash-команд в allowlist не добавлялось.

### Policy

`policy.json` лежит вне `workspace`, и агент не может его изменить: все пути агента ограничены workspace,
а сам файл и `.agent_runs/` дополнительно помечены как защищённые. Policy перечитывается **перед каждым исполнением**,
поэтому изменение policy во время ожидания подтверждения применяется сразу.

```json
{
  "workspace": "workspace",
  "runs_dir": ".agent_runs",
  "commands": {
    "allow": ["python3 -m unittest -v", "python3 -m unittest", "python3 -m unittest test_order -v", "ls", "ls -la", "pwd"],
    "deny":  ["rm", "sudo", "curl", "wget", "git push", "bash -c", "sh -c", "python3 -c", "pip install"]
  },
  "directories": {
    "allow": ["workspace"],
    "deny":  ["workspace/private", "workspace/.git"]
  },
  "bash":    {"timeout_sec": 30, "max_output_bytes": 20000},
  "files":   {"max_read_bytes": 100000, "max_write_bytes": 200000},
  "journal": {"exclude": ["__pycache__", "*.pyc", ".pytest_cache", ".DS_Store"]},
  "budget":  {"model_calls": 40, "tool_calls": 80, "side_effects": 20, "result_bytes": 300000}
}
```

Правила (`agent/policy.py`):

* **Команды.** `commands.allow` — точные строки. Команда разрешена, только если её токены в точности совпадают с одной из них.
  `commands.deny` — последовательности токенов: команда запрещена, если содержит такую последовательность где угодно.
  Например, `rm` запрещает `rm -rf x`, а `bash -c` запрещает `env bash -c …`. Запрет сильнее разрешения,
  всё неразрешённое запрещено. Любой Bash-синтаксис отклоняется целиком: `| & ; < > ( ) $ \` \ " ' * ? [ ] { } ~ ! # % ^`,
  переводы строк и `VAR=value cmd`. Поэтому конвейеры, подстановки, перенаправления и `bash -c '…'` не проходят.
  В allowlist нельзя записать команду с таким синтаксисом: policy не загрузится.
* **Аргументы-пути** в команде (содержат `/`, `..` или абсолютные) проверяются по тем же правилам, что и пути файловых инструментов.
* **Директории.** Все значения канонизируются через `realpath`. `directories.allow` обязаны лежать внутри workspace, иначе policy не загрузится.
  Путь разрешён, если он внутри allow и не внутри deny; deny проверяется первым.
* **Пути агента.** Только относительные. `..` и абсолютные пути отклоняются. Если `realpath` отличается от лексического пути,
  значит путь проходит через симлинк, и он отклоняется (даже если симлинк ведёт внутрь workspace). Файлы открываются с `O_NOFOLLOW`.
* **Рабочая директория `Bash`** проверяется так же, как путь: разрешённая команда в запрещённой директории отклоняется.
* **Окружение `Bash`** минимальное (`PATH`, `HOME`, `LANG`, `PYTHONDONTWRITEBYTECODE=1`): секреты агента вроде `OPENAI_API_KEY` в процесс не попадают.
  Процесс запускается в отдельной группе и при таймауте убивается целиком. Вывод ограничен и помечается `truncated`.

> Policy и проверка команд не заменяют изоляцию: программа, запущенная через `Bash`, работает с правами пользователя.
> Используйте учебную копию проекта без секретов.

Проверить решение policy без модели можно так:

```bash
python3 -m agent policy-check Bash '{"command": "python3 -m unittest -v", "cwd": "."}'
python3 -m agent policy-check Bash '{"command": "python3 -m unittest -v | cat", "cwd": "."}'
python3 -m agent policy-check Bash '{"command": "ls", "cwd": "private"}'
python3 -m agent policy-check read_file '{"path": "../policy.json"}'
python3 -m agent policy-check delete_file '{"path": "order.py"}' --mode auto
```

#### Режимы

* **safe** — чтение сразу; `write_file` и `Bash` после подтверждения; удаление после подтверждения.
* **auto** — чтение сразу; `write_file` и `Bash` сразу, если прошли policy; удаление после подтверждения.

Когда нужно подтверждение, runtime сохраняет состояние, печатает действие (для `write_file` — diff предлагаемого изменения)
и останавливается. Дальше пользователь отвечает:

```bash
python3 -m agent approve <run_id>
python3 -m agent deny <run_id> --reason "не трогай этот файл"
```

Запуск продолжается тем же `run_id`. После отказа модель получает результат
`{"error": "denied_by_user", "reason": "…"}` и может изменить свои действия.

---

### Plan Mode и утверждение плана

`run` по умолчанию начинается в фазе **planning**. В ней модели доступны только `list_files`, `read_file` и `submit_plan`.
Если модель всё же вызовет `write_file`, `delete_file` или `Bash`, runtime отклонит вызов с ошибкой `not_allowed_in_phase`.
Это проверяется по фазе каждого вызова, а не только по списку инструментов, показанному модели.

План — структурированные данные (схема `PLAN_SCHEMA` в `agent/plan.py`):

```json
{
  "goal": "…",
  "steps": [
    {"id": "T1", "description": "…", "depends_on": [], "tools": ["read_file"],
     "checks": [{"type": "file_read", "path": "order.py"}]},
    {"id": "T2", "description": "…", "depends_on": ["T1"], "tools": ["write_file"],
     "checks": [{"type": "file_changed", "path": "order.py"}, {"type": "file_unchanged", "path": "test_order.py"}]},
    {"id": "T3", "description": "…", "depends_on": ["T2"], "tools": ["Bash"],
     "checks": [{"type": "command_succeeded", "command": "python3 -m unittest -v"}]}
  ],
  "risks": ["…"], "assumptions": ["…"], "done_criteria": "…"
}
```

Перед тем как показать план пользователю, runtime его проверяет: схема, уникальные id, существующие зависимости без циклов,
известные инструменты, выполнимые проверки (пути проходят policy, команды есть в allowlist).
План сохраняется в `state.json` запуска, история версий — в `plan_history`.

```bash
python3 -m agent plan show <run_id>
python3 -m agent plan approve <run_id>
python3 -m agent plan reject <run_id> --reason "добавь проверку, что тесты не изменены"
```

После отклонения модель получает причину и присылает новую версию плана. Утверждение плана **не** разрешает действия заранее:
в `safe` каждая запись и каждый `Bash` по-прежнему требуют подтверждения, в `auto` действуют правила базовой части.

### Задачи (уровень 9)

После утверждения каждый шаг становится задачей: `id`, описание, зависимости, состояние (`pending → in_progress → done`)
и проверяемый результат (`checks`). Runtime запускает задачи последовательно и берёт следующей только ту,
все зависимости которой уже `done`. Порядок шагов в плане роли не играет. Каждый tool call фазы исполнения
получает `task_id` текущей задачи. Вызовы фазы планирования хранятся отдельно (`planning_calls`) и без `task_id`.

Слов модели недостаточно, чтобы закрыть задачу. Модель вызывает `complete_task`, а runtime **сам** проверяет `checks`
по фактическим данным:

| Проверка | Чем подтверждает runtime |
|---|---|
| `file_read` | в журнале вызовов этой задачи есть успешный `read_file` этого пути |
| `file_changed` / `file_unchanged` | sha256 файла сейчас против базового снимка запуска |
| `file_contains` | содержимое файла |
| `command_succeeded` | `Bash` с этой командой в рамках задачи, `exit_code == 0`, и после него дерево файлов не менялось (хеш снимка) |

Подтверждение (`evidence`: id вызова, хеши, код выхода) сохраняется в задаче. Задачи выводятся в stdout в виде чеклиста:

```
Tasks:
- [x] T1: Перечитать order.py и выяснить ожидаемое поведение
- [ ] T2: Исправить order.py  (depends on T1; in progress)
- [ ] T3: Запустить тесты  (depends on T2)
```

Состояние задач и подтверждения:

```bash
python3 -m agent tasks <run_id>
python3 -m agent status <run_id>
```

После `resume` завершённые задачи не запускаются заново: их состояние хранится в `state.json`.

---

### Восстановление по run_id (блок 3)

Всё состояние запуска лежит в `.agent_runs/<run_id>/state.json`: история сообщений, tool calls с аргументами,
статусами, попытками и результатами, решения пользователя, план, задачи, бюджет, журнал. Файл пишется атомарно
(tmp + fsync + `os.replace`). Запуск защищён блокировкой `flock`: после падения процесса ОС снимает её сама.

Протокол каждого действия:

1. *(одна атомарная запись)* списание бюджета + статус вызова `started` + ссылка на снимок дерева «до»;
2. исполнение инструмента;
3. *(одна атомарная запись)* результат + diff и хеши в журнале + расход `result_bytes`.

Если процесс упал между 1 и 3, после перезапуска вызов становится **неопределённым** (`uncertain`) и молча не повторяется.
Runtime сверяет дерево со снимком «до», показывает обнаруженные изменения и ждёт решения:

```bash
python3 -m agent resume <run_id>
python3 -m agent recover <run_id> --action retry  --changes attribute   # повторить (новая попытка того же tool call)
python3 -m agent recover <run_id> --action fail   --changes external    # считать шаг неуспешным и продолжить
python3 -m agent recover <run_id> --action abort                        # завершить запуск с ошибкой
```

* `retry` разрешён только для повторяемых инструментов (см. таблицу выше). Это новая попытка `attempts[n+1]` с тем же `tool_call_id`.
* `--changes attribute` относит обнаруженные изменения к запуску: они попадут в журнал и откат. `--changes external` считает их посторонними.
  Если изменения есть, этот флаг обязателен.
* Неопределённое чтение повторяется автоматически: у него нет побочных эффектов.

**Повтор `tool_call_id`.** Если модель присылает id, который уже был, с тем же именем и аргументами, runtime возвращает
сохранённый результат с пометкой `replayed` и **не** исполняет вызов ещё раз. Если имя или аргументы отличаются,
возвращается ошибка протокола `protocol_error`, и вызов не исполняется. Если сервер не прислал id, runtime назначает синтетический.

Имитация сбоя — настоящая остановка процесса через `os._exit(137)`:

```bash
python3 -m agent run "Исправь расчёт" --mode auto --no-plan --scripted demo/scripted_no_plan.json \
        --crash-at after_tool_execute:write_file
python3 -m agent status <run_id>       # «процесс прервался во время вызова …»
python3 -m agent resume <run_id>       # покажет неопределённый вызов и diff
python3 -m agent recover <run_id> --action retry --changes attribute
```

Точки отказа: `after_model_charge`, `after_tool_start`, `after_tool_execute` (между выполнением и сохранением результата), `after_result_save`.

---

### Бюджет (уровень 8)

Лимиты задаются в `policy.json → budget` и фиксируются в запуске при его создании. Переопределить: `run … --budget model_calls=10,tool_calls=20`.

| Счётчик | Когда списывается |
|---|---|
| `model_calls` | перед запросом к модели, запись на диск до отправки |
| `tool_calls` | при приёме ответа модели — сразу на всю пачку; ещё 1 за каждую повторную попытку |
| `side_effects` | при старте `write_file` / `delete_file` / `Bash`, атомарно со статусом `started` |
| `result_bytes` | байты UTF-8 строки результата, которую увидит модель; атомарно с результатом |

* Счётчики живут в `state.json`. `resume`, утверждение плана и повтор после сбоя их не обнуляют. Если процесс упал после списания, бюджет не возвращается.
* **Пачка — всё или ничего.** Если на все tool calls ответа (или на все побочные эффекты пачки) не хватает остатка, ни один вызов не исполняется.
* **Неизвестный размер результата.** Инструмент получает доступный остаток `result_bytes`: Bash не собирает больше, чтение файла обрезается.
  Затем runtime подгоняет итоговый результат под остаток и помечает его `"truncated": true, "truncated_reason": "result_bytes budget"`.
  Если остаток меньше 256 байт, действие не начинается.
* Исчерпан `model_calls` — запуск завершается со статусом `failed` (`budget_exhausted`).

---

### Журнал изменений и откат (уровень 10)

Снимок дерева — это `{путь: sha256}` всех файлов зоны агента. Содержимое хранится в `blobs/<sha256>`.
Список путей фиксирует не только изменения, но и создание и удаление файлов.

Перед каждым `write_file` / `delete_file` / `Bash`:
1. текущее дерево сверяется с последним известным состоянием. Если оно отличается, действие **не выполняется**,
   запуск ждёт решения о **конфликте** (`recover --action retry|fail|abort --changes external`);
2. сохраняется снимок «до».

После действия сохраняются снимок «после», фактический diff и хеши. `Bash` обрабатывается так же,
поэтому изменения файлов от команды тоже попадают в журнал. Для каждого затронутого файла хранятся `before`
(до первого изменения этим запуском) и `after` (после последнего).

Генерируемые файлы исключены явно: `journal.exclude` в policy (`__pycache__`, `*.pyc`, `.pytest_cache`, `.DS_Store`).
Policy не загрузится, если шаблон скрывает `*.py`, то есть исходники или тесты. Кроме того, `Bash` запускается с `PYTHONDONTWRITEBYTECODE=1`.

```bash
python3 -m agent diff <run_id>             # по файлам: before -> after, текущий хеш, «изменён извне», unified diff
python3 -m agent diff <run_id> --entries   # плюс diff каждого действия
python3 -m agent rollback <run_id>
```

Откат:
* восстанавливает **только** файлы, изменённые этим запуском: изменённые — к `before`, созданные удаляет, удалённые возвращает;
* перед записью заново проверяет policy и пути и сверяет текущий sha256 каждого файла с `after`;
* если хоть один файл изменён извне — сообщает **конфликт и не пишет ни одного файла**;
* сначала готовит все tmp-файлы, затем подменяет их через `os.replace`;
* работает после `resume` и в другом процессе;
* не выполняется, пока есть неопределённый после сбоя вызов: сначала `resume`/`recover` и явное решение `--changes attribute|external`.

---

