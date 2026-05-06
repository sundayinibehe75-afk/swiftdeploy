package swiftdeploy.canary

import future.keywords.if
import future.keywords.contains

# OPA never returns a bare boolean — every decision carries reasoning.
# This policy answers one question: "Is the canary healthy enough to promote?"

default allow := false

allow if {
    count(violations) == 0
}

violations contains msg if {
    input.error_rate_percent > data.canary.max_error_rate_percent
    msg := sprintf(
        "Error rate (%.2f%%) exceeds the maximum threshold of %.2f%%",
        [input.error_rate_percent, data.canary.max_error_rate_percent]
    )
}

violations contains msg if {
    input.p99_latency_ms > data.canary.max_p99_latency_ms
    msg := sprintf(
        "P99 latency (%.1f ms) exceeds the maximum threshold of %.1f ms",
        [input.p99_latency_ms, to_number(data.canary.max_p99_latency_ms)]
    )
}
