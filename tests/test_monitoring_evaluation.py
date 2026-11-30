import json
from pathlib import Path

from app.evaluation import evaluate_explanation_quality
from app.monitoring import detect_anomalies
from app.validator import validate_ai_result


CASES_PATH = Path(__file__).parent / "fixtures" / "explanation_evaluation.json"


def load_cases():
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))


def test_rule_detection_evaluation_dataset():
    true_positives = 0
    false_positives = 0
    false_negatives = 0

    for case in load_cases():
        expected = set(case["expected_references"])
        predicted = {
            finding["reference"]
            for finding in detect_anomalies(
                case["payments"],
                timezone_name="Asia/Jakarta",
            )
        }
        true_positives += len(expected & predicted)
        false_positives += len(predicted - expected)
        false_negatives += len(expected - predicted)

    precision = true_positives / (true_positives + false_positives)
    recall = true_positives / (true_positives + false_negatives)

    assert precision == 1.0
    assert recall == 1.0


def test_explanation_evaluation_scores_grounding_and_coverage():
    for case in load_cases():
        analysis = validate_ai_result(
            {
                "summary": case["name"],
                "total_transactions": len(case["payments"]),
                "suspicious_transactions": case["sample_explanations"],
            }
        )
        scores = evaluate_explanation_quality(
            analysis,
            case["expected_references"],
            case["expected_evidence_terms"],
            case["expected_risk_levels"],
        )

        assert scores == {
            "precision": 1.0,
            "recall": 1.0,
            "risk_accuracy": 1.0,
            "explanation_coverage": 1.0,
            "evidence_grounding": 1.0,
        }


def test_explanation_evaluation_detects_ungrounded_reason():
    analysis = validate_ai_result(
        {
            "summary": "Evaluation",
            "total_transactions": 1,
            "suspicious_transactions": [
                {
                    "reference": "LARGE-1",
                    "risk": "MEDIUM",
                    "reason": "Aktivitas tampak tidak biasa.",
                    "recommendation": "Tinjau transaksi.",
                }
            ],
        }
    )

    scores = evaluate_explanation_quality(
        analysis,
        ["LARGE-1"],
        {"LARGE-1": ["nominal", "ambang"]},
        {"LARGE-1": "MEDIUM"},
    )

    assert scores["precision"] == 1.0
    assert scores["recall"] == 1.0
    assert scores["risk_accuracy"] == 1.0
    assert scores["explanation_coverage"] == 1.0
    assert scores["evidence_grounding"] == 0.0


def test_explanation_evaluation_penalizes_missed_risk():
    analysis = validate_ai_result(
        {
            "summary": "Evaluation",
            "total_transactions": 1,
            "suspicious_transactions": [],
        }
    )
    scores = evaluate_explanation_quality(
        analysis,
        ["LARGE-1"],
        {"LARGE-1": ["nominal", "ambang"]},
        {"LARGE-1": "MEDIUM"},
    )

    assert scores["precision"] == 0.0
    assert scores["recall"] == 0.0
    assert scores["risk_accuracy"] == 0.0
    assert scores["explanation_coverage"] == 0.0
    assert scores["evidence_grounding"] == 0.0
