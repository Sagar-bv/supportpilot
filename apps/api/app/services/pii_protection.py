from functools import lru_cache

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider


PII_ENTITIES = [
    "PERSON",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "CREDIT_CARD",
    "IBAN_CODE",
    "IP_ADDRESS",
]

PLACEHOLDER_NAMES = {
    "PERSON": "PERSON",
    "EMAIL_ADDRESS": "EMAIL",
    "PHONE_NUMBER": "PHONE",
    "CREDIT_CARD": "CREDIT_CARD",
    "IBAN_CODE": "IBAN",
    "IP_ADDRESS": "IP_ADDRESS",
}

ENTITY_THRESHOLDS = {
    "PERSON": 0.5,
    "EMAIL_ADDRESS": 0.5,
    "PHONE_NUMBER": 0.35,
    "CREDIT_CARD": 0.5,
    "IBAN_CODE": 0.5,
    "IP_ADDRESS": 0.5,
}


@lru_cache(maxsize=1)
def get_analyzer() -> AnalyzerEngine:
    """Load the local English NLP model once per application process."""

    provider = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [
                {
                    "lang_code": "en",
                    "model_name": "en_core_web_sm",
                }
            ],
        }
    )

    nlp_engine = provider.create_engine()

    return AnalyzerEngine(
        nlp_engine=nlp_engine,
        supported_languages=["en"],
    )


def sanitize_pii(text: str) -> str:
    """
    Replace detected PII with consistent placeholders within one text.

    Original application data is never modified.
    """

    if not isinstance(text, str):
        raise TypeError("PII sanitization requires a string")

    if not text.strip():
        return text

    analyzer = get_analyzer()

    findings = analyzer.analyze(
        text=text,
        language="en",
        entities=PII_ENTITIES,
        score_threshold=0.0,
    )

    findings = [
        finding
        for finding in findings
        if finding.score >= ENTITY_THRESHOLDS.get(
            finding.entity_type,
            0.5,
        )
    ]

    # Prefer longer and higher-confidence detections when spans overlap.
    findings = sorted(
        findings,
        key=lambda item: (
            item.start,
            -(item.end - item.start),
            -item.score,
        ),
    )

    replacements = {}
    counters = {}
    accepted = []
    last_end = -1

    for finding in findings:
        if finding.start < last_end:
            continue

        entity_type = finding.entity_type
        original_value = text[finding.start:finding.end]

        if not original_value.strip():
            continue

        normalized_value = " ".join(
            original_value.casefold().split()
        )

        mapping_key = (entity_type, normalized_value)

        if mapping_key not in replacements:
            counters[entity_type] = (
                counters.get(entity_type, 0) + 1
            )

            placeholder_type = PLACEHOLDER_NAMES.get(
                entity_type,
                entity_type,
            )

            replacements[mapping_key] = (
                f"[{placeholder_type}_{counters[entity_type]}]"
            )

        accepted.append(
            (
                finding.start,
                finding.end,
                replacements[mapping_key],
            )
        )

        last_end = finding.end

    sanitized = text

    for start, end, replacement in reversed(accepted):
        sanitized = (
            sanitized[:start]
            + replacement
            + sanitized[end:]
        )

    return sanitized
