CREATE TABLE IF NOT EXISTS payment_analysis_items (
    analysis_date DATE NOT NULL,
    payment_reference VARCHAR(100) NOT NULL
        REFERENCES payments(reference),
    run_id UUID NOT NULL,
    risk_level VARCHAR(10) NOT NULL
        CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (analysis_date, payment_reference)
);

CREATE INDEX IF NOT EXISTS idx_payment_analysis_items_run_id
    ON payment_analysis_items(run_id);

INSERT INTO payment_analysis_items (
    analysis_date,
    payment_reference,
    run_id,
    risk_level
)
SELECT
    alert.created_at::date,
    alert.payment_reference,
    alert.run_id,
    'HIGH'
FROM payment_alerts AS alert
ON CONFLICT (analysis_date, payment_reference) DO NOTHING;
