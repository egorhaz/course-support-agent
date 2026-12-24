import streamlit as st

from src.agent import SupportAgent
from src.database import init_db


st.set_page_config(
    page_title="Course Support Agent",
    layout="centered"
)

init_db()

st.title("Course Support Agent")
st.caption("ИИ-ассистент магазина онлайн-курсов")

with st.sidebar:
    st.header("Настройки")

    mode = st.selectbox(
        "Версия агента",
        ["improved", "baseline"]
    )

    show_metrics = st.checkbox(
        "Показывать метрики",
        value=True
    )

    reset = st.button("Новый диалог")

    st.divider()

    st.markdown(
        """
        **Возможности агента:**

        - Информация о курсах
        - Просмотр заказов
        - Проверка и оформление возвратов
        - Выдача сертификатов
        """
    )

    st.caption(
        "Дата магазина: 15 декабря 2026"
    )


if (
    "agent" not in st.session_state
    or st.session_state.get("mode") != mode
    or reset
):
    st.session_state.agent = SupportAgent(
        mode=mode
    )

    st.session_state.mode = mode
    st.session_state.messages = []


agent = st.session_state.agent

with st.sidebar:
    st.subheader("Текущая сессия")

    st.write(
        "Email:",
        agent.customer_email or "Не указан"
    )


def display_metrics(result):
    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Итерации",
        result["steps"]
    )

    col2.metric(
        "Tool calls",
        result["tool_calls"]
    )

    col3.metric(
        "Время",
        f"{result['duration_seconds']:.2f} с"
    )

    st.caption(
        f"Статус: {result['status']}"
    )

    st.caption(
        f"Trace ID: {result['trace_id']}"
    )


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

        if (
            show_metrics
            and "result" in message
        ):
            with st.expander("Метрики выполнения"):
                display_metrics(message["result"])


prompt = st.chat_input(
    "Введите ваш вопрос..."
)

if prompt:
    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Агент обрабатывает запрос..."):
            result = agent.run(prompt)

        st.markdown(result["answer"])

        if result["status"] != "completed":
            st.warning(
                "Запрос завершился с ошибкой "
                "или достиг ограничения выполнения."
            )

        if show_metrics:
            with st.expander("Метрики выполнения"):
                display_metrics(result)

    st.session_state.messages.append({
        "role": "assistant",
        "content": result["answer"],
        "result": result
    })

    st.rerun()