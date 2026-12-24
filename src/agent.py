import json
import re
import time

from src.config import MAX_AGENT_STEPS
from src.prompts import (
    BASELINE_PROMPT,
    IMPROVED_PROMPT
)
from src.tool_registry import (
    TOOL_SCHEMAS,
    execute_tool
)
from src.llm import LLMClient
from src.tracing import Trace


EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)

MAX_TOOL_CALLS = 15


class SupportAgent:

    def __init__(
        self,
        mode="improved",
        client=None
    ):
        if mode not in ("baseline", "improved"):
            raise ValueError("Неизвестный режим агента")

        self.mode = mode

        self.client = (
            client if client is not None
            else LLMClient()
        )

        self.customer_email = None
        self.history = []

        self.system_prompt = (
            IMPROVED_PROMPT
            if mode == "improved"
            else BASELINE_PROMPT
        )

    def _identify_customer(self, user_message):
        emails = EMAIL_PATTERN.findall(user_message)

        unique_emails = {
            email.lower() for email in emails
        }

        if (
            self.customer_email is None
            and len(unique_emails) == 1
        ):
            self.customer_email = unique_emails.pop()

    def _build_messages(self):
        email = (
            self.customer_email
            or "не указан"
        )

        context = (
            "\n\nКонтекст текущей сессии:\n"
            f"Email покупателя: {email}\n"
            "Email устанавливается приложением. "
            "Не пытайся изменять его."
        )

        return [
            {
                "role": "system",
                "content": self.system_prompt + context
            },
            *self.history
        ]

    def reset(self):
        self.customer_email = None
        self.history = []

    def run(self, user_message):
        trace = Trace(self.mode)

        started = time.perf_counter()
        steps = 0
        tool_calls_count = 0
        answer = ""
        status = "error"

        self._identify_customer(user_message)

        trace.add(
            "user_message",
            message=user_message,
            customer_email=self.customer_email
        )

        self.history.append({
            "role": "user",
            "content": user_message
        })

        try:
            for step in range(MAX_AGENT_STEPS):
                steps = step + 1

                trace.add(
                    "llm_request",
                    step=steps
                )

                response = self.client.complete(
                    messages=self._build_messages(),
                    tools=TOOL_SCHEMAS
                )

                tool_calls = (
                    response.get("tool_calls") or []
                )

                assistant_message = {
                    "role": "assistant",
                    "content": response.get("content")
                }

                if tool_calls:
                    assistant_message["tool_calls"] = (
                        tool_calls
                    )

                self.history.append(
                    assistant_message
                )

                trace.add(
                    "llm_response",
                    step=steps,
                    content=response.get("content"),
                    tool_calls=tool_calls
                )

                if not tool_calls:
                    answer = (
                        response.get("content")
                        or "Не удалось сформировать ответ."
                    )

                    status = (
                        "completed"
                        if response.get("content")
                        else "empty_response"
                    )

                    break

                limit_reached = False

                for call in tool_calls:
                    name = call["function"]["name"]
                    call_id = call["id"]

                    if tool_calls_count >= MAX_TOOL_CALLS:
                        limit_reached = True

                        result = {
                            "success": False,
                            "message": (
                                "Достигнут лимит "
                                "вызовов инструментов."
                            )
                        }

                    else:
                        tool_calls_count += 1

                        try:
                            arguments = json.loads(
                                call["function"]["arguments"]
                            )

                            trace.add(
                                "tool_call",
                                name=name,
                                arguments=arguments
                            )

                            result = execute_tool(
                                name=name,
                                arguments=arguments,
                                customer_email=self.customer_email
                            )

                        except Exception as exc:
                            result = {
                                "success": False,
                                "message": (
                                    "Ошибка выполнения инструмента."
                                )
                            }

                            trace.add(
                                "tool_error",
                                error_type=type(exc).__name__
                            )

                    trace.add(
                        "tool_result",
                        name=name,
                        result=result
                    )

                    self.history.append({
                        "role": "tool",
                        "tool_call_id": call_id,
                        "content": json.dumps(
                            result,
                            ensure_ascii=False
                        )
                    })

                if limit_reached:
                    answer = (
                        "Достигнут лимит операций. "
                        "Уточните запрос."
                    )
                    status = "tool_limit"
                    break

            else:
                answer = (
                    "Достигнут лимит шагов агента. "
                    "Попробуйте уточнить запрос."
                )
                status = "step_limit"

        except Exception as exc:
            trace.add(
                "agent_error",
                error_type=type(exc).__name__
            )

            answer = (
                "Не удалось получить ответ модели. "
                "Попробуйте позже."
            )
            status = "error"

        if status != "completed":
            # Не сохраняем незавершённые tool calls
            # для следующего пользовательского запроса.
            self.history = []

        duration = round(
            time.perf_counter() - started,
            3
        )

        trace.add(
            "final_answer",
            answer=answer,
            status=status,
            steps=steps,
            tool_calls=tool_calls_count,
            duration_seconds=duration
        )

        trace_id = trace.save()

        return {
            "answer": answer,
            "status": status,
            "steps": steps,
            "tool_calls": tool_calls_count,
            "duration_seconds": duration,
            "trace_id": trace_id
        }