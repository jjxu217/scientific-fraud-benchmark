# Harbor integration

Harbor is used for the investigation track, not as the source of ground-truth labels. Each case is packaged as a Harbor task with an evidence bundle, task instruction, sandbox configuration, agent trajectory, and verifier output.

The mapping is:

| Benchmark concept | Harbor concept |
|---|---|
| Paper case | Task |
| Checkpoint 01/02/03/04 collection | Dataset |
| Investigation agent | Agent |
| Reproducibility container | Sandbox |
| Evidence-grounded scoring code | Verifier |
| One agent attempt | Trial |
| Repeated trials across agents/models | Job |
| Full action and reasoning log | Trajectory |

The current task is a format skeleton. A runnable verifier will be added after the evidence-bundle format and citation policy are frozen.

Reference: <https://docs.harborframework.com/core-concepts>
