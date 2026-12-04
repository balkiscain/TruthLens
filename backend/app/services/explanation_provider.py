"""Provider-neutral LLM contract for explanations and the GLM-5.3-Flash adapter.

Explanation providers improve wording only. They never change scores, categories
or assessments, and operational failures never leak prompts, keys or payloads.
"""

from __future__ import annotations

import http.client
import json
import re
from typing import Literal, Protocol

from app.config import Settings, settings

ExplanationFailure = Literal['not_configured', 'timeout', 'network_error', 'rate_limited',
                             'authentication_error', 'malformed_response', 'provider_error']


class ExplanationProviderError(Exception):
    """A safe operational error code; never include provider bodies, prompts or keys."""

    def __init__(self, code: ExplanationFailure):
        self.code = code
        super().__init__(code)


class ExplanationProvider(Protocol):
    """Return the assistant message content, or raise ExplanationProviderError."""

    name: str

    def complete(self, messages: tuple[dict[str, str], ...], *, max_tokens: int) -> str: ...


_MAX_BODY = 512 * 1024
_KEY = re.compile(r'[A-Za-z0-9._:-]+')


class GlmFlashExplanationProvider:
    """POST an OpenAI-compatible chat completion to the Zhipu GLM-5.3-Flash endpoint.

    GLM-5.3-Flash always reasons; only `message.content` is returned and the
    separate `reasoning_content` field is ignored.
    """

    name = 'glm-5.3-flash'

    def __init__(self, config: Settings = settings):
        secret = config.glm_api_key
        self._key = secret.get_secret_value().strip() if secret else ''
        self._host = (config.glm_base_url or 'open.bigmodel.cn').strip()
        self._model = (config.glm_model or 'glm-5.3-flash').strip()
        self._timeout = config.glm_timeout_seconds

    def complete(self, messages: tuple[dict[str, str], ...], *, max_tokens: int) -> str:
        if not _KEY.fullmatch(self._key):
            raise ExplanationProviderError('not_configured')
        body = json.dumps({
            'model': self._model,
            'messages': [dict(message) for message in messages],
            'temperature': 0.2,
            'max_tokens': max_tokens,
            'stream': False,
        }).encode('utf-8')
        connection = http.client.HTTPSConnection(self._host, timeout=self._timeout)
        try:
            connection.request('POST', '/api/paas/v4/chat/completions', body=body, headers={
                'Authorization': f'Bearer {self._key}', 'Content-Type': 'application/json',
            })
            response = connection.getresponse()
            if response.status in {401, 403}:
                raise ExplanationProviderError('authentication_error')
            if response.status == 429:
                raise ExplanationProviderError('rate_limited')
            if response.status != 200:
                raise ExplanationProviderError('provider_error')
            data = response.read(_MAX_BODY + 1)
            if len(data) > _MAX_BODY:
                raise ExplanationProviderError('malformed_response')
            return _extract_content(data)
        except TimeoutError:
            raise ExplanationProviderError('timeout') from None
        except http.client.IncompleteRead:
            raise ExplanationProviderError('malformed_response') from None
        except (OSError, http.client.HTTPException):
            raise ExplanationProviderError('network_error') from None
        finally:
            connection.close()


def _extract_content(data: bytes) -> str:
    try:
        payload = json.loads(data)
    except (ValueError, RecursionError):
        raise ExplanationProviderError('malformed_response') from None
    if not isinstance(payload, dict):
        raise ExplanationProviderError('malformed_response')
    choices = payload.get('choices')
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ExplanationProviderError('malformed_response')
    message = choices[0].get('message')
    if not isinstance(message, dict):
        raise ExplanationProviderError('malformed_response')
    content = message.get('content')  # final answer; reasoning_content is never used
    if not isinstance(content, str) or not content.strip():
        raise ExplanationProviderError('malformed_response')
    return content
