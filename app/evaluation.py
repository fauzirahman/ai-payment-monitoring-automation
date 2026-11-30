def evaluate_explanation_quality(
    analysis,
    expected_references,
    expected_evidence_terms,
    expected_risk_levels=None,
):
    expected = set(expected_references)
    transactions = analysis.suspicious_transactions
    predicted = {transaction.reference for transaction in transactions}
    true_positives = expected & predicted
    false_positives = predicted - expected

    precision_denominator = len(true_positives) + len(false_positives)
    if precision_denominator:
        precision = len(true_positives) / precision_denominator
    else:
        precision = 1.0 if not expected else 0.0
    recall = len(true_positives) / len(expected) if expected else 1.0

    by_reference = {
        transaction.reference: transaction for transaction in transactions
    }
    explained = 0
    grounded = 0
    risk_correct = 0
    for reference in expected:
        transaction = by_reference.get(reference)
        if transaction is None:
            continue
        if (
            expected_risk_levels is None
            or transaction.risk == expected_risk_levels.get(reference)
        ):
            risk_correct += 1
        if transaction.reason.strip() and transaction.recommendation.strip():
            explained += 1
        terms = expected_evidence_terms.get(reference, [])
        if terms and all(
            term.casefold() in transaction.reason.casefold()
            for term in terms
        ):
            grounded += 1

    denominator = len(expected)
    return {
        "precision": precision,
        "recall": recall,
        "risk_accuracy": risk_correct / denominator if denominator else 1.0,
        "explanation_coverage": explained / denominator if denominator else 1.0,
        "evidence_grounding": grounded / denominator if denominator else 1.0,
    }
