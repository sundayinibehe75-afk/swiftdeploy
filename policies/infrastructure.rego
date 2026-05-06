package swiftdeploy.infrastructure

import future.keywords.if
import future.keywords.contains

# OPA never returns a bare boolean — every decision carries reasoning.
# This policy answers one question: "Is the host safe to deploy to?"

default allow := false

allow if {
    count(violations) == 0
}

violations contains msg if {
    input.disk_free_gb < data.infrastructure.min_disk_free_gb
    msg := sprintf(
        "Disk free (%.1f GB) is below the minimum threshold of %.1f GB",
        [input.disk_free_gb, data.infrastructure.min_disk_free_gb]
    )
}

violations contains msg if {
    input.cpu_load > data.infrastructure.max_cpu_load
    msg := sprintf(
        "CPU load (%.2f) exceeds the maximum threshold of %.2f",
        [input.cpu_load, data.infrastructure.max_cpu_load]
    )
}

violations contains msg if {
    input.mem_used_percent > data.infrastructure.max_mem_used_percent
    msg := sprintf(
        "Memory usage (%.1f%%) exceeds the maximum threshold of %.1f%%",
        [input.mem_used_percent, data.infrastructure.max_mem_used_percent]
    )
}
