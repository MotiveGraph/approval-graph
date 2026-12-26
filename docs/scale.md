# When can a correction reuse a prior answer?

Use full recomputation if the rule set, scope, clocks or shared facts change. In the fictional batch each deal has its own approval graph, so a correction invalidates just that deal. A checkpoint can resume the same ordered amendment log under the same register. Both shortcuts reproduced every affected approval and answer in the measured runs.

## Repeat offline

Use Python 3.12 from this source tree. Each invocation starts a fresh interpreter and uses temporary storage.

```sh
python -I -B -S check_scale.py
python -I -B -S scale.py
python -I -B -S scale.py --size 10000 --seed 38
python -I -B -S scale.py --size 100000 --seed 38
```

The size counts independent deals. Each deal has seven approvals and a scoped copy of the [fictional context](../examples/context/register.json). The clocks stay fixed at January 5 effective and January 9 known. The starting edition contains 12 revisions. Per 1,000 deals, ten receive a reviewer transfer, ten an ownership change and ten the full correction. Five of the transferred deals also receive the full correction later. A transfer alone changes the response without reopening an approval. An owner change reopens two approvals and a full correction reopens five.

- Full recomputation runs the temporal impact query on the final edition of every deal.
- Incremental invalidation begins with the prepared baseline. Each event reruns the complete query for the edited deal, including repeated edits. All other answers remain in memory.
- Checkpoint replay reloads the answer summaries saved halfway through the log and applies the remaining events. A separately held digest covers the cursor and summaries. The reader recomputes the batch key from the size, ordered events, templates and clocks. Never trust a digest supplied only by the checkpoint itself.

The benchmark compares the state, exact affected IDs and complete response digest for every deal. The digest includes reasons, path types, task keys and reviewers. It also checks held and affected counts independently. Exit 0 means the three strategies agreed. Inspect `affected_sha256` and `answers_sha256` across repeats. A mismatch or unexpected acceptance of an unsupported graph fails the benchmark. No task is dispatched or resumed. A real execution would require fresh evidence, policy and authority checks.

## Measured envelope

Single runs on Windows AMD64, 24 logical CPUs, CPython 3.12.10, seed 38. All durations are wall seconds. Peak working set spans the entire process, including all three answer collections. Preparation builds the shared baseline. Incremental time excludes the separately measured save. Resume includes checkpoint reading, validation and the suffix. Total includes preparation, all strategies, comparisons and shape probes.

| Deals | Held | Affected | Prepare | Full | Incremental | Save | Resume | Total | Peak MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 25 | 95 | 0.557 | 0.590 | 0.020 | 0.003 | 0.015 | 1.225 | 35.4 |
| 10,000 | 250 | 950 | 5.469 | 5.682 | 0.226 | 0.030 | 0.135 | 11.604 | 44.4 |
| 100,000 | 2,500 | 9,500 | 53.925 | 55.479 | 2.167 | 0.311 | 1.307 | 113.393 | 134.8 |

Use 10,000 independent deals as the tested target. The 100,000-deal stretch run had 3,500 amendments. These timings depend on sparse edits and do not predict results for a connected graph, a dense correction log or concurrent writers. Full queries dominated elapsed time. This experiment keeps the small in-memory engine and a disposable JSON checkpoint.

## Refusals and recovery

| Probe per deal | Observed refusal | What to do |
| --- | --- | --- |
| Cycle | `DEPENDENCY_CYCLE` | Resolve the circular dependency with the register owner. |
| 129 approvals or 65 incoming edges | `COUNT` | Use at most 128 approvals and 64 inputs per rule. |
| Path depth 25 or over 4,096 enumerated paths | `PATH_LIMIT` | Review redundant edges and the depth of the dependency chain. The limit is 24 steps. |
| Changed checkpoint, event order or batch size | `CHECKPOINT` | Discard the working copy and recompute from the original evidence. |

Keep the temporal reader's 1,000-revision limit per case. Never remove dependencies or split a connected case just to fit the benchmark. Cross-scope joins remain unsupported. The checkpoint is a local replay demonstration with a trusted in-process reference. It provides no crash recovery guarantee.
