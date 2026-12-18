"""Automated tests for nishad.exe portfolio and streaming chatbot."""

import json
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.test import Client, TestCase, override_settings
from groq import APIConnectionError, APIError, RateLimitError

from core.chatbot import (
    API_ERROR_MESSAGE,
    NETWORK_ERROR_MESSAGE,
    RATE_LIMIT_MESSAGE,
    build_messages,
)
from core.prompts import get_system_prompt, load_my_information


def _fake_chunk(content=None, reasoning=None):
    delta = SimpleNamespace(content=content, reasoning=reasoning)
    choice = SimpleNamespace(delta=delta)
    return SimpleNamespace(choices=[choice])


def _parse_ndjson(streaming_response) -> list[dict]:
    raw = b"".join(streaming_response.streaming_content).decode("utf-8")
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


class PortfolioPagesTests(TestCase):
    def test_home_page_renders_core_content(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        self.assertIn("Abdul Kader Nishad M.", html)
        self.assertIn("Software Engineer", html)
        self.assertIn("nishad.exe", html)
        self.assertIn("Nishad's second brain.", html)
        self.assertIn("Chat with nishad.exe", html)
        self.assertIn("https://github.com/NishadWEB", html)
        self.assertIn("https://www.linkedin.com/in/ak-nishad-m", html)

    def test_projects_page_renders_supported_projects(self):
        response = self.client.get("/projects/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        self.assertIn("nishad.exe", html)
        self.assertIn("WorkPilot", html)
        self.assertIn("MediDiag", html)
        self.assertIn("QuickBite", html)
        self.assertIn("The Daily Lens", html)
        self.assertIn("https://github.com/NishadWEB/workpilot", html)
        self.assertIn("https://github.com/NishadWEB/Preliminary-diagnosis-webApp", html)
        self.assertIn("https://github.com/NishadWEB/QuickBite-backend", html)
        self.assertIn("Ask nishad.exe about this project", html)

    def test_chat_page_renders_welcome_and_prefill(self):
        response = self.client.get("/chat/?q=Tell+me+about+WorkPilot")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        self.assertIn("Hey, I'm", html)
        self.assertIn("Tell me about Nishad.", html)
        self.assertIn("Tell me about WorkPilot", html)
        self.assertIn("marked-18.4.2.umd.min.js", html)
        self.assertIn("purify-3.5.1.min.js", html)

    def test_resume_download_and_view_endpoints(self):
        dl = self.client.get("/api/resume/download/")
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(dl["Content-Type"], "application/pdf")
        self.assertIn("Abdul_Kader_Nishad_Resume.pdf", dl["Content-Disposition"])
        dl.close()

        vw = self.client.get("/api/resume/view/")
        self.assertEqual(vw.status_code, 200)
        self.assertEqual(vw["Content-Type"], "application/pdf")
        vw.close()

    def test_profile_data_is_not_public_and_excludes_private_info(self):
        self.assertEqual(self.client.get("/data/profile.txt").status_code, 404)
        self.assertEqual(self.client.get("/static/profile.txt").status_code, 404)
        info = load_my_information()
        self.assertNotIn("6363734957", info)
        self.assertNotIn("575014", info)

    def test_system_prompt_preserved_and_populated(self):
        get_system_prompt.cache_clear()
        prompt = get_system_prompt()
        self.assertIn("You are nishad.exe, Nishad's second brain", prompt)
        self.assertIn("Hey! 👋 I'm nishad.exe, Nishad's second brain.", prompt)
        self.assertIn("WorkPilot", prompt)
        self.assertNotIn("{my_information}", prompt)


class ChatbotStreamingTests(TestCase):

    def test_streaming_ndjson_ignores_reasoning_and_persists_history(self):
        chunks = [
            _fake_chunk(content=None, reasoning="hidden chain of thought"),
            _fake_chunk(content=""),
            _fake_chunk(content="Hello "),
            _fake_chunk(content="there! 👋"),
        ]

        with patch("core.chatbot.get_groq_client") as mock_client_fn:
            mock_client_fn.return_value.chat.completions.create.return_value = iter(chunks)

            resp = self.client.post(
                "/api/chat/",
                data=json.dumps({"message": "Hi"}),
                content_type="application/json",
            )
            self.assertEqual(resp.status_code, 200)
            self.assertTrue(resp["Content-Type"].startswith("application/x-ndjson"))
            events = _parse_ndjson(resp)
        self.assertEqual(
            events,
            [
                {"type": "delta", "content": "Hello "},
                {"type": "delta", "content": "there! 👋"},
                {"type": "done"},
            ],
        )

        # Verify session history persisted and renders on /chat/
        history = self.client.session.get("chat_history", [])
        self.assertEqual(
            history,
            [
                {"role": "user", "content": "Hi"},
                {"role": "assistant", "content": "Hello there! 👋"},
            ],
        )
        chat_page = self.client.get("/chat/")
        chat_html = chat_page.content.decode("utf-8")
        self.assertIn("Hello there! 👋", chat_html)
        self.assertIn('data-raw-markdown-pending="true"', chat_html)

    def test_conversation_continuity_and_bounded_history(self):
        with override_settings(CHAT_MAX_HISTORY_MESSAGES=2):
            history = [
                {"role": "user", "content": "Q1"},
                {"role": "assistant", "content": "A1"},
                {"role": "user", "content": "Q2"},
                {"role": "assistant", "content": "A2"},
            ]
            messages = build_messages(history, "Q3")
            self.assertEqual(len(messages), 4)  # system + 2 bounded + current
            self.assertEqual(messages[0]["role"], "system")
            self.assertEqual(messages[1]["content"], "Q2")
            self.assertEqual(messages[2]["content"], "A2")
            self.assertEqual(messages[3]["content"], "Q3")

    def test_independent_visitor_sessions(self):
        client_a = Client()
        client_b = Client()

        with patch("core.chatbot.get_groq_client") as mock_client_fn:
            mock_client_fn.return_value.chat.completions.create.return_value = iter(
                [_fake_chunk(content="Answer for A")]
            )
            resp_a = client_a.post(
                "/api/chat/",
                data=json.dumps({"message": "Question A"}),
                content_type="application/json",
            )
            _parse_ndjson(resp_a)

        self.assertEqual(len(client_a.session.get("chat_history", [])), 2)
        self.assertEqual(client_b.session.get("chat_history", []), [])

    def test_reset_clears_history_and_blocks_inflight_restore(self):
        session = self.client.session
        session["chat_history"] = [
            {"role": "user", "content": "Old Q"},
            {"role": "assistant", "content": "Old A"},
        ]
        session["chat_reset_gen"] = 0
        session.save()

        def stream_that_triggers_reset():
            yield _fake_chunk(content="Partial ")
            # Simulate reset arriving mid-stream from the same visitor
            self.client.post("/api/chat/reset/")
            yield _fake_chunk(content="Final")

        with patch("core.chatbot.get_groq_client") as mock_client_fn:
            mock_client_fn.return_value.chat.completions.create.return_value = (
                stream_that_triggers_reset()
            )
            resp = self.client.post(
                "/api/chat/",
                data=json.dumps({"message": "New Q"}),
                content_type="application/json",
            )
            _parse_ndjson(resp)

        self.assertEqual(self.client.session.get("chat_history", []), [])

    def test_incomplete_or_error_stream_does_not_save_history(self):
        def failing_stream():
            yield _fake_chunk(content="Partial")
            raise APIConnectionError(request=None)

        with patch("core.chatbot.get_groq_client") as mock_client_fn:
            mock_client_fn.return_value.chat.completions.create.return_value = (
                failing_stream()
            )
            resp = self.client.post(
                "/api/chat/",
                data=json.dumps({"message": "Test error"}),
                content_type="application/json",
            )
            events = _parse_ndjson(resp)

        self.assertEqual(events[0], {"type": "delta", "content": "Partial"})
        self.assertEqual(events[1], {"type": "error", "message": NETWORK_ERROR_MESSAGE})
        self.assertEqual(self.client.session.get("chat_history", []), [])

    def test_input_validation_errors(self):
        self.assertEqual(self.client.get("/api/chat/").status_code, 405)

        empty_resp = self.client.post(
            "/api/chat/",
            data=json.dumps({"message": "   "}),
            content_type="application/json",
        )
        self.assertEqual(empty_resp.status_code, 400)

        long_msg = "x" * (settings.CHAT_MAX_MESSAGE_LENGTH + 1)
        long_resp = self.client.post(
            "/api/chat/",
            data=json.dumps({"message": long_msg}),
            content_type="application/json",
        )
        self.assertEqual(long_resp.status_code, 400)

        bad_json = self.client.post(
            "/api/chat/",
            data="not-json",
            content_type="application/json",
        )
        self.assertEqual(bad_json.status_code, 400)

    def test_csrf_protection_enforced(self):
        csrf_client = Client(enforce_csrf_checks=True)
        resp = csrf_client.post(
            "/api/chat/",
            data=json.dumps({"message": "Hello"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_groq_api_error_returns_friendly_message(self):
        with patch("core.chatbot.get_groq_client") as mock_client_fn:
            mock_client_fn.return_value.chat.completions.create.side_effect = APIError(
                message="Internal secret details",
                request=None,
                body=None,
            )
            resp = self.client.post(
                "/api/chat/",
                data=json.dumps({"message": "Trigger error"}),
                content_type="application/json",
            )
            events = _parse_ndjson(resp)

        self.assertEqual(events, [{"type": "error", "message": API_ERROR_MESSAGE}])
        self.assertNotIn("Internal secret details", json.dumps(events))

    def test_groq_rate_limit_error_returns_friendly_message(self):
        fake_response = SimpleNamespace(
            status_code=429, headers={"retry-after": "120"}, request=None
        )
        with patch("core.chatbot.get_groq_client") as mock_client_fn:
            mock_client_fn.return_value.chat.completions.create.side_effect = RateLimitError(
                message="429",
                response=fake_response,
                body=None,
            )
            resp = self.client.post(
                "/api/chat/",
                data=json.dumps({"message": "Trigger rate limit"}),
                content_type="application/json",
            )
            events = _parse_ndjson(resp)

        self.assertEqual(
            events,
            [
                {
                    "type": "error",
                    "message": f"{RATE_LIMIT_MESSAGE} Please wait about 2 minutes and try again.",
                }
            ],
        )
