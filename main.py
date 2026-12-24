import json

from src.agent import SupportAgent
from src.database import init_db


class MockLLM:

    def __init__(self):
        self.calls = 0

    def complete(self, messages, tools=None):
        self.calls += 1

        if self.calls == 1:
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_001",
                        "type": "function",
                        "function": {
                            "name": "check_refund",
                            "arguments": json.dumps({
                                "order_id": "A-102"
                            })
                        }
                    }
                ]
            }

        last_message = messages[-1]

        result = json.loads(
            last_message["content"]
        )

        if result.get("eligible"):
            answer = (
                "Возврат возможен. "
                f"Сумма: {result['amount']} ₽."
            )
        else:
            answer = result.get(
                "message",
                "Возврат невозможен."
            )

        return {
            "role": "assistant",
            "content": answer
        }


def main():
    init_db()

    agent = SupportAgent(
        mode="improved",
        client=MockLLM()
    )

    result = agent.run(
        "Мой email boris.kovalev@example.com. "
        "Могу ли я вернуть деньги за заказ A-102?"
    )

    print("\nAGENT RESULT")

    print(json.dumps(
        result,
        ensure_ascii=False,
        indent=2
    ))

    print("\nAGENT CHECK COMPLETED")


if __name__ == "__main__":
    main()