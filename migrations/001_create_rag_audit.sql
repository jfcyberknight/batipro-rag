CREATE TABLE IF NOT EXISTS rag_audit_logs (
    id UUID PRIMARY KEY,
    sanitized_question TEXT NOT NULL,
    answer TEXT NOT NULL,
    sources JSONB NOT NULL DEFAULT '[]'::jsonb,
    citations JSONB NOT NULL DEFAULT '[]'::jsonb,
    num_contexts INTEGER NOT NULL DEFAULT 0,
    pii_redactions INTEGER NOT NULL DEFAULT 0,
    estimated_amount_cad NUMERIC(12, 2),
    requires_human_review BOOLEAN NOT NULL DEFAULT FALSE,
    review_reasons JSONB NOT NULL DEFAULT '[]'::jsonb,
    review_status TEXT NOT NULL DEFAULT 'auto_approved'
        CHECK (review_status IN ('auto_approved', 'pending_human_review', 'approved', 'rejected')),
    reviewer_note TEXT,
    llm_model TEXT NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd NUMERIC(10, 6) NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rag_audit_status ON rag_audit_logs (review_status);
CREATE INDEX IF NOT EXISTS idx_rag_audit_created_at ON rag_audit_logs (created_at DESC);
