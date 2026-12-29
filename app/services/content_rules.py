"""Shared decisions for the immediate posting form and the offline review."""

TELEGRAM_CAPTION_LIMIT = 1024


def telegram_caption(text: str) -> str | None:
    """Match the client's existing cutoff on the already formatted text."""
    return text if len(text) <= TELEGRAM_CAPTION_LIMIT else None


def vk_allows_attachments(count: int) -> bool:
    """The immediate VK adapter currently accepts text only."""
    return count == 0
