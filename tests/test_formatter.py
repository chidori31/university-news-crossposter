import unittest

from app.services.formatter import prepare_html_text, strip_html_formatting


class FormatterTests(unittest.TestCase):
    def test_math_and_line_breaks_survive_plain_text_conversion(self):
        text = "Отбор в два этапа\n2 < 5 и 9 > 1. Приносите <b>зачётку</b>."
        self.assertEqual(
            strip_html_formatting(text),
            "Отбор в два этапа\n2 < 5 и 9 > 1. Приносите зачётку.",
        )

    def test_a_literal_placeholder_does_not_duplicate_a_link(self):
        link = '<a href="https://example.org/a">Афиша</a>'
        text = f"__SAFE_LINK_0__ и {link}"
        self.assertEqual(prepare_html_text(text), text)

    def test_a_link_label_does_not_expand_a_later_link(self):
        first = '<a href="https://example.org/1">__SAFE_LINK_1__</a>'
        second = '<a href="https://example.org/2">Далее</a>'
        self.assertEqual(prepare_html_text(first + second), first + second)

    def test_varying_url_queries_survive_in_both_formats(self):
        expected = "https://example.org/study?track=2&copy=1&lang=ru"
        for url in (expected, expected.replace("&", "&amp;")):
            with self.subTest(url=url):
                text = f'<a href="{url}"><b>Запись</b> &amp; оплата</a>'
                self.assertEqual(
                    prepare_html_text(text),
                    f'<a href="{expected.replace("&", "&amp;")}">Запись &amp; оплата</a>',
                )
                self.assertEqual(
                    strip_html_formatting(text), f"Запись & оплата ({expected})"
                )

    def test_bare_or_empty_link_label_only_prints_the_url_once(self):
        url = "https://example.org/form"
        for label in ("", url):
            text = f"<a href='{url}'>{label}</a>"
            self.assertEqual(strip_html_formatting(text), url)
            self.assertEqual(prepare_html_text(text), f'<a href="{url}">{url}</a>')

    def test_bold_italic_and_plain_urls(self):
        text = "<b>Срок</b> — <i>до 17:00</i>\nhttps://example.org"
        self.assertEqual(prepare_html_text(text), text)
        self.assertEqual(
            strip_html_formatting(text), "Срок — до 17:00\nhttps://example.org"
        )

    def test_other_markup_is_inert_in_html(self):
        text = 'Сравнить <small>2 < 3</small> & <a href="file:note">файл</a>'
        html = prepare_html_text(text)
        self.assertNotIn("<small>", html)
        self.assertNotIn("<a ", html)
        self.assertIn("2 &lt; 3", html)
        self.assertIn("&amp;", html)
        self.assertEqual(strip_html_formatting(text), "Сравнить 2 < 3 & файл")

    def test_empty_and_unicode_text(self):
        for text in ("", "Привет 🌲\n你好", "1 + 1 = 2"):
            self.assertEqual(prepare_html_text(text), text)
            self.assertEqual(strip_html_formatting(text), text)

    def test_only_explicit_styles_become_formatting(self):
        source = "&lt;b&gt; и <I>вечер</I> &amp;lt; &#128640;"
        self.assertEqual(
            prepare_html_text(source), "&lt;b&gt; и <i>вечер</i> &amp;lt; 🚀"
        )
        self.assertEqual(strip_html_formatting(source), "<b> и вечер &lt; 🚀")

    def test_link_text_and_url_cannot_insert_extra_attributes(self):
        text = '<a href="https://example.org/?q=&quot;у">Открыть &lt;курс&gt;</a>'
        self.assertEqual(prepare_html_text(text), text)
        self.assertEqual(
            strip_html_formatting(text), 'Открыть <курс> (https://example.org/?q="у)'
        )

    def test_invalid_numeric_entity_stays_text(self):
        text = "&#" + "1" * 5000 + ";"
        self.assertEqual(strip_html_formatting(text), text)
        self.assertEqual(prepare_html_text(text), "&amp;" + text[1:])

    def test_multiline_links_keep_the_same_order(self):
        draft = 'A <a href="https://example.org/">вторая\nстрока</a> <b>и</b> <a href="https://example.org/2">ещё</a>'
        self.assertEqual(prepare_html_text(draft), draft)
        self.assertEqual(
            strip_html_formatting(draft),
            "A вторая\nстрока (https://example.org/) и ещё (https://example.org/2)",
        )
