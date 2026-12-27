"""Only invented group text should pass the local privacy screen."""

import pytest

from quorum.screening import normalize, screen


@pytest.mark.parametrize(
    "text",
    [
        "Who was first diagnosed with asthma under 20? Count only.",
        "How Many People Were Given Aspirin?",
        "COUNT PATIENTS WHO WERE PRESCRIBED INSULIN",
        "¿Cuántas mujeres tienen asma?",
        "Combien de patients ont reçu de la metformine ?",
        "What’s the count for hypertension?",
        "How many people in the naïve cohort took aspirin?",
    ],
)
def test_group_text_retains_original_accents(text):
    assert screen(text) == normalize(text)


@pytest.mark.parametrize(
    "text",
    [
        "How many people like Jóse have asthma?",
        "Count patients named Zoë",
        "Did José Example have asthma?",
        "Álice has asthma",
        "Was Robin diagnosed with diabetes?",
        "How many? was robin diagnosed with diabetes?",
        "Tell me Émile’s diagnosis",
        "How many for ｍｒｎ 123?",
        "Count people with john＠example.test",
        "How many patients had asthma?\u200b",
    ],
)
def test_suspicious_text_never_passes(text):
    assert not screen(text)
    assert not screen(text, reply=True)
