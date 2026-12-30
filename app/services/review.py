"""Draft review. No settings, clients, database or scheduler are imported."""

from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from string import Template
from typing import ClassVar

from app.services.content_rules import telegram_caption, vk_allows_attachments
from app.services.formatter import (
    prepare_html_text,
    strip_html_formatting,
    style_warning,
)


@dataclass(frozen=True)
class Review:
    attachments: int
    html: str
    plain: str
    telegram: str
    max: str
    vk: str


def review(text: str, attachments: int = 0) -> Review:
    if not text.strip():
        raise ValueError("Введите текст новости.")
    if type(attachments) is not int or attachments < 0:
        raise ValueError("Число вложений должно быть целым и неотрицательным.")
    rich = prepare_html_text(text)
    telegram = "text"
    if attachments:
        telegram = "caption" if telegram_caption(rich) is not None else "separate"
    return Review(
        attachments=attachments,
        html=rich,
        plain=strip_html_formatting(text),
        telegram=telegram,
        max="with_media" if attachments else "text",
        vk="text" if vk_allows_attachments(attachments) else "blocked",
    )


class _VisualPreview(HTMLParser):
    """Render formatting with inert link labels. Never copy attributes or URLs."""

    _tags: ClassVar = {"b": "b", "i": "i", "a": "span"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self._tags:
            self.stack.append(tag)
            self.parts.append(f"<{self._tags[tag]}>")

    def handle_endtag(self, tag):
        if self.stack and tag == self.stack[-1]:
            self.stack.pop()
            self.parts.append(f"</{self._tags[tag]}>")

    def handle_data(self, data):
        self.parts.append(escape(data))

    def render(self, text: str) -> str:
        self.feed(text)
        self.close()
        while self.stack:
            self.handle_endtag(self.stack[-1])
        return "".join(self.parts)


_TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "review.html"


def _quantity(value: int, forms: tuple[str, str, str]) -> str:
    last = value % 10
    if 11 <= value % 100 <= 14:
        word = forms[2]
    elif last == 1:
        word = forms[0]
    elif 2 <= last <= 4:
        word = forms[1]
    else:
        word = forms[2]
    return f"{value} {word}"


def render_review(result: Review) -> str:
    """Create one portable HTML document without scripts, forms or active links."""
    telegram = {
        "text": "Текст без вложений",
        "caption": "Подпись к медиа",
        "separate": "Текст отдельно перед медиа",
    }
    blocked = result.vk == "blocked"
    warning = style_warning(result.html)
    return Template(_TEMPLATE.read_text(encoding="utf-8")).substitute(
        markup_notice=(
            '<p class="note warn">Проверьте исходный HTML. ' + escape(warning) + "</p>"
            if warning
            else ""
        ),
        count=_quantity(result.attachments, ("вложение", "вложения", "вложений")),
        telegram=telegram[result.telegram],
        max_mode="Текст с медиа"
        if result.max == "with_media"
        else "Текст без вложений",
        vk_mode="Вложения отключены" if blocked else "Текст без вложений",
        vk_state="warn" if blocked else "",
        vk_hint=(
            "Чтобы опубликовать новость в VK сейчас, уберите вложения. "
            "Для остальных площадок можно оставить медиа и снять выбор VK."
            if blocked
            else "Для VK редактор убирает разметку и раскрывает адреса после подписей ссылок."
        ),
        html_size=_quantity(len(result.html), ("знак", "знака", "знаков")),
        plain_size=_quantity(len(result.plain), ("знак", "знака", "знаков")),
        preview=_VisualPreview().render(result.html),
        payload=escape(result.html),
        plain=escape(result.plain),
    )
