from __future__ import annotations

import pytest

from requirements import extract_requirements


@pytest.mark.parametrize(
    "text, expected_level",
    [
        ("Требуется высшее образование", "высшее"),
        ("Высшее педагогическое образование", "высшее"),
        ("Степень бакалавра (любая специальность)", "высшее"),
        ("Степень магистра", "высшее"),
        ("Неоконченное высшее образование", "незаконченное высшее"),
        ("Среднее специальное образование", "среднее специальное / послесреднее"),
        ("Техническое и профессиональное образование", "среднее специальное / послесреднее"),
        ("Специальное бухгалтерское образование", "специальное / профильное"),
        ("Приглашаем специалиста с профессиональным образованием", "специальное / профильное"),
        ("Педагогическое образование и опыт работы не обязательны", "не обязательно / не требуется"),
        ("Образование: среднее", "среднее"),
        ("Образование не требуется", "не обязательно / не требуется"),
        ("Опыт работы не требуется", None),
        ("", None),
    ],
)
def test_education_extraction(text, expected_level):
    result = extract_requirements(text)

    assert result["education_level"] == expected_level


@pytest.mark.parametrize(
    "text, expected_mentioned, expected_level",
    [
        ("Английский язык — B2", True, "B2"),
        ("English upper-intermediate", True, "upper-intermediate"),
        ("Свободное владение английским языком", True, "свободный"),
        ("Английский разговорный", True, "разговорный"),
        ("Английский язык приветствуется", True, None),
        ("Languages: English & Russian", True, None),
        ("Английский не требуется", False, None),
        ("Без английского", False, None),
        ("Работа с документами", None, None),
        ("", None, None),
    ],
)
def test_english_extraction(text, expected_mentioned, expected_level):
    result = extract_requirements(text)

    assert result["english_mentioned"] is expected_mentioned
    assert result["english_level"] == expected_level


def test_extracts_education_and_english_from_same_text():
    result = extract_requirements(
        "Требования: высшее образование, английский язык B2, опыт от 3 лет."
    )

    assert result["education_level"] == "высшее"
    assert result["english_mentioned"] is True
    assert result["english_level"] == "B2"
    assert "высшее образование" in result["education_evidence"].lower()
    assert "английский" in result["english_evidence"].lower()


def test_empty_text_returns_nulls():
    result = extract_requirements(None)

    assert result == {
        "education_level": None,
        "education_evidence": None,
        "english_mentioned": None,
        "english_level": None,
        "english_evidence": None,
    }
