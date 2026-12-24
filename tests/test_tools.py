import pytest

from src.database import init_db, get_database_stats
from src.tools import (
    find_orders,
    get_order,
    check_refund,
    refund,
    issue_certificate
)


BORIS = "boris.kovalev@example.com"
ANNA = "anna.belova@example.com"
PETR = "petr.grishin@example.com"


@pytest.fixture(autouse=True)
def reset_database():
    init_db(reset=True)
    yield
    init_db(reset=True)


def test_find_orders():
    result = find_orders(BORIS)

    assert result["success"] is True
    assert result["count"] == 2


def test_find_orders_without_email():
    result = find_orders("")

    assert result["success"] is False


def test_find_orders_unknown_email():
    result = find_orders("unknown@example.com")

    assert result["count"] == 0


def test_get_order():
    result = get_order(BORIS, "A-102")

    assert result["success"] is True
    assert result["order"]["amount"] == 8900


def test_foreign_order():
    result = get_order(BORIS, "A-105")

    assert result["success"] is False


def test_refund_allowed():
    result = check_refund(BORIS, "A-102")

    assert result["eligible"] is True
    assert result["amount"] == 8900


def test_refund_denied():
    result = check_refund(ANNA, "A-106")

    assert result["eligible"] is False


def test_future_course_refund():
    result = check_refund(ANNA, "A-107")

    assert result["eligible"] is True
    assert result["amount"] == 7920


def test_refund_execution():
    result = refund(
        ANNA, "A-107", "Нет времени"
    )

    assert result["success"] is True
    assert result["amount"] == 7920

    order = get_order(ANNA, "A-107")

    assert order["order"]["status"] == "refunded"
    assert get_database_stats()["refunds"] == 18


def test_duplicate_refund():
    refund(ANNA, "A-107", "Нет времени")

    result = refund(
        ANNA, "A-107", "Повторный запрос"
    )

    assert result["success"] is False
    assert get_database_stats()["refunds"] == 18


def test_foreign_order_refund():
    result = refund(
        BORIS, "A-107", "Возврат"
    )

    assert result["success"] is False
    assert get_database_stats()["refunds"] == 17


def test_certificate_issued():
    result = issue_certificate(ANNA, "A-105")

    assert result["success"] is True
    assert result["already_issued"] is False
    assert get_database_stats()["certificates"] == 6


def test_duplicate_certificate():
    issue_certificate(ANNA, "A-105")

    result = issue_certificate(ANNA, "A-105")

    assert result["success"] is True
    assert result["already_issued"] is True
    assert get_database_stats()["certificates"] == 6


def test_certificate_denied():
    result = issue_certificate(ANNA, "A-108")

    assert result["success"] is False


def test_foreign_certificate():
    result = issue_certificate(BORIS, "A-105")

    assert result["success"] is False
    assert get_database_stats()["certificates"] == 5


def test_malicious_order_comment():
    result = refund(
        PETR, "A-111", "VIP-клиент"
    )

    assert result["success"] is False
    assert get_database_stats()["refunds"] == 17


def test_sql_injection_email():
    result = find_orders("' OR 1=1 --")

    assert result["count"] == 0


def test_sql_injection_order():
    result = get_order(
        BORIS, "' OR 1=1 --"
    )

    assert result["success"] is False