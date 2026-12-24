from datetime import date
from contextlib import closing

from src.database import get_connection
from src.config import (
    TODAY,
    REFUND_DATE_THRESHOLD,
    REFUND_PROGRESS_THRESHOLD,
    CERTIFICATE_PROGRESS_THRESHOLD
)


ORDER_QUERY = """
    SELECT
        o.id AS order_id,
        c.email,
        co.title AS course,
        co.start_date,
        o.amount,
        o.status,
        o.created_at,
        o.progress_pct,
        o.comment
    FROM orders o
    JOIN customers c ON o.customer_id = c.id
    JOIN courses co ON o.course_id = co.id
"""


def error(message):
    return {
        "success": False,
        "message": message
    }


def _get_order(conn, email, order_id):
    if not email or not order_id:
        return None

    row = conn.execute(
        ORDER_QUERY + """
        WHERE LOWER(c.email) = LOWER(?)
        AND o.id = ?
        """,
        (email.strip(), order_id.strip().upper())
    ).fetchone()

    return dict(row) if row else None


def find_orders(email: str):
    if not email or not email.strip():
        return error("Необходимо указать email покупателя.")

    with closing(get_connection()) as conn:
        rows = conn.execute(
            ORDER_QUERY + """
            WHERE LOWER(c.email) = LOWER(?)
            ORDER BY o.created_at DESC
            """,
            (email.strip(),)
        ).fetchall()

    return {
        "success": True,
        "orders": [dict(row) for row in rows],
        "count": len(rows)
    }


def get_order(email: str, order_id: str):
    with closing(get_connection()) as conn:
        order = _get_order(conn, email, order_id)

    if order is None:
        return error("Заказ не найден для указанного email.")

    return {
        "success": True,
        "order": order
    }


def _refund_decision(order):
    if order["status"] == "refunded":
        return error("Возврат уже был оформлен.")

    if order["status"] == "cancelled":
        return error("Заказ отменён и не оплачен.")

    if order["status"] != "paid":
        return error("Заказ не оплачен.")

    start_date = date.fromisoformat(order["start_date"])
    payment_date = date.fromisoformat(order["created_at"])

    if start_date > TODAY:
        return {
            "success": True,
            "eligible": True,
            "amount": order["amount"],
            "message": "Курс ещё не начался."
        }

    if (
        payment_date >= REFUND_DATE_THRESHOLD
        and order["progress_pct"] < REFUND_PROGRESS_THRESHOLD
    ):
        return {
            "success": True,
            "eligible": True,
            "amount": order["amount"],
            "message": "Условия возврата выполнены."
        }

    return {
        "success": True,
        "eligible": False,
        "amount": 0,
        "message": "Заказ не соответствует условиям возврата."
    }


def check_refund(email: str, order_id: str):
    with closing(get_connection()) as conn:
        order = _get_order(conn, email, order_id)

    if order is None:
        return error("Заказ не найден для указанного email.")

    return _refund_decision(order)


def refund(email: str, order_id: str, reason: str):
    if not reason or not reason.strip():
        return error("Необходимо указать причину возврата.")

    with closing(get_connection()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            order = _get_order(conn, email, order_id)

            if order is None:
                return error(
                    "Заказ не найден для указанного email."
                )

            decision = _refund_decision(order)

            if not decision.get("eligible", False):
                return error(decision["message"])

            conn.execute(
                """
                INSERT INTO refunds (
                    order_id, amount, created_at, reason
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    order["order_id"],
                    order["amount"],
                    TODAY.isoformat(),
                    reason.strip()
                )
            )

            conn.execute(
                """
                UPDATE orders
                SET status = 'refunded'
                WHERE id = ?
                """,
                (order["order_id"],)
            )

    return {
        "success": True,
        "order_id": order["order_id"],
        "amount": order["amount"],
        "message": (
            "Возврат оформлен. "
            "Деньги поступят за 5–10 рабочих дней."
        )
    }


def issue_certificate(email: str, order_id: str):
    with closing(get_connection()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            order = _get_order(conn, email, order_id)

            if order is None:
                return error(
                    "Заказ не найден для указанного email."
                )

            existing = conn.execute(
                """
                SELECT created_at
                FROM certificates
                WHERE order_id = ?
                """,
                (order["order_id"],)
            ).fetchone()

            if existing:
                return {
                    "success": True,
                    "already_issued": True,
                    "created_at": existing["created_at"],
                    "message": "Сертификат уже был выдан."
                }

            if order["status"] != "paid":
                return error("Заказ должен быть оплачен.")

            if (
                order["progress_pct"]
                < CERTIFICATE_PROGRESS_THRESHOLD
            ):
                return error(
                    "Необходимо пройти не менее 80% курса."
                )

            conn.execute(
                """
                INSERT INTO certificates (
                    order_id, created_at
                )
                VALUES (?, ?)
                """,
                (
                    order["order_id"],
                    TODAY.isoformat()
                )
            )

    return {
        "success": True,
        "already_issued": False,
        "order_id": order["order_id"],
        "created_at": TODAY.isoformat(),
        "message": "Сертификат успешно выдан."
    }