#!/usr/bin/env python3
"""Синхронизация данных Vue (tickets.ts, answers.ts) с Python (tickets.py, answers.py).

Скрипт импортирует данные из ``src/tickets.py`` и ``src/answers.py`` и
перезаписывает блоки данных в ``Vue/src/tickets.ts`` и ``Vue/src/answers.ts``,
сохраняя шапки файлов и вспомогательные функции (``getTicket`` и т. п.).

Запуск из корня проекта::

    python3 sync-Vue.py           # обновить .ts файлы
    python3 sync-Vue.py --check   # только сообщить, нужны ли изменения
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
VUE_SRC_DIR = ROOT / "Vue" / "src"

TICKETS_TS = VUE_SRC_DIR / "tickets.ts"
ANSWERS_TS = VUE_SRC_DIR / "answers.ts"

TICKETS_START = "export const TICKETS: Ticket[] = ["
ANSWERS_START = "export const ANSWERS: Record<number, 'a' | 'b' | 'c' | 'd'> = {"

VALID_LETTERS = ("a", "b", "c", "d")


def load_python_data():
    """Импортировать TICKETS и ANSWERS из модулей проекта Python."""
    sys.path.insert(0, str(SRC_DIR))
    import tickets as tickets_mod
    import answers as answers_mod

    return tickets_mod.TICKETS, answers_mod.ANSWERS


def ticket_to_dict(ticket) -> dict:
    """Преобразовать объект Ticket в словарь с порядком полей как в .ts."""
    entry = {
        "number": ticket.number,
        "question": ticket.question,
        "answers": list(ticket.answers),
        "image": ticket.image,
        "hard": ticket.hard,
    }
    explanation = getattr(ticket, "explanation", None)
    if explanation is not None:
        entry["explanation"] = explanation
    return entry


def render_tickets_body(tickets) -> str:
    """Отрисовать содержимое массива TICKETS (без обрамляющих скобок)."""
    parts = []
    for ticket in tickets:
        block = json.dumps(ticket_to_dict(ticket), ensure_ascii=False, indent=2)
        parts.append("\n".join("  " + line for line in block.splitlines()))
    return ",\n".join(parts)


def render_answers_body(answers) -> str:
    """Отрисовать содержимое объекта ANSWERS (без обрамляющих скобок)."""
    items = list(answers.items())
    lines = []
    for index, (number, letter) in enumerate(items):
        comma = "," if index < len(items) - 1 else ""
        lines.append(f'  {number}: "{letter}"{comma}')
    return "\n".join(lines)


def replace_block(text: str, start_marker: str, new_body: str, closing: str) -> str:
    """Заменить блок данных между маркером и закрывающей строкой."""
    start = text.find(start_marker)
    if start < 0:
        raise ValueError(f"Не найден маркер: {start_marker!r}")
    start += len(start_marker)

    rest = text[start:]
    close_index = rest.find(closing)
    if close_index < 0:
        raise ValueError(f"Не найден закрывающий фрагмент: {closing!r}")

    return text[:start] + "\n" + new_body + rest[close_index:]


def synchronize(check_only: bool) -> int:
    tickets, answers = load_python_data()

    numbers = [ticket.number for ticket in tickets]
    if numbers != list(range(1, len(tickets) + 1)):
        raise SystemExit("Ошибка: номера билетов должны идти подряд 1..N")

    if len(answers) != len(tickets) or set(answers) != set(numbers):
        raise SystemExit("Ошибка: ответы должны покрывать те же номера билетов")

    for number, letter in answers.items():
        if letter not in VALID_LETTERS:
            raise SystemExit(f"Ошибка: недопустимая буква ответа для билета {number}: {letter!r}")

    jobs = (
        (TICKETS_TS, TICKETS_START, "\n]", render_tickets_body(tickets)),
        (ANSWERS_TS, ANSWERS_START, "\n}", render_answers_body(answers)),
    )

    changed = 0
    for path, marker, closing, body in jobs:
        original = path.read_text(encoding="utf-8")
        updated = replace_block(original, marker, body, closing)

        if updated == original:
            print(f"Без изменений: {path.relative_to(ROOT)}")
            continue

        changed += 1
        if check_only:
            print(f"Требуется обновление: {path.relative_to(ROOT)}")
        else:
            path.write_text(updated, encoding="utf-8", newline="\n")
            print(f"Обновлён: {path.relative_to(ROOT)}")

    if check_only and changed:
        print(f"Итого файлов к обновлению: {changed}")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Синхронизировать tickets.ts/answers.ts проекта Vue с Python.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="не записывать файлы, только проверить необходимость синхронизации",
    )
    args = parser.parse_args()

    changed = synchronize(check_only=args.check)
    if args.check:
        return 1 if changed else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
