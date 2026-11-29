#!/usr/bin/env python3
"""Жёсткие правила текста ВКР (.claude/rules/thesis-writing.md), та часть, что проверяется машиной.

Три режима:
- PreToolUse (Edit/Write/MultiEdit): правка, добавляющая нарушение, не выполняется;
- Stop: то же для правок, сделанных в обход инструментов (shell), — сравнение с HEAD;
- вручную: `python3 .claude/hooks/thesis_rules.py check ФАЙЛ…` — все нарушения в файлах.

Блокируются только НОВЫЕ нарушения: старый текст не мешает чинить опечатку, а переписывать
его без просьбы автора никто не должен.
"""

import hashlib
import io
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import NamedTuple

if sys.argv[1:2] in (["check"], ["todo"]):  # ручной запуск: _common читает stdin при импорте
    sys.stdin = io.StringIO("")

sys.path.insert(0, str(Path(__file__).parent))
from _common import ROOT, block, read_event

MAX_SENTENCE = 40  # слов (docs/thesis/style-guide.md §4)
MAX_PARAGRAPH = 150  # слов
MAX_DASHES = 1  # «---» на абзац

SCOPE = re.compile(r"^thesis/(chapters/[^/]+/[^/]+|(proposal|research|annotation)-[^/]+)\.tex$")

# Следы чат-бота и заготовки: ищутся везде, кроме комментариев (в том числе внутри \url).
ARTIFACTS = (
    r"contentReference\[oaicite|oai_?cite|oai_citation|turn\d+(?:search|view|image|news|file)\d+",
    r"grok_card|\[cite: ?\d|\[span_\d|【\d+†|attached_file:\d",
    r"utm_source=(?:chatgpt|openai|copilot)|referrer=grok",
    r"as an AI language model|as of my last knowledge|I hope this helps|как языковая модель",
    r"as a large language model|как большая языковая модель|сгенерировать ответ заново",
    r"на момент моего (?:последнего )?обновления",
    r"INSERT_[A-Z_]{3,}|PASTE_[A-Z_]+_HERE|\b20\d\d-XX-XX\b|\[Your [A-Z][^\]]*\]|example\.com/",
)
MARKDOWN = (r"\*\*[^*\n]+\*\*", r"(?m)^#{1,6} ", r"(?m)^```", r"\[[^\]\n]+\]\(https?://")

BANNED_EN = (
    r"delv(?:e|es|ed|ing)",
    r"tapestry",
    r"testament",
    r"pivotal",
    r"crucial(?:ly)?",
    r"underscor(?:es|ed|ing)|underscore (?=the |its |their |that |a )",
    r"showcas\w+",
    r"foster(?:s|ed|ing)?",
    r"intricate\w*|intricacies",
    r"meticulous\w*",
    r"vibrant",
    r"boasts?",
    r"garner\w*",
    r"seamless\w*",
    r"leverag(?:e|es|ed|ing)",
    r"multifaceted",
    r"groundbreaking|cutting-edge|revolutionar\w+|game(?:-| )chang\w+|paradigm shift",
    r"ever-evolving|evolving landscape|in the realm of",
    r"plays? an? (?:crucial|pivotal|vital|key|significant|important) role",
    r"it is (?:important|worth) (?:to note|noting|mentioning)",
    r"in today[’']s (?:world|digital age|society)",
    r"in conclusion",
    r"stands as|serves as a (?:testament|reminder)",
    r"not (?:only|just|merely|simply)",
    # с форумов: Hacker News и разборы, 2026 (docs/research/ai-writing-signs.md)
    r"load(?:-| )bearing",
    r"quietly|plainly|genuinely",
    r"key insight|honest (?:take|caveat)",
    r"this matters|matters because",
)
BANNED_RU = (
    r"игра(?:ет|ют|ла|ли|ть) (?:ключев|важн|значим|значительн|решающ|огромн)\w* рол\w+",
    r"(?:важно|стоит|необходимо|следует) (?:отметить|подчеркнуть)",
    r"в современном мире|в наше время",
    r"давайте (?:разбер|рассмотр|погруз)\w*|погрузимся",
    r"не просто",
    r"не только\b[^.!?]{0,150}?\bно и",
    r"это не [^.!?]{1,60}?(?:---|—)\s*это",
    r"критически важн\w+",
    r"неизгладим\w+ след\w*",
    r"в (?:этой|данной) статье мы",
    r"открывает новые (?:возможности|горизонты)|выходит на новый уровень",
    r"революционн\w+",
    r"подводя итог",
    # с форумов: vc.ru, блог Антиплагиата (docs/research/ai-writing-signs.md)
    r"это не про это",
    r"без \w+, без \w+(?:,| и) без",
    r"в условиях динамично развивающ\w+",
    r"в эпоху (?:информацион|цифров)\w+",
    r"осуществлени\w+ взаимодействи\w+|проведени\w+ анализа",
    r"являясь ключев\w+",
    r"самое интересное",
    r"многие исследователи (?:пишут|отмечают)|существует ряд исследований",
    r"представля\w+ собой совокупность",
)
# Противопоставления «X, а не Y»: каждое новое — стоп; оставшиеся в тексте несут факт.
CONTRAST = (
    r",\s*а\s+не(?![\w-])",
    # «это не X, а Y», «не как X, а как Y», «не на X, а на Y»; союз «а» между разными
    # утверждениями («тесты не проходят, а аудитор проверяет») сюда не попадает
    r"это\s+не\s[^.,;:!?]{1,40},\s*а(?![\w-])",
    r"(?<![\w-])не\s+(как|для|в|на|по|из|с|к|о)\s[^.,;:!?]{1,40},\s*а\s+\1(?![\w-])",
    r"\brather\s+than\b|\binstead\s+of\b",
    r",\s*not\s+(?:a|an|the|just|only|by|in|on|to|from|with|as|its|their)\b",
    r"\bnot\s[^.,;:!?]{1,40},?\s+but\s+(?:a|an|the|rather)\b",
)
# Хвост-«анализ» после запятой: факт сам себя оценивает
TAILS = (
    r",\s*(?:highlighting|underscoring|emphasi[sz]ing|ensuring|reflecting|symboli[sz]ing)\b",
    r",\s*(?:подч[её]ркивая|демонстрируя|отражая|символизируя)(?![\w-])",
)
# Шаблонные обороты из docs/research/ai-writing-signs.md, разделы 3.5–3.10 и 6
TEMPLATES = (
    # ссылка на неназванный авторитет
    r"\bexperts\s+(?:argue|say|believe)\b|\bsome\s+critics\b|\bindustry\s+reports\b",
    r"\bobservers\s+have\b|\b(?:studies|research)\s+(?:show|shows|suggests?)\b",
    r"эксперты\s+(?:считают|отмечают)|по\s+словам\s+экспертов|некоторые\s+критики",
    r"исследования\s+показывают",
    # поучающие оговорки
    r"\bit\s+should\s+be\s+noted\b|стоит\s+(?:учитывать|помнить)",
    # «несмотря на трудности, перспективы»
    r"despite\s+these\s+challenges|faces?\s+several\s+challenges",
    r"несмотря\s+на\s+эти\s+(?:трудности|проблемы)|перспективы\s+на\s+будущее",
    # рекламный тон
    r"\bnestled\b|in\s+the\s+heart\s+of|\brenowned\b|diverse\s+array|\bprofound\w*",
    r"бога(?:тое|тым)\s+(?:культурн\w+\s+)?наследи\w+|в\s+самом\s+сердце|потрясающ\w+",
    # рубленые фрагменты
    r"(?<![\w-])Без\s+\w+\.\s+Без\s+\w+\.",
)
# связки и резюме в начале предложения (W1): ищутся по предложениям, поэтому ловятся и в начале
# абзаца, после заголовка или \item
OPENERS = (
    r"(?:Moreover|Furthermore|Additionally|Overall|In\s+summary|"
    r"В\s+целом|Вкратце|В\s+заключение|Более\s+того|Таким\s+образом|Соответственно),"
)
# Y1: в русском тексте пишем «е» (решение автора, 2026-11-30). «Ё» остаётся там, где иначе
# прочтут неверно, и в фамилиях: новое такое слово добавляет в список только автор
KEEP_YO = ("всё", "чём", "бёкелер")
INTERNAL = (r"\bADR-?\d{3,4}\b", r"\bTD-[A-Z]+-\d+\b", r"\bSRC-\d{3}\b", r"\[утвердить\]")

HINTS = {
    "A1": "след чат-бота или незаполненная заготовка",
    "A2": "разметка Markdown в LaTeX",
    "L1": "слово или оборот из списка машинных штампов — назови факт прямо",
    "M1": "внутренняя метка проекта в тексте работы",
    "W1": "шаблонный оборот: неназванный авторитет, связка-штамп, реклама — назови факт",
    "C1": "противопоставление «X, а не Y» — скажи утверждением; нужен факт отрицания — спроси",
    "T1": "хвост «…, подчёркивая / highlighting» — отдельное предложение с фактом или убери",
    "S1": f"предложение длиннее {MAX_SENTENCE} слов — раздели",
    "P1": f"абзац длиннее {MAX_PARAGRAPH} слов — раздели",
    "D1": f"в абзаце больше {MAX_DASHES} тире «---»",
    "Y1": "в русском тексте пиши «е»; фамилия или двусмысленное слово — спроси автора",
}
SIZED = ("S1", "P1", "D1")
# конец предложения: точка, возможно закрытая скобка (\textbf{Гипотеза.}), дальше — с заглавной
SENTENCE_END = r"(?<=[.!?…])[})]*\s+(?=[A-ZА-ЯЁ«`\\])"
# где кончается абзац: пустая строка, пункт списка, заголовок, окружение
BOUNDARY = (
    r"\n[ \t]*\n|\\item\b|\\(?:chapter|(?:sub)*section|paragraph)\*?\{[^{}]*\}"
    r"|\\(?:begin|end)\{[^{}]*\}"
    r"|\\\\\[[^\]]*\]|\\par\b"  # строки титульного блока — не одно предложение
)

ENVIRONMENTS = (
    "table|figure|tabular|tabularx|longtable|equation|align|gather|multline|tikzpicture|"
    "verbatim|lstlisting|thebibliography"
)


class Finding(NamedTuple):
    rule: str
    line: int
    text: str  # совпавшее слово или начало предложения/абзаца
    size: int = 0  # для S1, P1, D1


def _blank(match: re.Match[str]) -> str:
    """Вырезать, сохранив переводы строк: номера строк не должны съехать."""
    return " " + "\n" * match.group(0).count("\n")


def _strip(pattern: str, text: str, flags: int = 0) -> str:
    return re.sub(pattern, _blank, text, flags=flags)


def _prose(text: str) -> str:
    """Только авторская проза: без таблиц, формул, ссылок, кода."""
    text = _strip(rf"\\begin\{{({ENVIRONMENTS})(\*?)\}}.*?\\end\{{\1\2\}}", text, re.S)
    text = _strip(r"\$\$.*?\$\$|\\\[.*?\\\]", text, re.S)
    text = re.sub(r"(?<!\\)\$[^$\n]+\$", " X ", text)
    return _strip(
        r"\\(?:\w*cite\w*|ref|eqref|autoref|label|url|texttt|includegraphics|input|include)\*?"
        r"(?:\[[^\]]*\])*\{[^{}]*\}",
        text,
    )


def _words(fragment: str) -> list[str]:
    fragment = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", fragment)
    fragment = re.sub(r"---|[~{}]", " ", fragment)
    return [w for w in fragment.split() if re.search(r"\w", w)]


def _line(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _pieces(text: str, separator: str) -> list[tuple[int, str]]:
    """Куски между разделителями вместе со смещением начала."""
    pieces, start = [], 0
    for m in re.finditer(separator, text):
        pieces.append((start, text[start : m.start()]))
        start = m.end()
    pieces.append((start, text[start:]))
    return pieces


def scan(path: str, source: str) -> list[Finding]:
    code = re.sub(r"(?<!\\)%.*", "", source)  # комментарии — не текст работы
    found: list[Finding] = []

    def match(rule: str, patterns: tuple[str, ...], text: str, words: bool = False) -> None:
        for pattern in patterns:
            wrapped = rf"(?<![\w-])(?:{pattern})(?![\w-])" if words else pattern
            for m in re.finditer(wrapped, text, re.IGNORECASE):
                said = " ".join(m.group(0).replace("~", " ").split())
                found.append(Finding(rule, _line(text, m.start()), said))

    match("A1", ARTIFACTS, code)
    match("A2", MARKDOWN, code)

    prose = _prose(code)
    # дословные цитаты источника — не слова автора; «~» для поиска оборотов — обычный пробел
    own = _strip(r"``.*?''|«[^»]*»|\\enquote\{[^{}]*\}", prose, re.S).replace("~", " ")
    # оборот может переноситься на новую строку
    banned = tuple(p.replace(" ", r"[\s~]+") for p in (*BANNED_EN, *BANNED_RU))
    match("L1", banned, own, words=True)
    match("C1", CONTRAST, own)
    match("T1", TAILS, own)
    match("W1", TEMPLATES, own)

    if "/ru/" in path or path.endswith("-ru.tex"):
        found.extend(
            Finding("Y1", _line(own, m.start()), m.group(0))
            for m in re.finditer(r"[А-Яа-яЁё]*[Ёё][А-Яа-яЁё]*", own)
            if not m.group(0).lower().startswith(KEEP_YO)
        )

    if not Path(path).name.startswith("a-"):  # приложение трассировки ссылается на ID по делу
        match("M1", INTERNAL, prose)

    for offset, paragraph in _pieces(prose, BOUNDARY):
        words = _words(paragraph)
        if not words:
            continue
        lead = len(paragraph) - len(paragraph.lstrip())
        start = _line(prose, offset + lead)
        head = " ".join(words[:8])
        if len(words) > MAX_PARAGRAPH:
            found.append(Finding("P1", start, head, len(words)))
        dashes = paragraph.count("---")
        if dashes > MAX_DASHES:
            found.append(Finding("D1", start, head, dashes))
        for at, sentence in _pieces(paragraph, SENTENCE_END):
            said = _words(sentence)
            indent = len(sentence) - len(sentence.lstrip())
            line = _line(prose, offset + at + indent)
            if opener := re.match(rf"\s*({OPENERS})", sentence.replace("~", " "), re.IGNORECASE):
                found.append(Finding("W1", line, " ".join(opener.group(1).split())))
            if len(said) > MAX_SENTENCE:
                found.append(Finding("S1", line, " ".join(said[:8]), len(said)))
    return sorted(found, key=lambda f: (f.line, f.rule))


def new_findings(path: str, before: str, after: str) -> list[Finding]:
    old, now = scan(path, before), scan(path, after)
    fresh: list[Finding] = []

    # слова и метки: новых вхождений одного и того же стало больше
    def key(f: Finding) -> tuple[str, str]:
        return f.rule, f.text.lower()

    extra = Counter(map(key, (f for f in now if f.rule not in SIZED)))
    extra -= Counter(map(key, (f for f in old if f.rule not in SIZED)))
    for f in now:
        if f.rule not in SIZED and extra[key(f)] > 0:
            fresh.append(f)
            extra[key(f)] -= 1

    # длины: изменённый длинный кусок допустим, только если он не стал длиннее прежнего
    for rule in SIZED:
        was = Counter((f.text, f.size) for f in old if f.rule == rule)
        changed = []
        for f in (f for f in now if f.rule == rule):
            if was[(f.text, f.size)] > 0:
                was[(f.text, f.size)] -= 1
            else:
                changed.append(f)
        spare = sorted(size for (_, size), n in was.items() for _ in range(n))
        for f in sorted(changed, key=lambda f: -f.size):
            if spare and spare[-1] >= f.size:
                spare.pop()
            else:
                fresh.append(f)
    return sorted(fresh, key=lambda f: (f.line, f.rule))


def report(path: str, findings: list[Finding]) -> str:
    lines = []
    for f in findings:
        size = f" ({f.size})" if f.size else ""
        lines.append(f"{path}:{f.line} [{f.rule}] «{f.text}»{size} — {HINTS[f.rule]}")
    return "\n".join(lines)


def _relative(path: str) -> str | None:
    """Путь от корня проекта или копии (worktree), если это текст работы."""
    resolved = Path(path).resolve()
    for parent in resolved.parents:
        if (parent / ".git").exists():
            rel = resolved.relative_to(parent).as_posix()
            return rel if SCOPE.match(rel) else None
    return None


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _edited(before: str, tool: str, args: dict[str, object]) -> str:
    if tool == "Write":
        return str(args.get("content", ""))
    edits = args.get("edits") if tool == "MultiEdit" else [args]
    after = before
    for edit in edits if isinstance(edits, list) else []:
        old, new = str(edit.get("old_string", "")), str(edit.get("new_string", ""))
        if old:
            after = after.replace(old, new, -1 if edit.get("replace_all") else 1)
    return after


MESSAGE = (
    "Правила текста ВКР (.claude/rules/thesis-writing.md) нарушены. Исправь СВОЙ новый текст; "
    "правило не обходи. Если слово — термин или нужна цитата, спроси автора.\n"
)


def before_edit(tool: str, args: dict[str, object]) -> None:
    path = str(args.get("file_path", ""))
    rel = _relative(path) if path else None
    if rel is None:
        return
    before = _read(Path(path))
    fresh = new_findings(rel, before, _edited(before, tool, args))
    if fresh:
        block(MESSAGE + report(rel, fresh[:30]))


def _seen_before(session: str, report_text: str) -> bool:
    """Одни и те же старые нарушения не должны останавливать каждый ответ сессии."""
    name = re.sub(r"[^\w-]", "", session)  # вне f-строки: хуки идут и на Python 3.11
    mark = Path(tempfile.gettempdir()) / f"thesis-rules-{name}"
    digest = hashlib.sha256(report_text.encode()).hexdigest()
    if _read(mark) == digest:
        return True
    mark.write_text(digest, encoding="utf-8")
    return False


def at_stop(session: str) -> None:
    def git(*cmd: str) -> str:
        done = subprocess.run(["git", *cmd], cwd=ROOT, capture_output=True, text=True, check=False)
        return done.stdout if done.returncode == 0 else ""

    problems = []
    for line in git("status", "--porcelain", "-uall", "--", "thesis").splitlines():
        rel = line[3:].split(" -> ")[-1]
        if not SCOPE.match(rel):
            continue
        fresh = new_findings(rel, git("show", f"HEAD:{rel}"), _read(ROOT / rel))
        if fresh:
            problems.append(report(rel, fresh[:15]))
    if problems and not _seen_before(session, "\n".join(problems)):
        block(
            MESSAGE + "Если эти строки менял не ты в этой сессии — НЕ переписывай их, а покажи "
            "список автору.\n" + "\n".join(problems)
        )


def check(paths: list[str]) -> None:
    total = 0
    for path in paths:
        findings = scan(path, _read(Path(path)))
        total += len(findings)
        if findings:
            print(report(path, findings))
    print(f"Нарушений: {total}")
    sys.exit(1 if total else 0)


def todo_items(source: str) -> list[tuple[int, str, str]]:
    """Что проверить человеку: цифра или цитата со ссылкой без страницы; сайт в сноске."""
    code = re.sub(r"(?<!\\)%.*", "", source)
    code = _strip(rf"\\begin\{{({ENVIRONMENTS})(\*?)\}}.*?\\end\{{\1\2\}}", code, re.S)
    items: list[tuple[int, str, str]] = []
    for offset, paragraph in _pieces(code, BOUNDARY):
        for at, sentence in _pieces(paragraph, SENTENCE_END):
            line = _line(code, offset + at + len(sentence) - len(sentence.lstrip()))
            said = " ".join(sentence.split())[:160]
            keys = re.findall(r"\\\w*cite\w*\{([^{}]*)\}", sentence)  # без [страницы]
            plain = re.sub(
                r"\\(?:\w*cite\w*|ref|label|url)(?:\[[^\]]*\])*\{[^{}]*\}|RQ-\d", "", sentence
            )
            if keys and re.search(r"\d|``|«|\\enquote", plain):
                items.append((line, "страница: " + ", ".join(keys), said))
            urls = re.findall(r"\\footnote\{[^{}]*\\url\{([^{}]*)\}", sentence)
            items.extend((line, "сайт в сноске", url) for url in urls)
    return items


def todo(paths: list[str]) -> None:
    total = 0
    for path in paths:
        for line, kind, said in todo_items(_read(Path(path))):
            total += 1
            print(f"{path}:{line} [{kind}] {said}")
    print(f"Проверить вручную: {total}")
    sys.exit(0)


def main() -> None:
    if sys.argv[1:2] == ["check"]:
        check(sys.argv[2:])
    if sys.argv[1:2] == ["todo"]:
        todo(sys.argv[2:])
    event = read_event()
    if event.get("hook_event_name") == "Stop":
        if not event.get("stop_hook_active"):
            at_stop(str(event.get("session_id", "")))
    elif event.get("tool_name") in {"Edit", "Write", "MultiEdit"}:
        before_edit(str(event["tool_name"]), event.get("tool_input") or {})


if __name__ == "__main__":
    main()
