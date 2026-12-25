"""Mocked local-classifier contract checks (no model or TMS required)."""
import json
import os
import unittest
from unittest.mock import patch

import httpx
from engine import classifier


class ClassifierTests(unittest.TestCase):
    def test_local_structured_unicode_request(self):
        with patch.dict(os.environ, {"USE_OLLAMA": "1"}), patch("engine.httpx.Client") as factory:
            client = factory.return_value.__enter__.return_value
            response = client.post.return_value
            response.raise_for_status.return_value.json.return_value = {
                "message": {"content": '{"intent":"address_update"}'}
            }
            self.assertEqual(classifier("घर का नंबर 123 गलत है।", None, "hi"), "address_update")
            self.assertFalse(factory.call_args.kwargs["trust_env"])
            args, kwargs = client.post.call_args
            self.assertEqual(args[0], "http://127.0.0.1:11434/api/chat")
            payload = kwargs["json"]
            self.assertEqual(payload["model"], "qwen3:4b")
            content = payload["messages"][-1]["content"]
            self.assertIn("घर", content)
            self.assertNotIn("123", content)
            self.assertEqual(json.loads(content)["language"], "hi")

    def test_invalid_model_output_and_transport_failure(self):
        with patch.dict(os.environ, {"USE_OLLAMA": "1"}), patch("engine.httpx.Client") as factory:
            client = factory.return_value.__enter__.return_value
            response = client.post.return_value
            response.raise_for_status.return_value.json.return_value = {
                "message": {"content": '{"intent":"execute_now"}'}
            }
            self.assertEqual(classifier("test", None, "en"), "handoff")
            client.post.side_effect = httpx.ConnectError("test failure")
            self.assertEqual(classifier("test", None, "en"), "handoff")

    def test_disabled_model_never_calls_http(self):
        with patch.dict(os.environ, {"USE_OLLAMA": "0"}), patch("engine.httpx.Client") as factory:
            self.assertEqual(classifier("test", None, "en"), "redirect")
            factory.assert_not_called()
