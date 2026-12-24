import os
import json
import urllib.request
import time
import urllib.error

from dotenv import load_dotenv
from src.config import ROOT_DIR


load_dotenv(ROOT_DIR / ".env")


class LLMClient:

    def __init__(self):
        self.endpoint = os.getenv("LLM_ENDPOINT")
        self.api_key = os.getenv("LLM_API_KEY")
        self.model = os.getenv("LLM_MODEL")

    def complete(self, messages, tools=None):
        if not self.endpoint or not self.model:
            raise RuntimeError(
                "Не настроено подключение к LLM."
            )

        body = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "temperature": 0,
            "max_tokens": 2048
        }

        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"

        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            method="POST"
        )

        for attempt in range(3):
            try:
                with urllib.request.urlopen(
                        request, timeout=120
                ) as response:
                    result = json.loads(
                        response.read().decode("utf-8")
                    )

                break

            except (
                    urllib.error.URLError,
                    TimeoutError,
                    ConnectionError
            ) as exc:

                if isinstance(exc, urllib.error.HTTPError):
                    if exc.code not in (
                            408, 429, 500, 502, 503, 504
                    ):
                        raise

                if attempt == 2:
                    raise

                print(
                    f"LLM connection error: {exc}. "
                    f"Retry {attempt + 1}/2",
                    flush=True
                )

                time.sleep(5 * (attempt + 1))

        return result["choices"][0]["message"]