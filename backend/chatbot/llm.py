
"""Modular LLM provider. Works with OpenAI-compatible APIs such as Gemini."""

import time
from django.conf import settings

FALLBACK_NOTE = "\n\n> *Fallback mode: no AI model is connected (add your key to backend/.env).*"


class OpenAIProvider:
    def complete(self, system, messages):
        from openai import OpenAI

        client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
            timeout=120,
            max_retries=0,
        )

        request = {
            "model": settings.LLM_MODEL,
            "messages": [
                {"role": "system", "content": system}
            ] + messages,
        }

        # Retry once for temporary network or Gemini server failures.
        for attempt in range(2):
            try:
                response = client.chat.completions.create(**request)
                return response.choices[0].message.content

            except Exception as error:
                error_name = type(error).__name__

                temporary_errors = (
                    "APITimeoutError",
                    "APIConnectionError",
                    "InternalServerError",
                    "RateLimitError",
                )

                if error_name in temporary_errors and attempt == 0:
                    time.sleep(3)
                    continue

                raise


def get_provider():
    return OpenAIProvider() if settings.OPENAI_API_KEY else None
