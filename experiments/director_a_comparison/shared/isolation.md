# Proposed isolation and accounting procedure

Each task-arm repetition starts with a fresh solving context and an isolated checkout of the same task source. The evaluator freezes the holdout before releasing identical task specifications to the two arms. Grading tests, reference solutions, reference outcomes, other-arm patches/critiques, and prior evaluator feedback remain unavailable until both attempts are locked.

Randomize or counterbalance arm order within tasks, and interleave execution. Record the seed and actual assignment order, versions, environment drift, starts/stops, all calls and reviewers, overrides, and any observed leakage. Human participation in both arms needs a prespecified familiarity/learning control.

Lock each attempt's source, configuration, patch (or explicit no-change), test output, outcome claim, and resource ledger by digest before adjudication. Keep all assigned attempts in accounting. Distinguish task failure, infrastructure failure, missing evidence, timeouts, and abstentions. Define retries before starting; do not silently replace a failed attempt.

The ceilings in resources.json are proposed planning values. Model generation, revision, critiques, review agents, and retries all count toward model calls/tokens. Track human effort and total wall time. Record common evaluation overhead separately and apply it identically. A tool invocation or cost estimate without an attributable receipt is not a measured usage total.

This document is a plan, not proof of process isolation or private holdout storage. It must be implemented and inspected before any stronger claim.
