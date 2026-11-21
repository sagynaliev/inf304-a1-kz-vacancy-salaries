from __future__ import annotations

import re
from typing import Optional

_EDUCATION_PATTERNS = [
    (
        "не обязательно / не требуется",
        [
            r"не\s+(?:требуется|обязательн)[^.\n]{0,80}образован",
            r"образован[^.\n]{0,80}не\s+(?:требуется|обязательн)",
            r"без\s+образования",
        ],
    ),
    (
        "незаконченное высшее",
        [r"незаконченн\w*\s+высшее", r"неоконченн\w*\s+высшее"],
    ),
    (
        "высшее",
        [
            r"высшее\s+образование",
            r"\bвысшее\b",
            r"\bбакалавр\w*",
            r"\bмагистр\w*",
            r"степень\s+бакалавра",
            r"степень\s+магистра",
        ],
    ),
    (
        "среднее специальное / послесреднее",
        [
            r"среднее\s+специальное",
            r"среднее\s+профессиональное",
            r"послесреднее",
            r"техническое\s+и\s+профессиональное",
            r"специальное\s+образование",
        ],
    ),
    (
        "специальное / профильное",
        [
            r"специальное\s+(?:\w+\s+){0,2}образование",
            r"профильное\s+образование",
            r"профессиональн\w*\s+образовани\w*",
            r"педагогическ\w*\s+образование",
            r"медицинск\w*\s+образование",
            r"техническ\w*\s+образование",
        ],
    ),
    (
        "среднее",
        [
            r"среднее\s+образование",
            r"среднее\s+общее",
            r"образование[^.\n]{0,20}среднее",
        ],
    ),
]

_ENGLISH_NEGATIVE = [
    r"английск\w*[^.\n]{0,40}не\s+требуется",
    r"не\s+требуется[^.\n]{0,40}английск",
    r"без\s+английского",
    r"english[^.\n]{0,40}not\s+required",
    r"no\s+english[^.\n]{0,20}required",
]

_ENGLISH_MENTION = [
    r"английск",
    r"\benglish\b",
    r"\bангл\.",
]

_ENGLISH_LEVELS = [
    (r"\bC2\b", "C2"),
    (r"\bC1\b", "C1"),
    (r"\bB2\b", "B2"),
    (r"\bB1\b", "B1"),
    (r"\bA2\b", "A2"),
    (r"\bA1\b", "A1"),
    (r"upper[\s-]?intermediate", "upper-intermediate"),
    (r"pre[\s-]?intermediate", "pre-intermediate"),
    (r"\bintermediate\b", "intermediate"),
    (r"\badvanced\b", "advanced"),
    (r"\bfluent\b", "fluent"),
    (r"свободн\w*\s+(?:владение|язык)", "свободный"),
    (r"разговорн\w*", "разговорный"),
    (r"носител\w*\s+языка", "native"),
]


def _normalise_text(text: Optional[str]) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def _sentences(text: str):
    for sentence in re.split(r"[.!?\n]+", text):
        cleaned = sentence.strip()
        if cleaned:
            yield cleaned


def _evidence(text: str, patterns) -> Optional[str]:
    for sentence in _sentences(text):
        lower = sentence.lower()
        if any(re.search(pattern, lower, re.IGNORECASE) for pattern in patterns):
            return sentence[:300]
    return None


def extract_requirements(text: Optional[str]) -> dict:
    normalised = _normalise_text(text)
    if not normalised:
        return {
            "education_level": None,
            "education_evidence": None,
            "english_mentioned": None,
            "english_level": None,
            "english_evidence": None,
        }

    education_level = None
    education_evidence = None
    lower = normalised.lower()
    for label, patterns in _EDUCATION_PATTERNS:
        if any(re.search(pattern, lower, re.IGNORECASE) for pattern in patterns):
            education_level = label
            education_evidence = _evidence(normalised, patterns)
            break

    english_mentioned = None
    english_level = None
    english_evidence = None

    if any(re.search(pattern, lower, re.IGNORECASE) for pattern in _ENGLISH_NEGATIVE):
        english_mentioned = False
        english_evidence = _evidence(normalised, _ENGLISH_NEGATIVE)
    elif any(re.search(pattern, lower, re.IGNORECASE) for pattern in _ENGLISH_MENTION):
        english_mentioned = True
        english_evidence = _evidence(normalised, _ENGLISH_MENTION)
        for pattern, label in _ENGLISH_LEVELS:
            if re.search(pattern, normalised, re.IGNORECASE):
                english_level = label
                break

    return {
        "education_level": education_level,
        "education_evidence": education_evidence,
        "english_mentioned": english_mentioned,
        "english_level": english_level,
        "english_evidence": english_evidence,
    }
