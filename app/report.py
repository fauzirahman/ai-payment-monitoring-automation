import csv
from pathlib import Path


def generate_csv_report(analysis, output_path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows = analysis.suspicious_transactions

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as csv_file:
        writer = csv.writer(csv_file)

        writer.writerow([
            "reference",
            "risk",
            "reason",
            "recommendation",
            "anomalies",
        ])

        for item in rows:
            writer.writerow([
                item.reference,
                item.risk,
                item.reason,
                item.recommendation,
                " | ".join(item.anomalies),
            ])

    return output_path