CREATE TABLE IF NOT EXISTS ai_payment_analysis (
    id BIGSERIAL PRIMARY KEY,

    run_id UUID NOT NULL,

    summary TEXT NOT NULL,

    total_transactions INTEGER NOT NULL
        CHECK (total_transactions >= 0),

    suspicious_transactions JSONB NOT NULL
        DEFAULT '[]'::jsonb,

    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ai_payment_analysis_run_id
    ON ai_payment_analysis(run_id);

CREATE INDEX IF NOT EXISTS idx_ai_payment_analysis_created_at
    ON ai_payment_analysis(created_at DESC);
