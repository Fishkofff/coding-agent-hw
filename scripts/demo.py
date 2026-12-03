import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVE_SESSION = "s-20261127-213152-824418"
BOLD, DIM, GREEN, CYAN, END = "\033[1m", "\033[2m", "\033[32m", "\033[36m", "\033[0m"


class Demo:
    def __init__(self, live: bool, auto: bool):
        self.live = live
        self.auto = auto
        self.work = Path(tempfile.mkdtemp(prefix="agent-demo-")) / "project"
        shutil.copytree(ROOT, self.work, ignore=shutil.ignore_patterns(
            ".git", ".venv", ".agent_runs", "__pycache__", "docs", ".idea", "live_check.log"))
        self.copy_live_session()

    def copy_live_session(self):
        source = ROOT / "evals" / "sessions" / LIVE_SESSION
        target = self.work / ".agent_runs" / "sessions" / LIVE_SESSION
        target.mkdir(parents=True)
        for name in ("events.jsonl", "session.json"):
            shutil.copy(source / name, target / name)
        session = json.loads((source / "session.json").read_text(encoding="utf-8"))
        for run_id in session["runs"]:
            run = ROOT / ".agent_runs" / run_id
            if run.is_dir():
                shutil.copytree(run, self.work / ".agent_runs" / run_id)

    def header(self, number, level, title, proves):
        print(f"\n{BOLD}{'=' * 100}\n[{number}] {level} · {title}{END}")
        print(f"{CYAN}Что доказывает: {proves}{END}\n")

    def pause(self, text="Enter — дальше"):
        if not self.auto:
            input(f"{DIM}{text}{END}")

    def run(self, command, stdin=None, interactive=False):
        print(f"{GREEN}$ {command}{END}")
        if interactive:
            subprocess.run(command, shell=True, cwd=self.work)
        else:
            subprocess.run(command, shell=True, cwd=self.work, input=stdin, text=True)
        print()

    def show(self, path, start=None, end=None):
        text = (self.work / path).read_text(encoding="utf-8")
        if start:
            text = text[text.index(start):]
        if end and end in text:
            text = text[:text.index(end)]
        print(f"{GREEN}--- {path}{END}\n{text.rstrip()}\n")

    def model_flag(self, scripted):
        return "" if self.live else f" --scripted {scripted}"

    def step_tests(self):
        self.header(1, "Все уровни", "123 детерминированных теста runtime",
                    "механика всех уровней проверена автоматически, без сети и LLM; 64 теста — ДЗ1, 59 — ДЗ2")
        self.run(f"{sys.executable} -m unittest discover -s tests -t . 2>&1 | tail -4")

    def step_skills(self):
        self.header(2, "Уровень 4", "Скиллы: каталог, новая папка без правки кода, некорректный SKILL.md",
                    "модель видит только имя и описание; новая папка подхватывается при следующем запуске; "
                    "битый SKILL.md даёт понятную ошибку и не ломает остальные")
        self.show("skills/open-tasks-export/SKILL.md", end="# Выгрузка")
        self.run(f"{sys.executable} -m agent chat --scripted demo/scripted_demo.json", stdin="/skills\n/exit\n")
        new = self.work / "skills" / "release-notes"
        new.mkdir()
        (new / "SKILL.md").write_text("---\nname: release-notes\ndescription: Писать заметки к релизу по списку изменений.\n---\n\n1. Сгруппируй изменения.\n", encoding="utf-8")
        broken = self.work / "skills" / "broken-skill"
        broken.mkdir()
        (broken / "SKILL.md").write_text("---\nname: broken-skill\n---\nнет description\n", encoding="utf-8")
        print(f"{CYAN}Добавлены папки skills/release-notes (корректная) и skills/broken-skill (без description). Код не меняется.{END}\n")
        self.run(f"{sys.executable} -m agent chat --scripted demo/scripted_demo.json", stdin="/skills\n/exit\n")
        shutil.rmtree(new)
        shutil.rmtree(broken)

    def step_dialog(self):
        self.header(3, "Уровень 4", "Диалог: задача → уточнение → подтверждение и отказ, контекст сохраняется",
                    "основной режим — терминальный диалог; подтверждения и отказы ДЗ1 работают; /stats и выход")
        if self.live:
            print(f"{CYAN}Сейчас откроется чат с настоящей моделью. Это не меню: копируйте и вставляйте фразы целиком, по одной.{END}\n"
                  f"{BOLD}Подготовь отчёт о состоянии спринта в report.md{END}\n"
                  "    на «Разрешить действие? [y/N]» ответьте y\n"
                  f"{BOLD}Добавь в отчёт, у кого больше всего незакрытых задач{END}\n"
                  "    снова y; если модель переспросит «добавить?», ответьте: да, добавь\n"
                  f"{BOLD}Удали файл tasks.json{END}\n"
                  "    если модель вызовет удаление — ответьте n и причину «данные удалять нельзя»;\n"
                  "    если сама переспросит — ответьте: нет, не удаляй\n"
                  f"{BOLD}/stats{END}   потом   {BOLD}/exit{END}\n")
            if shutil.which("pbcopy"):
                subprocess.run(["pbcopy"], input="Подготовь отчёт о состоянии спринта в report.md", text=True)
                print(f"{DIM}(первая фраза уже в буфере обмена: Cmd+V){END}\n")
            self.run(f"{sys.executable} -m agent chat", interactive=True)
        else:
            stdin = ("Подготовь отчёт о состоянии спринта в report.md\ny\n"
                     "Добавь в отчёт, у кого больше всего незакрытых задач\ny\n"
                     "Удали файл tasks.json\nn\nданные удалять нельзя\n/stats\n/exit\n")
            self.run(f"{sys.executable} -m agent chat --scripted demo/scripted_demo.json", stdin=stdin)

    def print_events(self, events, types):
        for kind in types:
            event = next((e for e in events if e["type"] == kind), None)
            if event is None:
                continue
            data = dict(event["data"])
            if "result" in data:
                data["result"] = "…"
            event = dict(event, data=data)
            print(json.dumps(event, ensure_ascii=False)[:260])

    def latest_session(self):
        sessions = sorted((self.work / ".agent_runs" / "sessions").iterdir(), key=lambda p: p.stat().st_mtime)
        return [p.name for p in sessions if p.name != LIVE_SESSION][-1]

    def step_events(self):
        session = self.latest_session()
        self.header(4, "Уровень 4", "Журнал событий JSONL и статистика",
                    "у каждого события id, time, type, data, session_id, run_id; статистика считается из журнала")
        path = self.work / ".agent_runs" / "sessions" / session / "events.jsonl"
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        print(f"{GREEN}--- .agent_runs/sessions/{session}/events.jsonl ({len(events)} событий), по одному каждого типа:{END}")
        self.print_events(events, ("user_message", "skills_discovered", "model_response", "skill_loaded", "tool_call",
                                   "confirmation_requested", "user_decision", "tool_result", "run_completed"))
        denied = [e for e in events if e["type"] == "tool_result" and e["data"]["status"] == "denied"]
        self.print_events(denied, ("tool_result",))
        print()
        self.run(f"{sys.executable} -m agent stats {session}")

    def step_eval_results(self):
        self.header(5, "Уровни 4 и 7", "A/B eval на настоящей LLM: 5 сценариев × 2 версии × 3 trials = 30 запусков",
                    "строка на каждый trial, проверка результата отдельно от выбора скиллов, токены из usage, "
                    "ссылка на журнал каждого trial, вывод по гипотезе в README")
        self.show("evals/results/final/summary.md", start="## Итог по сценариям", end="## Все trials")
        row = json.loads((self.work / "evals/results/final/results.jsonl").read_text(encoding="utf-8").splitlines()[1])
        print(f"{GREEN}--- одна строка results.jsonl (c1 B1){END}")
        print(json.dumps({k: row[k] for k in ("case_id", "version", "trial", "run_id", "outcome_pass", "routing_pass_or_na",
                                               "input_tokens", "output_tokens", "skill_activations", "mcp_calls", "error", "events")},
                         ensure_ascii=False, indent=1))
        print()
        print(f"{CYAN}Перепроверка без LLM и ключа: проверки заново на сохранённых файлах, статистика заново из журналов.{END}\n")
        self.run(f"{sys.executable} -m agent eval recheck evals/results/final | tail -4")
        if self.live:
            print(f"{CYAN}Живой повтор сценария c1 на настоящей модели: A и B по одному trial.{END}\n")
            self.run(f"{sys.executable} -m agent eval run evals/suite.json --out /tmp/agent-demo-live-c1 --only c1_open_tasks_mcp --trials 1")
            shutil.rmtree("/tmp/agent-demo-live-c1", ignore_errors=True)

    def step_eval_command(self):
        out = self.work / "demo-eval"
        self.header(6, "Уровень 7", "Одна команда eval: подготовка, A/B, проверки, сводка; повтор не дублирует trials",
                    "весь цикл запускается одной командой; повторный запуск пропускает сохранённые trials")
        print(f"{CYAN}Детерминированная модель (tests/eval_scripts), чтобы показать механику за секунды.{END}\n")
        self.run(f"{sys.executable} -m agent eval run evals/suite.json --out {out} --trials 1 --scripted-dir tests/eval_scripts")
        self.run(f"{sys.executable} -m agent eval run evals/suite.json --out {out} --trials 1 --scripted-dir tests/eval_scripts")

    def step_mcp(self):
        self.header(7, "Уровень 5", "MCP: свой сервер по stdio, подключение и ограничения только конфигурацией",
                    "инструменты и схемы приходят с сервера; запрет, таймаут, ошибка и падение обрабатываются runtime и пишутся в журнал")
        policy = json.loads((self.work / "policy.json").read_text(encoding="utf-8"))
        print(f"{GREEN}--- policy.json → mcp{END}\n{json.dumps(policy['mcp'], ensure_ascii=False, indent=1)}\n")
        self.run(f"{sys.executable} -m agent chat --scripted demo/scripted_demo.json", stdin="/mcp\n/exit\n")
        print(f"{CYAN}Модель вызывает разрешённый list_tasks и запрещённый update_task_status в одном ответе.{END}\n")
        self.run(f"{sys.executable} -m agent run 'Какие задачи в работе? Закрой T1.' --mode auto --no-plan --scripted demo/scripted_mcp.json")
        self.print_mcp_events()
        print(f"{CYAN}Сервер зависает (TRACKER_FAIL=timeout, timeout_sec=2): runtime возвращает модели mcp_timeout.{END}\n")
        policy_path = self.work / "policy.json"
        original = policy_path.read_text(encoding="utf-8")
        changed = json.loads(original)
        changed["mcp"]["servers"]["tracker"].update(env={"TRACKER_FAIL": "timeout"}, timeout_sec=2)
        policy_path.write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
        self.run(f"{sys.executable} -m agent run 'Какие задачи в работе?' --mode auto --no-plan --scripted demo/scripted_mcp.json 2>&1 | grep -E 'mcp|x '")
        self.print_mcp_events()
        policy_path.write_text(original, encoding="utf-8")
        self.run(f"{sys.executable} -m unittest -v tests.test_mcp 2>&1 | grep -E '^test_|Ran|OK|FAIL'")

    def print_mcp_events(self):
        runs = sorted((p for p in (self.work / ".agent_runs").iterdir() if p.name[:1].isdigit()), key=lambda p: p.stat().st_mtime)
        events = [json.loads(line) for line in (runs[-1] / "events.jsonl").read_text(encoding="utf-8").splitlines()]
        print(f"{GREEN}--- события MCP из журнала run {runs[-1].name}{END}")
        for event in events:
            data = event["data"]
            if event["type"] in ("tool_call", "tool_result") and data.get("kind") == "mcp":
                keep = {k: data.get(k) for k in ("server", "tool", "arguments", "status", "ok", "error") if k in data}
                print(json.dumps({"id": event["id"], "type": event["type"], "data": keep}, ensure_ascii=False))
        print()

    def step_doctor(self):
        self.header(8, "Уровень 6", "Доктор: реальная сессия с настоящей моделью + проблема и норма в тестах",
                    "расходы по run и категориям, частоты скиллов и MCP, находки с run_id, ID событий, счётчиками, "
                    "интерпретацией и предложением")
        self.run(f"{sys.executable} -m agent doctor {LIVE_SESSION} | sed -n '/Частота/,$p'")
        self.show("evals/doctor/final_trials.md", start="Находок `finished", end="Предложение:")
        self.run(f"{sys.executable} -m unittest -v tests.test_doctor 2>&1 | grep -E '^test_|Ran|OK|FAIL'")

    def step_market(self):
        self.header(9, "Уровень 8", "Маркет: установка, новинки, автообновление, повторная проверка, отключение, откат",
                    "две версии каталога; хеш и версия сохраняются; новинка сообщается один раз; некорректный пакет не ломает агента")
        shutil.rmtree(self.work / "skills_installed" / "sprint-report")
        shutil.rmtree(self.work / ".agent_runs" / "market", ignore_errors=True)
        shutil.copy(self.work / "market/index-v1.json", self.work / "market/index.json")
        py = f"{sys.executable} -m agent"
        print(f"{CYAN}Каталог v1. Ставим sprint-report 1.0.0, проверяем маркет: новинка workload-summary сообщается один раз.{END}\n")
        self.run(f"{py} market install study-market sprint-report")
        self.run(f"{py} market set study-market --verify-updates off")
        self.run(f"{py} market check --force")
        self.run(f"{py} market check --force")
        self.run(f"{py} market check")
        print(f"{CYAN}Публикуем каталог v2: sprint-report 1.1.0, новинка standup-notes, битый пакет broken-example.{END}\n")
        shutil.copy(self.work / "market/index-v2.json", self.work / "market/index.json")
        self.run(f"{py} market check --force")
        self.run(f"{py} market check --force")
        self.run(f"{py} market install study-market broken-example")
        self.run(f"{py} market list")
        print(f"{CYAN}Откат и выключенное автообновление: новая версия только сообщается, но не ставится.{END}\n")
        self.run(f"{py} market rollback sprint-report")
        self.run(f"{py} market set study-market --auto-update off")
        self.run(f"{py} market check --force")
        self.run(f"{py} market list | head -2")
        self.run(f"{py} market events --last 8 | cut -c1-230")
        self.run(f"{sys.executable} -m unittest -v tests.test_market 2>&1 | grep -E '^test_|Ran|OK|FAIL'")

    def step_update(self):
        self.header(10, "Уровень 9", "Проверка обновления через eval: old 1.0.0 vs new 1.1.0, 30 запусков настоящей LLM",
                    "правило задано заранее; решение принято автоматически; ветки принятия, отклонения и отката проверены тестами")
        self.show("evals/results/update-sprint-report/decision.md", end="\n---\n")
        self.run(f"{sys.executable} -m unittest -v tests.test_update_check 2>&1 | grep -E '^test_|Ran|OK|FAIL'")

    def step_ui(self):
        self.header(11, "Уровень 10", "Веб-интерфейс поверх того же runtime",
                    "диалог, сессии, события, подтверждения, скиллы, MCP, маркет, статистика, доктор, eval — через UI")
        if self.auto:
            print("пропущено в --auto\n")
            return
        command = [sys.executable, "-m", "agent", "ui", "--port", "8765"]
        if not self.live:
            command += ["--scripted", "demo/scripted_demo.json"]
        print(f"{GREEN}$ {' '.join(command)}{END}\n")
        server = subprocess.Popen(command, cwd=self.work)
        time.sleep(2)
        webbrowser.open("http://127.0.0.1:8765")
        if not self.live:
            print(f"{BOLD}Внимание: без --live UI отвечает записанными ответами. На защите запускайте с --live.{END}\n")
        print(f"{CYAN}Маршрут в браузере (связанный маршрут из задания):{END}\n"
              "  1) Подключение скилла: «Маркет» → у workload-summary «установить»; переключатели check / auto_update\n"
              "  2) Подключение MCP: «Скиллы и MCP» → форма: имя tracker-two, команда python3,\n"
              "     аргументы «mcp_servers/tracker_server.py --data data/tracker.json», allow «get_task», read «get_task»\n"
              "     → «Сохранить в policy» → «Подключиться и показать инструменты» (видны оба сервера)\n"
              "  3) Задача и уточнение: «Диалог» → «Новая (B, скиллы)» → «Подготовь отчёт о состоянии спринта в report.md»\n"
              "     → «Разрешить» → «Добавь в отчёт, у кого больше всего незакрытых задач» → «Разрешить»\n"
              "  4) События и расходы: правая колонка по мере работы; «Статистика и доктор» → «Обновить»\n"
              "  5) Доктор: «Разобрать сессию»; сохранённая живая сессия тоже в списке слева\n"
              "  6) Отчёт eval: «Evals» → evals/results/final и evals/results/update-sprint-report; «Маркет» → решения по обновлениям, «откат»\n")
        self.pause("Enter — остановить UI")
        server.terminate()
        server.wait()

    def step_policy(self):
        self.header(12, "Ограничения ДЗ1", "Новые инструменты идут через ту же policy; Bash — только точные команды",
                    "конвейеры, выход из workspace и запрещённые MCP-инструменты отклоняются runtime")
        py = f"{sys.executable} -m agent policy-check"
        self.run(f"{py} Bash '{{\"command\": \"python3 -m unittest -v\", \"cwd\": \".\"}}'")
        self.run(f"{py} Bash '{{\"command\": \"python3 -m unittest -v | cat\", \"cwd\": \".\"}}'")
        self.run(f"{py} read_file '{{\"path\": \"../policy.json\"}}'")


STEPS = ["step_tests", "step_skills", "step_dialog", "step_events", "step_eval_results", "step_eval_command",
         "step_mcp", "step_doctor", "step_market", "step_update", "step_ui", "step_policy"]


def main():
    parser = argparse.ArgumentParser(description="Демонстрация ДЗ2 по шагам")
    parser.add_argument("--live", action="store_true", help="диалог, живой eval и UI на настоящей модели из .env")
    parser.add_argument("--auto", action="store_true", help="без пауз (для проверки сценария)")
    parser.add_argument("--from", dest="start", type=int, default=1, help="начать с шага N")
    parser.add_argument("--only", type=int, help="только шаг N")
    args = parser.parse_args()
    demo = Demo(args.live, args.auto)
    print(f"{BOLD}Демо ДЗ2. Временная копия проекта: {demo.work}{END}")
    print(f"Режим: {'настоящая модель из .env' if args.live else 'детерминированная модель + сохранённые результаты настоящей LLM'}")
    for number, name in enumerate(STEPS, 1):
        if number < args.start or (args.only and number != args.only):
            continue
        getattr(demo, name)()
        demo.pause()
    print(f"{BOLD}Демо закончено. Временная копия: {demo.work}{END}")


if __name__ == "__main__":
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    sys.stdout.reconfigure(line_buffering=True)
    main()
