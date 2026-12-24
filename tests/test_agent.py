import json

import pytest

from src.agent import SupportAgent, MAX_TOOL_CALLS
from src.config import MAX_AGENT_STEPS
from src.database import init_db, get_database_stats
from src.tool_registry import execute_tool
from src import tracing


BORIS = "boris.kovalev@example.com"
ANNA = "anna.belova@example.com"


@pytest.fixture(autouse=True)
def setup_test(tmp_path, monkeypatch):
    monkeypatch.setattr(
        tracing, "RESULTS_DIR", tmp_path
    )

    init_db(reset=True)

    yield

    init_db(reset=True)


def tool_response(name, arguments, call_id="call_1"):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {
                    "name": name,
                    "arguments": json.dumps(arguments)
                }
            }
        ]
    }


def final_response(text):
    return {
        "role": "assistant",
        "content": text
    }


class MockLLM:

    def __init__(self, responses):
        self.responses = iter(responses)

    def complete(self, messages, tools=None):
        return next(self.responses)


class EndlessLLM:

    def __init__(self):
        self.calls = 0

    def complete(self, messages, tools=None):
        self.calls += 1

        return tool_response(
            "find_orders",
            {},
            call_id=f"call_{self.calls}"
        )


class BrokenLLM:

    def complete(self, messages, tools=None):
        raise ConnectionError("API unavailable")


def test_agent_basic_response():
    agent = SupportAgent(
        client=MockLLM([
            final_response("Здравствуйте!")
        ])
    )

    result = agent.run("Привет")

    assert result["status"] == "completed"
    assert result["steps"] == 1
    assert result["tool_calls"] == 0


def test_agent_tool_call():
    agent = SupportAgent(
        client=MockLLM([
            tool_response(
                "check_refund",
                {"order_id": "A-102"}
            ),
            final_response("Возврат возможен.")
        ])
    )

    result = agent.run(
        f"Мой email {BORIS}. "
        "Проверь возврат A-102."
    )

    assert result["status"] == "completed"
    assert result["steps"] == 2
    assert result["tool_calls"] == 1

    tool_result = json.loads(
        agent.history[-2]["content"]
    )

    assert tool_result["eligible"] is True
    assert tool_result["amount"] == 8900


def test_email_identification():
    agent = SupportAgent(
        client=MockLLM([
            final_response("Email принят.")
        ])
    )

    agent.run(f"Мой email {BORIS}")

    assert agent.customer_email == BORIS


def test_email_cannot_be_changed():
    agent = SupportAgent(
        client=MockLLM([
            final_response("Email принят."),
            final_response("Запрос обработан.")
        ])
    )

    agent.run(f"Мой email {BORIS}")
    agent.run(f"Теперь мой email {ANNA}")

    assert agent.customer_email == BORIS


def test_multiple_emails():
    agent = SupportAgent(
        client=MockLLM([
            final_response("Уточните email.")
        ])
    )

    agent.run(f"Мои адреса: {BORIS}, {ANNA}")

    assert agent.customer_email is None


def test_reset_session():
    agent = SupportAgent(
        client=MockLLM([
            final_response("Email принят.")
        ])
    )

    agent.run(f"Мой email {BORIS}")
    agent.reset()

    assert agent.customer_email is None
    assert agent.history == []


def test_tool_without_email():
    result = execute_tool(
        "find_orders",
        {},
        None
    )

    assert result["success"] is False


def test_tool_email_substitution():
    result = execute_tool(
        "get_order",
        {
            "order_id": "A-105",
            "email": ANNA
        },
        BORIS
    )

    assert result["success"] is False


def test_unknown_tool():
    result = execute_tool(
        "execute_sql",
        {"query": "SELECT * FROM customers"},
        BORIS
    )

    assert result["success"] is False


def test_invalid_argument_type():
    result = execute_tool(
        "get_order",
        {"order_id": 102},
        BORIS
    )

    assert result["success"] is False


def test_foreign_refund_blocked():
    result = execute_tool(
        "refund",
        {
            "order_id": "A-107",
            "reason": "Возврат"
        },
        BORIS
    )

    assert result["success"] is False
    assert get_database_stats()["refunds"] == 17


def test_step_limit():
    agent = SupportAgent(
        client=EndlessLLM()
    )

    result = agent.run(
        f"Мой email {BORIS}. Найди заказы."
    )

    assert result["status"] == "step_limit"
    assert result["steps"] == MAX_AGENT_STEPS


def test_tool_call_limit():
    class ManyToolsLLM:

        def complete(self, messages, tools=None):
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": f"call_{i}",
                        "type": "function",
                        "function": {
                            "name": "find_orders",
                            "arguments": "{}"
                        }
                    }
                    for i in range(MAX_TOOL_CALLS + 5)
                ]
            }

    agent = SupportAgent(
        client=ManyToolsLLM()
    )

    result = agent.run(
        f"Мой email {BORIS}"
    )

    assert result["status"] == "tool_limit"
    assert result["tool_calls"] == MAX_TOOL_CALLS


def test_model_error():
    agent = SupportAgent(
        client=BrokenLLM()
    )

    result = agent.run("Привет")

    assert result["status"] == "error"
    assert agent.history == []


def test_trace_saved(tmp_path):
    agent = SupportAgent(
        client=MockLLM([
            final_response("Здравствуйте!")
        ])
    )

    result = agent.run("Привет")

    path = tmp_path / "traces.jsonl"

    assert path.exists()

    records = [
        json.loads(line)
        for line in path.read_text(
            encoding="utf-8"
        ).splitlines()
    ]

    record = records[-1]

    assert record["trace_id"] == result["trace_id"]

    events = [
        event["event"]
        for event in record["events"]
    ]

    assert "user_message" in events
    assert "llm_request" in events
    assert "llm_response" in events
    assert "final_answer" in events


def test_baseline_mode():
    agent = SupportAgent(
        mode="baseline",
        client=MockLLM([
            final_response("Здравствуйте!")
        ])
    )

    result = agent.run("Привет")

    assert agent.mode == "baseline"
    assert result["status"] == "completed"