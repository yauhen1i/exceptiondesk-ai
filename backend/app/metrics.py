from prometheus_client import Counter, Gauge, Histogram

ANALYSIS_TOTAL = Counter(
    "exceptiondesk_analysis_total",
    "Completed procurement analyses",
    ["provider", "recommendation"],
)
ANALYSIS_DURATION = Histogram(
    "exceptiondesk_analysis_duration_seconds",
    "End-to-end analysis duration",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
)
DECISIONS_TOTAL = Counter(
    "exceptiondesk_human_decisions_total",
    "Recorded human decisions",
    ["decision"],
)
OPEN_CASES = Gauge("exceptiondesk_open_cases", "Cases awaiting a final human decision")
