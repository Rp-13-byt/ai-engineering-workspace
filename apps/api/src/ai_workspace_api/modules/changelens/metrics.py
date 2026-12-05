"""Prometheus metrics instrumentation for ChangeLens risk assessments."""

from __future__ import annotations

from prometheus_client import Counter, Histogram

CHANGELENS_ANALYSES_TOTAL = Counter(
    "changelens_analyses_total",
    "Total ChangeLens risk analyses completed",
    labelnames=("risk_level", "selection_mode"),
)

CHANGELENS_RISK_SCORE = Histogram(
    "changelens_risk_score",
    "Distribution of deterministic ChangeLens risk scores",
    buckets=(10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0),
)

CHANGELENS_BLAST_RADIUS = Histogram(
    "changelens_blast_radius",
    "Distribution of downstream affected symbol counts",
    buckets=(0.0, 1.0, 5.0, 10.0, 25.0, 50.0, 100.0, 250.0),
)


def record_analysis_metrics(
    risk_level: str,
    selection_mode: str,
    risk_score: float,
    blast_radius: int,
) -> None:
    """Records deterministic risk and blast-radius telemetry for an analysis."""
    CHANGELENS_ANALYSES_TOTAL.labels(
        risk_level=risk_level,
        selection_mode=selection_mode,
    ).inc()
    CHANGELENS_RISK_SCORE.observe(risk_score)
    CHANGELENS_BLAST_RADIUS.observe(blast_radius)
