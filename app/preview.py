"""Review a UTF-8 draft offline, using only the Python standard library."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from app.services.formatter import style_warning
from app.services.review import render_review, review

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "workshop.txt"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Сравнить форматы новости без отправки."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="взять учебную новость")
    source.add_argument("file", nargs="?", help="файл UTF-8 или - для stdin")
    parser.add_argument("--attachments", type=int, default=0, help="число вложений")
    parser.add_argument("--html", type=Path, help="новый файл с автономным отчётом")
    parser.add_argument("--json", action="store_true", help="показать данные в JSON")
    parser.add_argument(
        "--check-markup",
        action="store_true",
        help="остановиться до экспорта, если теги b и i закрыты неправильно",
    )
    args = parser.parse_args(argv)
    try:
        if args.file == "-":
            draft = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            path = EXAMPLE if args.demo else Path(args.file)
            draft = path.read_text(encoding="utf-8-sig")
        if args.demo:
            draft = draft.rstrip("\r\n")
        result = review(draft, args.attachments)
        if args.check_markup and (warning := style_warning(draft)):
            parser.error(warning)
        if args.html:
            page = render_review(result)
            with args.html.open("x", encoding="utf-8", newline="\n") as out:
                out.write(page)
    except FileExistsError:
        parser.error("Файл отчёта уже существует. Выберите другое имя.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    if args.json:
        print(
            json.dumps(
                {"format": "news-review/v1", **asdict(result)}, ensure_ascii=False
            )
        )
    elif args.html:
        print(f"Отчёт сохранён в {args.html}. Публикаций нет.")
    else:
        print(f"Telegram ({result.telegram}), MAX ({result.max})\n{result.html}")
        print(f"\nVK ({result.vk})\n{result.plain}")
        if result.vk == "blocked":
            print("\nДля немедленной публикации в VK уберите вложения.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
