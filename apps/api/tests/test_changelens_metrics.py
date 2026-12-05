"""Unit tests for ChangeLens Prometheus metrics instrumentation."""

from ai_workspace_api.modules.changelens.metrics import (
    CHANGELENS_ANALYSES_TOTAL,
    CHANGELENS_BLAST_RADIUS,
    CHANGELENS_RISK_SCORE,
    record_analysis_metrics,
)


def test_record_analysis_metrics_increments_counter_and_histograms() -> None:
    before_count = CHANGELENS_ANALYSES_TOTAL.labels(
        risk_level="HIGH",
        selection_mode="fast_feedback",
    )._value.get()

    before_risk_sum = CHANGELENS_RISK_SCORE._sum.get()
    before_blast_sum = CHANGELENS_BLAST_RADIUS._sum.get()

    record_analysis_metrics(
        risk_level="HIGH",
        selection_mode="fast_feedback",
        risk_score=72.5,
        blast_radius=14,
    )

    after_count = CHANGELENS_ANALYSES_TOTAL.labels(
        risk_level="HIGH",
        selection_mode="fast_feedback",
    )._value.get()
    assert after_count == before_count + 1
    assert CHANGELENS_RISK_SCORE._sum.get() == before_risk_sum + 72.5
    assert CHANGELENS_BLAST_RADIUS._sum.get() == before_blast_sum + 14.0
