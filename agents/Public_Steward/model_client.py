"""Small, testable Anthropic client for the Public Steward.

Model output is untrusted research assistance. This module does not grant
permission to edit archive files, promote evidence, or perform external actions.
"""

import os
from typing import Any

import requests


ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_COUNT_TOKENS_URL = ANTHROPIC_MESSAGES_URL + "/count_tokens"
ANTHROPIC_MODELS_URL = "https://api.anthropic.com/v1/models"
DEFAULT_MODEL = "claude-sonnet-4-6"
DEFAULT_TIMEOUT = 90


class ModelClientError(RuntimeError):
    """Raised when the model cannot return a usable response."""


class ModelClient:
    """Minimal Anthropic Messages API client with an injectable HTTP session."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        session: Any = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else os.environ.get(
            "ANTHROPIC_API_KEY"
        )
        self.model = model or os.environ.get(
            "STEWARD_MODEL", DEFAULT_MODEL
        )
        self.timeout = timeout
        self._session = session if session is not None else requests

    def create_message(
        self,
        *,
        system: str,
        user: str,
        max_tokens: int = 2000,
    ) -> dict[str, str]:
        """Return model text and model identifier; never treats output as evidence."""
        if not self._api_key:
            raise ModelClientError(
                "ANTHROPIC_API_KEY is not configured."
            )
        if not system.strip() or not user.strip():
            raise ValueError("System and user prompts must not be empty.")
        if max_tokens < 1:
            raise ValueError("max_tokens must be positive.")

        payload = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        try:
            response = self._session.post(
                ANTHROPIC_MESSAGES_URL,
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            raise ModelClientError(
                f"Anthropic request failed: {type(exc).__name__}."
            ) from exc
        except (ValueError, TypeError) as exc:
            raise ModelClientError(
                "Anthropic returned invalid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise ModelClientError("Anthropic response was not an object.")

        response_model = data.get("model")
        if not isinstance(response_model, str) or not response_model.strip():
            raise ModelClientError(
                "Anthropic response has no valid model identifier."
            )
        if response_model != self.model:
            raise ModelClientError(
                "Anthropic response came from a different model."
            )

        blocks = data.get("content")
        if not isinstance(blocks, list):
            raise ModelClientError("Anthropic response has no content list.")

        text_parts = [
            block["text"]
            for block in blocks
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ]
        result_text = "\n".join(text_parts).strip()
        if not result_text:
            raise ModelClientError(
                "Anthropic response contained no usable text."
            )

        return {
            "model": response_model,
            "text": result_text,
            "provenance": "AI_GENERATED_PROPOSAL",
            "evidence_status": "NOT_EVIDENCE",
        }



    def get_model_context_limit(self) -> int:
        """Retrieve the configured model's advertised maximum input tokens."""
        if not self._api_key:
            raise ModelClientError("ANTHROPIC_API_KEY is not configured.")
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("An explicit model identifier is required.")

        url = ANTHROPIC_MODELS_URL + "/" + self.model

        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        try:
            response = self._session.get(
                url,
                headers=headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            raise ModelClientError(
                f"Anthropic model metadata request failed: {type(exc).__name__}."
            ) from exc
        except (ValueError, TypeError) as exc:
            raise ModelClientError(
                "Anthropic model metadata contained invalid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise ModelClientError("Anthropic model metadata was not an object.")

        model_id = data.get("id")
        if not isinstance(model_id, str) or not model_id.strip():
            raise ModelClientError("Anthropic model metadata has no valid model ID.")
        if model_id != self.model:
            raise ModelClientError(
                "Anthropic returned metadata for a different model."
            )

        limit = data.get("max_input_tokens")
        if type(limit) is not int or limit <= 0:
            raise ModelClientError(
                "Anthropic model metadata has no valid positive max_input_tokens."
            )

        return limit


    def count_input_tokens(self, *, system: str, user: str) -> int:
        """Count model-specific input tokens without generating a response."""
        if not self._api_key:
            raise ModelClientError("ANTHROPIC_API_KEY is not configured.")
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("An explicit model identifier is required.")
        if not isinstance(system, str) or not system.strip():
            raise ValueError("System prompt must not be empty.")
        if not isinstance(user, str) or not user.strip():
            raise ValueError("User prompt must not be empty.")

        payload = {
            "model": self.model,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        try:
            response = self._session.post(
                ANTHROPIC_COUNT_TOKENS_URL,
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            raise ModelClientError(
                f"Anthropic token-count request failed: {type(exc).__name__}."
            ) from exc
        except (ValueError, TypeError) as exc:
            raise ModelClientError(
                "Anthropic token-count response contained invalid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise ModelClientError("Anthropic token-count response was not an object.")

        count = data.get("input_tokens")
        if type(count) is not int or count < 0:
            raise ModelClientError(
                "Anthropic token-count response has no valid input_tokens value."
            )

        return count
