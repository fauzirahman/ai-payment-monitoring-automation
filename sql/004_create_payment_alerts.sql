ALTER TABLE ai_payment_analysis
    ADD COLUMN IF NOT EXISTS metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS anomaly_findings JSONB NOT NULL DEFAULT '[]'::jsonb;

CREATE TABLE IF NOT EXISTS payment_alerts (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL,
    payment_reference VARCHAR(100) NOT NULL,
    explanation TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN'
        CHECK (status IN ('OPEN', 'REVIEWED', 'DISMISSED')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (run_id, payment_reference)
);

CREATE INDEX IF NOT EXISTS idx_payment_alerts_status_created_at
    ON payment_alerts(status, created_at DESC);
