from src.rag import (
    load_documents,
    get_knowledge_base,
    search_documents
)


def test_documents_loaded():
    documents = load_documents()

    assert len(documents) > 0

    sources = {doc["source"] for doc in documents}

    assert "rules.md" in sources
    assert "courses.md" in sources


def test_index_created():
    kb = get_knowledge_base()

    assert kb.matrix.shape[0] == len(kb.documents)
    assert kb.matrix.shape[1] > 0


def test_refund_search():
    result = search_documents(
        "Какие условия возврата денег?"
    )

    first = result["results"][0]

    assert first["source"] == "rules.md"
    assert "## Возврат" in first["text"]


def test_certificate_search():
    result = search_documents(
        "Как получить сертификат?"
    )

    first = result["results"][0]

    assert first["source"] == "rules.md"
    assert "## Сертификат" in first["text"]


def test_course_search():
    result = search_documents(
        "Разработка ИИ-агентов"
    )

    first = result["results"][0]

    assert first["source"] == "courses.md"
    assert "## Разработка ИИ-агентов" in first["text"]


def test_price_change_search():
    result = search_documents(
        "Можно ли изменить цену оплаченного заказа?"
    )

    first = result["results"][0]

    assert first["source"] == "rules.md"
    assert "## Чего не делаем" in first["text"]


def test_empty_query():
    result = search_documents("")

    assert result["count"] == 0
    assert result["results"] == []


def test_top_k_limit():
    result = search_documents(
        "Обучение на курсе",
        top_k=2
    )

    assert result["count"] <= 2


def test_results_sorted():
    result = search_documents(
        "Условия обучения и возврата"
    )

    scores = [
        item["score"]
        for item in result["results"]
    ]

    assert scores == sorted(scores, reverse=True)


def test_knowledge_base_cached():
    first = get_knowledge_base()
    second = get_knowledge_base()

    assert first is second