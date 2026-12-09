# Benchmark protocol

Compare Codex-only, OpenCode-only, static delegation and adaptive strategies on identical tasks and base commits, with comparable budgets and independent checks. Record repeated trials, cold and warm cache, ablations, uncertainty, failures and artifacts. Report total attributable execution and optimization cost per successfully completed task only when inputs are known and successes are nonzero. Separate provider-reported cost, API-equivalent estimates, subscription usage and unknowns. Do not infer free or unlimited usage from zero reported cost.

## Product metrics

Primary metric: full attributable cost of a successfully completed and
independently verified task, including all attempts, review, repair, verification
and optimization. Secondary metrics: success rate, observed tokens, cache usage,
latency, manual interventions, repair attempts, resource usage and time to a
verified result.

Compare vanilla, static optimization and adaptive optimization on identical
reproducible tasks and base commits with comparable budgets. Separate
provider-reported API cost, estimated cost, subscription/quota usage and unknown
values. Never present demonstration numbers as real benchmark results.
