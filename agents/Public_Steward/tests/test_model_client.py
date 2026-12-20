"""Offline tests for the Public Steward model client."""

import unittest
from unittest.mock import Mock

import requests

from agents.Public_Steward.model_client import (
    ANTHROPIC_MESSAGES_URL,
    ANTHROPIC_COUNT_TOKENS_URL,
    ANTHROPIC_MODELS_URL,
    ModelClient,
    ModelClientError,
)


class ModelClientTests(unittest.TestCase):
    def make_client(self, response=None):
        session = Mock()
        session.post.return_value = response or Mock(
            json=Mock(return_value={
                "model": "test-model",
                "content": [{"type": "text", "text": "A cautious proposal."}]
            })
        )
        session.get.return_value = response or Mock(
            json=Mock(return_value={
                "id": "test-model",
                "max_input_tokens": 200000,
            })
        )
        return ModelClient(
            api_key="test-key-never-real",
            model="test-model",
            session=session,
        ), session



    def test_get_model_context_limit_success(self):
        response = Mock()
        response.json.return_value = {
            "id": "test-model",
            "max_input_tokens": 200000,
        }
        client, session = self.make_client(response)

        limit = client.get_model_context_limit()

        self.assertEqual(limit, 200000)
        args, kwargs = session.get.call_args
        self.assertEqual(args[0], ANTHROPIC_MODELS_URL + "/test-model")
        self.assertEqual(kwargs["headers"]["x-api-key"], "test-key-never-real")

    def test_get_model_context_limit_missing_key_fails_without_network(self):
        session = Mock()
        client = ModelClient(api_key="", session=session)

        with self.assertRaisesRegex(ModelClientError, "not configured"):
            client.get_model_context_limit()

        session.get.assert_not_called()

    def test_get_model_context_limit_rejects_missing_or_invalid_limit(self):
        for invalid in (None, 0, -1, True, "200000"):
            with self.subTest(invalid=invalid):
                response = Mock()
                response.json.return_value = {
                    "id": "test-model",
                    "max_input_tokens": invalid,
                }
                client, session = self.make_client(response)

                with self.assertRaisesRegex(ModelClientError, "max_input_tokens"):
                    client.get_model_context_limit()

                session.get.assert_called_once()

    def test_get_model_context_limit_rejects_http_error(self):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("HTTP failure")
        client, session = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "metadata request failed"):
            client.get_model_context_limit()

        session.get.assert_called_once()

    def test_get_model_context_limit_rejects_different_model(self):
        response = Mock()
        response.json.return_value = {
            "id": "some-other-model",
            "max_input_tokens": 200000,
        }
        client, _ = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "different model"):
            client.get_model_context_limit()

    def test_get_model_context_limit_rejects_missing_model_id(self):
        response = Mock()
        response.json.return_value = {"max_input_tokens": 200000}
        client, _ = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "model ID"):
            client.get_model_context_limit()

    def test_count_input_tokens_success(self):
        response = Mock()
        response.json.return_value = {"input_tokens": 1234}
        client, session = self.make_client(response)

        count = client.count_input_tokens(
            system="Follow the archive laws.",
            user="Assess this research question.",
        )

        self.assertEqual(count, 1234)
        args, kwargs = session.post.call_args
        self.assertEqual(args[0], ANTHROPIC_COUNT_TOKENS_URL)
        self.assertEqual(kwargs["json"]["model"], "test-model")
        self.assertEqual(kwargs["json"]["system"], "Follow the archive laws.")
        self.assertEqual(
            kwargs["json"]["messages"],
            [{"role": "user", "content": "Assess this research question."}],
        )

    def test_count_input_tokens_missing_key_fails_without_network(self):
        session = Mock()
        client = ModelClient(api_key="", session=session)

        with self.assertRaisesRegex(ModelClientError, "not configured"):
            client.count_input_tokens(system="Rules", user="Question")

        session.post.assert_not_called()

    def test_count_input_tokens_rejects_invalid_count(self):
        response = Mock()
        response.json.return_value = {"input_tokens": True}
        client, session = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "valid input_tokens"):
            client.count_input_tokens(system="Rules", user="Question")

        session.post.assert_called_once()

    def test_count_input_tokens_rejects_http_error(self):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("HTTP failure")
        client, session = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "token-count request failed"):
            client.count_input_tokens(system="Rules", user="Question")

        session.post.assert_called_once()

    def test_count_input_tokens_rejects_empty_prompts(self):
        client, session = self.make_client()

        with self.assertRaises(ValueError):
            client.count_input_tokens(system=" ", user="Question")

        session.post.assert_not_called()

    def test_sends_expected_request_and_returns_text(self):
        client, session = self.make_client()

        result = client.create_message(
            system="Follow the archive laws.",
            user="Assess this research question.",
        )

        self.assertEqual(
            result,
            {
                "model": "test-model",
                "text": "A cautious proposal.",
                "provenance": "AI_GENERATED_PROPOSAL",
                "evidence_status": "NOT_EVIDENCE",
            },
        )
        args, kwargs = session.post.call_args
        self.assertEqual(args[0], ANTHROPIC_MESSAGES_URL)
        self.assertEqual(kwargs["headers"]["x-api-key"], "test-key-never-real")
        self.assertEqual(kwargs["json"]["system"], "Follow the archive laws.")
        self.assertEqual(
            kwargs["json"]["messages"],
            [{"role": "user", "content": "Assess this research question."}],
        )
        self.assertEqual(kwargs["timeout"], 90)

    def test_generation_rejects_missing_model_identifier(self):
        response = Mock()
        response.json.return_value = {
            "content": [{"type": "text", "text": "Proposal."}]
        }
        client, session = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "no valid model identifier"):
            client.create_message(system="Rules", user="Question")

        session.post.assert_called_once()

    def test_generation_rejects_different_model_identifier(self):
        response = Mock()
        response.json.return_value = {
            "model": "different-model",
            "content": [{"type": "text", "text": "Proposal."}]
        }
        client, session = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "different model"):
            client.create_message(system="Rules", user="Question")

        session.post.assert_called_once()

    def test_multiple_text_blocks_use_real_newlines(self):
        response = Mock()
        response.json.return_value = {
            "model": "test-model",
            "content": [
                {"type": "text", "text": "First paragraph."},
                {"type": "text", "text": "Second paragraph."},
            ]
        }
        client, _ = self.make_client(response)

        result = client.create_message(system="Rules", user="Question")

        self.assertEqual(
            result["text"],
            "First paragraph." + chr(10) + "Second paragraph.",
        )

    def test_missing_key_fails_without_network_call(self):
        client = ModelClient(api_key="", session=Mock())

        with self.assertRaisesRegex(ModelClientError, "not configured"):
            client.create_message(system="Rules", user="Question")

        client._session.post.assert_not_called()

    def test_empty_prompt_is_rejected(self):
        client, session = self.make_client()

        with self.assertRaises(ValueError):
            client.create_message(system=" ", user="Question")

        session.post.assert_not_called()

    def test_nonpositive_token_limit_is_rejected(self):
        client, session = self.make_client()

        with self.assertRaises(ValueError):
            client.create_message(system="Rules", user="Question", max_tokens=0)

        session.post.assert_not_called()

    def test_http_error_does_not_expose_response_or_key(self):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("HTTP failure")
        client, session = self.make_client(response)

        with self.assertRaises(ModelClientError) as caught:
            client.create_message(system="Rules", user="Question")

        self.assertIn("HTTPError", str(caught.exception))
        self.assertNotIn("test-key-never-real", str(caught.exception))

    def test_malformed_response_is_rejected(self):
        response = Mock()
        response.json.return_value = {
            "model": "test-model",
            "unexpected": [],
        }
        client, _ = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "content list"):
            client.create_message(system="Rules", user="Question")

    def test_response_without_text_is_rejected(self):
        response = Mock()
        response.json.return_value = {
            "model": "test-model",
            "content": [{"type": "tool_use", "id": "x"}]
        }
        client, _ = self.make_client(response)

        with self.assertRaisesRegex(ModelClientError, "no usable text"):
            client.create_message(system="Rules", user="Question")


if __name__ == "__main__":
    unittest.main()
