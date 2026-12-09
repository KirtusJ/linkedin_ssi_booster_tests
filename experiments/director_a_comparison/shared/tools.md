# Proposed common tool profile

Status: draft comparison configuration, not a record of executed permissions.

Both arms receive the same isolated source checkout, Python 3.12+ environment and pinned dependencies, Git inspection/diff tools, shell commands, pytest, the visible development tests, and the same approved local editors. Optional tools must be added to this shared profile before freezing the experiment.

Both arms may use normal debugging, write tests, inspect failures, revise patches, and use reviewers within the common resource ceiling. No hidden grader tests, reference solutions, other-arm working directory, or other-arm messages are available to either solving context.

All external application APIs and publishing destinations are mocked or disabled for this offline experiment. Any later network/model-provider allowance must be explicit in the same configuration for both arms. Model calls must pass through the designated counted provider route; this file does not create that route.
