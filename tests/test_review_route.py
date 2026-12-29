"""ASGI requests in memory, no lifespan, external clients or user credentials."""

import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app.services.review import render_review, review


class ReviewRouteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        names = (
            "TELEGRAM_BOT_TOKEN",
            "TELEGRAM_CHAT_ID",
            "VK_ACCESS_TOKEN",
            "VK_GROUP_ID",
            "MAX_CHAT_ID",
            "MAX_BOT_TOKEN",
        )
        with (
            patch("dotenv.load_dotenv", return_value=False),
            patch.dict(os.environ, dict.fromkeys(names, "")),
        ):
            from app.main import app

        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_editor_uses_a_separate_text_only_form(self):
        response = await self.client.get("/create")
        self.assertEqual(response.status_code, 200)
        self.assertIn('type="button" class="review"', response.text)
        self.assertIn('action="/create" enctype="multipart/form-data"', response.text)
        form = response.text.split('<form id="draftReview"', 1)[1].split("</form>", 1)[
            0
        ]
        self.assertIn('action="/review"', form)
        self.assertIn('name="text"', form)
        self.assertIn('name="attachments"', form)
        self.assertNotIn('type="file"', form)

    async def test_same_report_as_cli_no_publish_or_enqueue(self):
        draft = "Клубы\r\nС 12 <b>до 18</b>"
        with (
            patch("app.main.TelegramClient") as tg,
            patch("app.main.MaxClient") as mx,
            patch("app.main.VkClient") as vk,
            patch("app.main.save_scheduled_post") as save,
            patch("app.main.start_scheduler") as start,
        ):
            response = await self.client.post(
                "/review",
                data={
                    "text": draft,
                    "attachments": 1,
                    "publish_mode": "now",
                    "platforms": "telegram",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.text, render_review(review(draft, 1)))
        for operation in (tg, mx, vk, save, start):
            operation.assert_not_called()

    async def test_rejects_bad_draft_or_attachment_count(self):
        for data in (
            {},
            {"text": "  "},
            {"text": "Анонс", "attachments": -1},
            {"text": "Анонс", "attachments": "one"},
        ):
            with self.subTest(data=data):
                response = await self.client.post("/review", data=data)
                self.assertEqual(response.status_code, 422)

    async def test_telegram_client_uses_same_caption_decision(self):
        from app.services.telegram_client import TelegramClient

        for size in (1024, 1025):
            client = TelegramClient()
            client.send_text = AsyncMock()
            client.send_photo = AsyncMock()
            photo = {"kind": "image"}
            result = review("ю" * size, 1)
            await client.send_post(result.html, [photo], parse_mode="HTML")
            if result.telegram == "caption":
                client.send_text.assert_not_awaited()
                client.send_photo.assert_awaited_once_with(
                    photo, caption=result.html, parse_mode="HTML"
                )
            else:
                client.send_text.assert_awaited_once_with(
                    result.html, parse_mode="HTML"
                )
                client.send_photo.assert_awaited_once_with(
                    photo, caption=None, parse_mode="HTML"
                )

    async def test_immediate_vk_rule_matches_review(self):
        from app.services.platform_rules import (
            settings,
            validate_platform_before_publish,
        )

        with (
            patch.object(settings, "vk_access_token", "unused"),
            patch.object(settings, "vk_group_id", "offline"),
        ):
            for files in ([], [{"kind": "image"}]):
                allowed, _ = validate_platform_before_publish("vk", files)
                self.assertEqual(allowed, review("Новости", len(files)).vk != "blocked")
