from unittest.mock import MagicMock, Mock

import pytest

from laboratory import ai_service
from laboratory.ai_service import (
    AI_MODEL,
    SYSTEM_PROMPT,
    analyze_laboratory,
    analyze_laboratory_sections,
)


@pytest.fixture
def api_key(monkeypatch):
    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "test-api-key",
    )

    return "test-api-key"


@pytest.fixture
def gemini_client(monkeypatch, api_key):
    client = MagicMock()

    client.__enter__.return_value = client
    client.__exit__.return_value = False

    client.models.generate_content.return_value = Mock(text="Лабораторное заключение.")

    factory = Mock(return_value=client)

    monkeypatch.setattr(
        ai_service.genai,
        "Client",
        factory,
    )

    return client, factory


@pytest.mark.parametrize(
    "analyses",
    [
        "",
        " ",
        "   ",
        "\n",
        "\t",
        "\n\t ",
    ],
)
def test_analyze_laboratory_empty_data(
    analyses,
    gemini_client,
):
    _, factory = gemini_client

    with pytest.raises(
        ValueError,
        match="Отсутствуют лабораторные данные",
    ):
        analyze_laboratory(analyses)

    factory.assert_not_called()


def test_analyze_laboratory_missing_api_key(
    monkeypatch,
    gemini_client,
):
    _, factory = gemini_client

    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False,
    )

    with pytest.raises(
        ValueError,
        match="Не задан GEMINI_API_KEY",
    ):
        analyze_laboratory("Гемоглобин — 120 г/л")

    factory.assert_not_called()


def test_analyze_laboratory_empty_api_key(
    monkeypatch,
    gemini_client,
):
    _, factory = gemini_client

    monkeypatch.setenv("GEMINI_API_KEY", "")

    with pytest.raises(
        ValueError,
        match="Не задан GEMINI_API_KEY",
    ):
        analyze_laboratory("Гемоглобин — 120 г/л")

    factory.assert_not_called()


def test_empty_data_validated_before_api_key(
    monkeypatch,
    gemini_client,
):
    _, factory = gemini_client

    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False,
    )

    with pytest.raises(
        ValueError,
        match="Отсутствуют лабораторные данные",
    ):
        analyze_laboratory("")

    factory.assert_not_called()


def test_analyze_laboratory_success(gemini_client):
    client, factory = gemini_client

    result = analyze_laboratory(
        "Гемоглобин — 120 г/л",
    )

    assert result == "Лабораторное заключение."

    factory.assert_called_once()
    client.models.generate_content.assert_called_once()


@pytest.mark.parametrize(
    ("response_text", "expected"),
    [
        ("Заключение.", "Заключение."),
        ("  Заключение.  ", "Заключение."),
        ("\nЗаключение.\n", "Заключение."),
        ("\tЗаключение.\t", "Заключение."),
        (
            "Первое предложение. Второе предложение.",
            "Первое предложение. Второе предложение.",
        ),
        (
            "Первая строка.\nВторая строка.",
            "Первая строка.\nВторая строка.",
        ),
    ],
)
def test_analyze_laboratory_strips_response(
    gemini_client,
    response_text,
    expected,
):
    client, _ = gemini_client

    client.models.generate_content.return_value = Mock(
        text=response_text,
    )

    assert analyze_laboratory("Исследования") == expected


def test_analyze_laboratory_preserves_input(
    gemini_client,
):
    client, _ = gemini_client

    analyses = "29.11.2026: Гемоглобин — 100 г/л\n30.11.2026: Гемоглобин — 120 г/л"

    analyze_laboratory(analyses)

    kwargs = client.models.generate_content.call_args.kwargs

    assert kwargs["contents"] == analyses


def test_gemini_client_api_key(gemini_client, api_key):
    _, factory = gemini_client

    analyze_laboratory("Исследования")

    kwargs = factory.call_args.kwargs

    assert kwargs["api_key"] == api_key


def test_gemini_client_timeout(gemini_client):
    _, factory = gemini_client

    analyze_laboratory("Исследования")

    kwargs = factory.call_args.kwargs

    assert kwargs["http_options"].timeout == 30000


def test_gemini_model(gemini_client):
    client, _ = gemini_client

    analyze_laboratory("Исследования")

    kwargs = client.models.generate_content.call_args.kwargs

    assert kwargs["model"] == AI_MODEL


def test_gemini_system_instruction(gemini_client):
    client, _ = gemini_client

    analyze_laboratory("Исследования")

    kwargs = client.models.generate_content.call_args.kwargs

    assert kwargs["config"].system_instruction == SYSTEM_PROMPT


def test_gemini_temperature(gemini_client):
    client, _ = gemini_client

    analyze_laboratory("Исследования")

    kwargs = client.models.generate_content.call_args.kwargs

    assert kwargs["config"].temperature == pytest.approx(0.1)


def test_gemini_max_output_tokens(gemini_client):
    client, _ = gemini_client

    analyze_laboratory("Исследования")

    kwargs = client.models.generate_content.call_args.kwargs

    assert kwargs["config"].max_output_tokens == 512


def test_gemini_context_manager(gemini_client):
    client, _ = gemini_client

    analyze_laboratory("Исследования")

    client.__enter__.assert_called_once_with()
    client.__exit__.assert_called_once_with(
        None,
        None,
        None,
    )


@pytest.mark.parametrize(
    "response_text",
    [
        None,
        "",
    ],
)
def test_analyze_laboratory_empty_response(
    gemini_client,
    response_text,
):
    client, _ = gemini_client

    client.models.generate_content.return_value = Mock(
        text=response_text,
    )

    with pytest.raises(
        ValueError,
        match="ИИ не сформировал заключение",
    ):
        analyze_laboratory("Исследования")

    client.__exit__.assert_called_once()


def test_analyze_laboratory_prints_elapsed_time(
    gemini_client,
    monkeypatch,
    capsys,
):
    timer = Mock(side_effect=[10.0, 12.5])

    monkeypatch.setattr(
        ai_service,
        "perf_counter",
        timer,
    )

    analyze_laboratory("Исследования")

    output = capsys.readouterr().out

    assert f"Модель ИИ: {AI_MODEL}" in output
    assert "Время ИИ-анализа: 2.50 сек." in output

    assert timer.call_count == 2


def test_analyze_laboratory_prints_time_on_error(
    gemini_client,
    monkeypatch,
    capsys,
):
    client, _ = gemini_client

    client.models.generate_content.side_effect = RuntimeError(
        "Ошибка Gemini",
    )

    monkeypatch.setattr(
        ai_service,
        "perf_counter",
        Mock(side_effect=[10.0, 13.25]),
    )

    with pytest.raises(RuntimeError):
        analyze_laboratory("Исследования")

    output = capsys.readouterr().out

    assert f"Модель ИИ: {AI_MODEL}" in output
    assert "Время ИИ-анализа: 3.25 сек." in output


def test_analyze_laboratory_no_timer_for_empty_data(
    gemini_client,
    monkeypatch,
    capsys,
):
    timer = Mock()

    monkeypatch.setattr(
        ai_service,
        "perf_counter",
        timer,
    )

    with pytest.raises(ValueError):
        analyze_laboratory("")

    timer.assert_not_called()

    assert capsys.readouterr().out == ""


def test_analyze_laboratory_no_timer_without_api_key(
    gemini_client,
    monkeypatch,
    capsys,
):
    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False,
    )

    timer = Mock()

    monkeypatch.setattr(
        ai_service,
        "perf_counter",
        timer,
    )

    with pytest.raises(ValueError):
        analyze_laboratory("Исследования")

    timer.assert_not_called()

    assert capsys.readouterr().out == ""


def test_analyze_sections_empty(monkeypatch):
    analyzer = Mock()

    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        analyzer,
    )

    with pytest.raises(
        ValueError,
        match="Отсутствуют лабораторные исследования",
    ):
        analyze_laboratory_sections({})

    analyzer.assert_not_called()


@pytest.mark.parametrize(
    "category",
    [
        "ОАК",
        "Коагулограмма",
        "Б/х крови",
        "Бактериологические исследования",
    ],
)
def test_analyze_single_section(
    monkeypatch,
    category,
):
    analyzer = Mock(return_value="Заключение.")

    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        analyzer,
    )

    result = analyze_laboratory_sections(
        {
            category: "Лабораторные данные",
        },
    )

    assert result == f"{category}: Заключение."

    analyzer.assert_called_once_with(
        f"Категория исследований: {category}\n\nЛабораторные данные"
    )


def test_analyze_multiple_sections(monkeypatch):
    sections = {
        "ОАК": "Гемоглобин — 100 г/л",
        "Коагулограмма": "МНО — 2.0",
        "Б/х крови": "Креатинин — 250 мкмоль/л",
    }

    conclusions = {
        "Категория исследований: ОАК\n\nГемоглобин — 100 г/л": "Анемия.",
        "Категория исследований: Коагулограмма\n\nМНО — 2.0": "Увеличение МНО.",
        "Категория исследований: Б/х крови\n\n"
        "Креатинин — 250 мкмоль/л": "Гиперкреатининемия.",
    }

    analyzer = Mock(
        side_effect=lambda text: conclusions[text],
    )

    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        analyzer,
    )

    result = analyze_laboratory_sections(sections)

    assert result == (
        "ОАК: Анемия.\n\n"
        "Коагулограмма: Увеличение МНО.\n\n"
        "Б/х крови: Гиперкреатининемия."
    )

    assert analyzer.call_count == 3


def test_analyze_sections_preserves_order(monkeypatch):
    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        Mock(return_value="Заключение."),
    )

    sections = {
        "Б/х крови": "Биохимические показатели",
        "ОАК": "Общий анализ крови",
        "Коагулограмма": "Показатели коагуляции",
    }

    result = analyze_laboratory_sections(sections)

    assert result == (
        "Б/х крови: Заключение.\n\nОАК: Заключение.\n\nКоагулограмма: Заключение."
    )


def test_analyze_sections_preserves_multiline_data(
    monkeypatch,
):
    analyzer = Mock(return_value="Заключение.")

    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        analyzer,
    )

    text = "29.11.2026: Гемоглобин — 100 г/л\n30.11.2026: Гемоглобин — 120 г/л"

    analyze_laboratory_sections({"ОАК": text})

    analyzer.assert_called_once_with(
        f"Категория исследований: ОАК\n\n{text}",
    )


def test_analyze_sections_without_trailing_separator(
    monkeypatch,
):
    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        Mock(return_value="Заключение."),
    )

    result = analyze_laboratory_sections(
        {
            "ОАК": "Исследования",
            "Б/х крови": "Исследования",
        },
    )

    assert not result.startswith("\n")
    assert not result.endswith("\n")

    assert result.count("\n\n") == 1


def test_analyze_sections_does_not_modify_input(
    monkeypatch,
):
    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        Mock(return_value="Заключение."),
    )

    sections = {
        "ОАК": "Первый текст",
        "Б/х крови": "Второй текст",
    }

    original = sections.copy()

    analyze_laboratory_sections(sections)

    assert sections == original


def test_analyze_sections_more_than_three_categories(
    monkeypatch,
):
    analyzer = Mock(return_value="Заключение.")

    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        analyzer,
    )

    sections = {f"Категория {number}": f"Данные {number}" for number in range(1, 11)}

    result = analyze_laboratory_sections(sections)

    expected = "\n\n".join(
        f"Категория {number}: Заключение." for number in range(1, 11)
    )

    assert result == expected
    assert analyzer.call_count == 10


@pytest.mark.parametrize(
    "exception",
    [
        RuntimeError("Ошибка Gemini"),
        TimeoutError("Превышено время ожидания"),
        ConnectionError("Нет подключения"),
        ValueError("Ошибка анализа"),
    ],
)
def test_analyze_sections_propagates_error(
    monkeypatch,
    exception,
):
    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        Mock(side_effect=exception),
    )

    with pytest.raises(type(exception)) as error:
        analyze_laboratory_sections(
            {"ОАК": "Исследования"},
        )

    assert error.value is exception


def test_analyze_sections_one_category_fails(
    monkeypatch,
):
    def analyze(text):
        if text.startswith("Категория исследований: Коагулограмма\n\n"):
            raise RuntimeError("Ошибка коагулограммы")

        return "Заключение."

    monkeypatch.setattr(
        ai_service,
        "analyze_laboratory",
        analyze,
    )

    sections = {
        "ОАК": "Исследования",
        "Коагулограмма": "Исследования",
        "Б/х крови": "Исследования",
    }

    with pytest.raises(
        RuntimeError,
        match="Ошибка коагулограммы",
    ):
        analyze_laboratory_sections(sections)


def test_analyze_sections_executor_creation_error(
    monkeypatch,
):
    monkeypatch.setattr(
        ai_service,
        "ThreadPoolExecutor",
        Mock(
            side_effect=RuntimeError(
                "Ошибка создания пула",
            ),
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="Ошибка создания пула",
    ):
        analyze_laboratory_sections(
            {"ОАК": "Исследования"},
        )


def test_analyze_sections_integration(gemini_client):
    client, factory = gemini_client

    sections = {
        "ОАК": "Гемоглобин — 100 г/л",
        "Б/х крови": "Креатинин — 250 мкмоль/л",
        "Коагулограмма": "МНО — 2.0",
    }

    result = analyze_laboratory_sections(sections)

    assert result == (
        "ОАК: Лабораторное заключение.\n\n"
        "Б/х крови: Лабораторное заключение.\n\n"
        "Коагулограмма: Лабораторное заключение."
    )

    assert factory.call_count == 3
    assert client.models.generate_content.call_count == 3

    actual_contents = {
        call.kwargs["contents"]
        for call in client.models.generate_content.call_args_list
    }

    expected_contents = {
        f"Категория исследований: {name}\n\n{text}" for name, text in sections.items()
    }

    assert actual_contents == expected_contents


@pytest.mark.parametrize(
    "exception",
    [
        RuntimeError("Ошибка Gemini"),
        ConnectionError("Нет подключения"),
        TimeoutError("Превышено время ожидания"),
        ValueError("Некорректный ответ"),
        PermissionError("Ошибка авторизации"),
    ],
)
def test_analyze_laboratory_api_error(gemini_client, exception):
    client, _ = gemini_client
    client.models.generate_content.side_effect = exception

    with pytest.raises(type(exception)) as error:
        analyze_laboratory("Исследования")

    assert error.value is exception
    client.__exit__.assert_called_once()


def test_analyze_laboratory_client_creation_error(gemini_client):
    _, factory = gemini_client
    factory.side_effect = RuntimeError("Ошибка создания клиента")

    with pytest.raises(RuntimeError, match="Ошибка создания клиента"):
        analyze_laboratory("Исследования")


def test_analyze_laboratory_context_enter_error(gemini_client):
    client, _ = gemini_client
    client.__enter__.side_effect = ConnectionError("Ошибка подключения")

    with pytest.raises(ConnectionError, match="Ошибка подключения"):
        analyze_laboratory("Исследования")

    client.models.generate_content.assert_not_called()


def test_analyze_laboratory_context_exit_error(gemini_client):
    client, _ = gemini_client
    client.__exit__.side_effect = RuntimeError("Ошибка закрытия клиента")

    with pytest.raises(RuntimeError, match="Ошибка закрытия клиента"):
        analyze_laboratory("Исследования")


def test_analyze_laboratory_closes_client_on_error(gemini_client):
    client, _ = gemini_client
    exception = RuntimeError("Ошибка анализа")
    client.models.generate_content.side_effect = exception

    with pytest.raises(RuntimeError):
        analyze_laboratory("Исследования")

    args = client.__exit__.call_args.args
    assert args[0] is RuntimeError
    assert args[1] is exception
    assert args[2] is not None


def test_analyze_sections_executor_configuration(monkeypatch):
    executor = MagicMock()
    executor.__enter__.return_value = executor
    executor.map.return_value = ["ОАК: Заключение."]
    factory = Mock(return_value=executor)

    monkeypatch.setattr(ai_service, "ThreadPoolExecutor", factory)
    sections = {"ОАК": "Исследования"}

    assert analyze_laboratory_sections(sections) == "ОАК: Заключение."
    factory.assert_called_once_with(max_workers=3)
    executor.map.assert_called_once()

    args = executor.map.call_args.args
    assert callable(args[0])
    assert list(args[1]) == list(sections.items())
    executor.__enter__.assert_called_once()
    executor.__exit__.assert_called_once()
