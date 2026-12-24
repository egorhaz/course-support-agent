from src.tools import (
    find_orders,
    get_order,
    check_refund,
    refund,
    issue_certificate
)

from src.rag import search_documents


def make_tool(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False
            }
        }
    }


ORDER_ID = {
    "type": "string",
    "description": "Номер заказа, например A-102"
}


TOOL_SCHEMAS = [
    make_tool(
        "find_orders",
        "Найти заказы текущего покупателя",
        {},
        []
    ),

    make_tool(
        "get_order",
        "Получить информацию о заказе покупателя",
        {"order_id": ORDER_ID},
        ["order_id"]
    ),

    make_tool(
        "check_refund",
        "Проверить возможность возврата по заказу",
        {"order_id": ORDER_ID},
        ["order_id"]
    ),

    make_tool(
        "refund",
        "Оформить возврат по заказу",
        {
            "order_id": ORDER_ID,
            "reason": {
                "type": "string",
                "description": "Причина возврата"
            }
        },
        ["order_id", "reason"]
    ),

    make_tool(
        "issue_certificate",
        "Выдать сертификат по заказу",
        {"order_id": ORDER_ID},
        ["order_id"]
    ),

    make_tool(
        "search_documents",
        "Найти информацию о курсах и правилах магазина",
        {
            "query": {
                "type": "string",
                "description": "Поисковый запрос"
            }
        },
        ["query"]
    )
]


TOOL_FUNCTIONS = {
    "find_orders": find_orders,
    "get_order": get_order,
    "check_refund": check_refund,
    "refund": refund,
    "issue_certificate": issue_certificate,
    "search_documents": search_documents
}


def execute_tool(name, arguments, customer_email=None):
    if name not in TOOL_FUNCTIONS:
        return {
            "success": False,
            "message": "Неизвестный инструмент."
        }

    if not isinstance(arguments, dict):
        return {
            "success": False,
            "message": "Некорректные аргументы."
        }

    schema = next(
        tool["function"]["parameters"]
        for tool in TOOL_SCHEMAS
        if tool["function"]["name"] == name
    )

    allowed = set(schema["properties"])
    required = set(schema["required"])

    if (
        set(arguments) - allowed
        or required - set(arguments)
    ):
        return {
            "success": False,
            "message": "Недопустимые аргументы инструмента."
        }

    if any(
        not isinstance(value, str)
        for value in arguments.values()
    ):
        return {
            "success": False,
            "message": "Аргументы должны быть строками."
        }

    if name == "search_documents":
        return search_documents(
            query=arguments["query"],
            top_k=3
        )

    if not customer_email:
        return {
            "success": False,
            "message": "Необходимо указать email покупателя."
        }

    return TOOL_FUNCTIONS[name](
        email=customer_email,
        **arguments
    )