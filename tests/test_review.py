import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from app.services.review import render_review, review

ROOT = Path(__file__).resolve().parents[1]


class ReviewTests(unittest.TestCase):
    def test_text_without_media_shows_two_payloads(self):
        result = review('<b>Май</b>\n<a href="https://example.org/a">Подробнее</a>')
        self.assertEqual((result.telegram, result.max, result.vk), ("text",) * 3)
        self.assertIn("<b>Май</b>", result.html)
        self.assertEqual(result.plain, "Май\nПодробнее (https://example.org/a)")

    def test_attachment_modes_use_formatted_caption_size(self):
        short = review("я" * 1024, 1)
        self.assertEqual(
            (short.telegram, short.max, short.vk), ("caption", "with_media", "blocked")
        )
        self.assertEqual(review("я" * 1025, 1).telegram, "separate")
        self.assertEqual(review("я" * 1020 + "&", 2).telegram, "separate")
        self.assertEqual(review("я" * 1025).telegram, "text")

    def test_line_endings_do_not_change_caption_decision(self):
        lf = "я" * 1022 + "\nб"
        win = lf.replace("\n", "\r\n")
        self.assertEqual(review(lf, 1), review(win, 1))
        self.assertEqual(review(win, 1).telegram, "caption")

    def test_invalid_input_is_rejected(self):
        for text, count in (("  \n", 0), ("a", -1), ("a", 1.5), ("a", True)):
            with self.subTest(text=text, count=count), self.assertRaises(ValueError):
                review(text, count)

    def test_rendered_draft_has_no_active_links_forms_or_media(self):
        text = (
            '<b>Запись <a href="https://example.org">к нам</a>\n'
            '<img src="logo.png"> <input> &lt;script&gt; $count'
        )
        html = render_review(review(text))
        self.assertIn("<span>к нам</span>", html)
        self.assertIn("$count</b>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("default-src 'none'", html)
        for tag in ("<script", "<img", "<input", "<a ", "<form", "<iframe"):
            self.assertNotIn(tag, html)

    def test_report_counts_and_warnings(self):
        for n, label in (
            (0, "0 вложений"),
            (1, "1 вложение"),
            (2, "2 вложения"),
            (11, "11 вложений"),
            (21, "21 вложение"),
            (114, "114 вложений"),
        ):
            with self.subTest(n=n):
                html = render_review(review("Текст", n))
                self.assertIn(label, html)
                self.assertEqual("Вложения отключены" in html, n > 0)


class OfflineCliTests(unittest.TestCase):
    def run_cli(self, *args, draft=b""):
        # -S also prevents imports from site-packages, including dotenv and httpx.
        return subprocess.run(
            [sys.executable, "-S", "-m", "app.preview", *args],
            input=draft,
            check=False,
            capture_output=True,
            cwd=ROOT,
            timeout=12,
        )

    def test_strict_check_fails_before_printing_or_writing(self):
        for text, message in [
            (
                "Лекция\r\n🚀 <B>люди<I>X</b>",
                "Строка 2, знак 14. Перед </b> закройте </i>.",
            ),
            ("Лекция\r</I>", "Строка 2, знак 1. Лишний тег </i>."),
            ("1 <B>2<I>3", "Строка 1, знак 7. Не хватает </i>."),
        ]:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp, "draft.html")
                result = self.run_cli(
                    "-",
                    "--json",
                    "--html",
                    target,
                    "--check-markup",
                    draft=text.encode("utf-8-sig"),
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(message, result.stderr.decode())
                self.assertNotIn("Лекция", result.stderr.decode())
                self.assertEqual(result.stdout, b"")
                self.assertFalse(target.exists())

    def test_strict_check_understands_the_formatter(self):
        examples = [
            '<B>до <i>звонка</i> <a href="https://example.org/">место</a></b>',
            '<a href="https://example.org/"><b>plain label</a>',
            "2 < 5 &lt;b&gt; &#60;/i&gt; <İ> <ı> <i >",
            "<b>" * 2000 + "X" + "</B>" * 2000,
        ]
        for text in examples:
            with self.subTest(first=text[:20]):
                result = self.run_cli(
                    "-", "--json", "--check-markup", draft=text.encode()
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["html"], review(text).html)
        self.assertEqual(review("<İ> <ı>").html, "&lt;İ&gt; &lt;ı&gt;")

    def test_loose_review_preserves_payload_and_reports_broken_styles(self):
        text = "<b><i>Meet</b> at 9</i>"
        result = self.run_cli("-", "--json", draft=text.encode())
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertEqual(data["format"], "news-review/v1")
        self.assertEqual(data["html"], text)
        self.assertEqual(data["plain"], "Meet at 9")
        page = render_review(review(text))
        self.assertIn("Проверьте исходный HTML.", page)
        self.assertIn("Перед &lt;/b&gt; закройте &lt;/i&gt;.", page)
        self.assertNotIn(text, page)
        self.assertNotIn("Проверьте исходный HTML.", render_review(review("<B>X</b>")))

    def test_demo_json_is_available_without_dependencies(self):
        result = self.run_cli("--demo", "--json", "--attachments", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        value = json.loads(result.stdout)
        self.assertEqual(value["format"], "news-review/v1")
        self.assertEqual(value["vk"], "blocked")
        self.assertIn("group=2&lang=ru", value["plain"])
        self.assertIn("group=2&amp;lang=ru", value["html"])

    def test_stdin_reads_utf8_bom_and_saves_exact_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp, "сверка.html")
            text = "Анонс\n<b>Клуб</b>"
            result = self.run_cli("-", "--html", target, draft=text.encode("utf-8-sig"))
            self.assertEqual(result.returncode, 0, result.stderr)
            page = target.read_text(encoding="utf-8")
            self.assertEqual(page, render_review(review(text)))

    def test_downloadable_example_matches_the_demo(self):
        source = (
            (ROOT / "examples/workshop.txt").read_text(encoding="utf-8").rstrip("\r\n")
        )
        page = (ROOT / "examples/workshop.html").read_text(encoding="utf-8")
        self.assertEqual(page, render_review(review(source, 1)))

    def test_existing_file_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp, "черновик.txt")
            target.write_bytes("Без изменений".encode())
            result = self.run_cli(target, "--html", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("уже существует", result.stderr.decode("utf-8"))
            self.assertEqual(target.read_text(encoding="utf-8"), "Без изменений")

    def test_conditions_that_cannot_produce_a_review(self):
        for args in (("-",), ("--demo", "--attachments", "-1"), ("--demo", "-")):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(b"Traceback", result.stderr)
