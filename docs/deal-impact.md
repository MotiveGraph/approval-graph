# Which decisions change when East corrects its order?

East approved twelve seats. A correction to nine seats took effect on January 2, 2027. For a January 5 review, it first counts at midnight UTC on January 8, when the correction was recorded. One second earlier the reviewer still sees twelve seats.

| Decision | Before | At the recording cutoff | Reason |
| --- | --- | --- | --- |
| East pricing | KEEP | REOPEN | The approval names seat revision 1. The correction is revision 2. |
| East forecast | COMMIT | PIPELINE | Commit requires both reviews to stand. |
| East task | FILE | REPRICE | Pricing takes priority over the recorded task. |
| East SSO | KEEP | KEEP | The access configuration has the same revision. |
| East outreach | HOLD | HOLD | The withdrawal in `seat-correction-10` still applies. |
| Harbor pricing | KEEP | KEEP | Harbor has its own order and approval. |

The other four Harbor decisions also stay fixed. This is an offline comparison of fictional decisions. Even an outreach result of `REVIEW` grants no authority to contact anyone.

## Reproduce the comparison

Use Python 3.12 and the standard library. Obtain a clean copy of [CRM Diff at 67cab35](https://github.com/samuelgtm/crm-diff/tree/67cab35afef05deade0b2337a506a394fd9c30dd). Its [export contract](https://github.com/samuelgtm/crm-diff/blob/67cab35afef05deade0b2337a506a394fd9c30dd/docs/deal-replay.md) defines the clocks, revision chains and hand-written answers. The following commands assume both source directories share a parent. Otherwise use the same absolute JSON path in each step.

From CRM Diff, write a **new** file outside the checkout. Python captures stdout as bytes so shell redirection cannot change the encoding or append a newline.

```sh
python -I -B -S -c "import subprocess,sys,pathlib; data=subprocess.check_output([sys.executable,'-I','-B','-S','deal_replay.py','--export']); pathlib.Path('../deals.json').open('xb').write(data)"
python -I -B -S deal_replay.py --check ../deals.json
```

From Approval Graph, run the [comparison](../deal_impact.py) and [regression checks](../check_deal_impact.py).

```sh
python -I -B -S deal_impact.py ../deals.json
python -I -B -S check_deal_impact.py ../deals.json
```

Both commands take only a local data file. Neither loads CRM Diff code. The reader checks the complete export against SHA-256 `d99925d01860103f44151b449a5ed728380b5eab43bbbf5033aec4e3d5892e50` before parsing it. Only those exact bytes are supported. For a mismatch, regenerate the file from the pinned source.

If you use the owner folders from the Revenue Skills setup, keep the export at `samuelgtm/deals.json`. From `MotiveGraph/approval-graph`, pass `../../samuelgtm/deals.json` to both commands. Use the CRM Diff revision linked above for this exercise. Earlier versions may only have the seat correction example.

Expect exit 0 and `PASS` from the comparison. Add `--records` to include both methods’ ten answers, selected event IDs, cutoffs and actual decision calls for each input. Compare `seat-correction` with `seat-correction-a`. Exit 1 reports discrepancies in `failures`, with expected and actual values in that order for wrong answers. Exit 2 indicates an invalid file or command.

## What counts as agreement?

Each of 40 families contributes one base and three separate alternatives. Every alternative adds one event to the original base at the same two cutoffs. Selective replay checks the cutoffs and every original event before reusing answers. The engines receive only case identifiers, cutoffs and events. The scorer keeps the answers and change lists separate.

- Both methods collapse identical event retries by ID before checking time. Conflicting copies fail even outside the cut. Only rows recorded by `known_at` and effective at `valid_at` qualify. The start is inclusive and the end exclusive. Each office and field uses its highest qualifying revision. A separate withdrawal record preserves the hold across later grants.
- Full replay rebuilds the evidence and evaluates five decisions per office for each input. Selective replay prepares the same bases, copies each base’s evidence and answers, then applies only the extra event. A changed pricing or access input triggers that review, forecast and task in the affected office. Stage, task and contact inputs each trigger one decision. An excluded event triggers none.
- Each method must match all 1,600 answer values and the other method’s evidence and answers. Across the alternatives, a miss is an unchanged decision among the 144 required changes. An unnecessary change is a changed decision among the 1,056 protected ones. Changing to the wrong value also fails. An independent pass checks selected revisions against both clocks and flags retained approvals with obsolete references. Reversing and duplicating every event must reproduce each result.

## Work and elapsed time

| Decision calls per complete run | Bases | Alternatives | Total |
| --- | ---: | ---: | ---: |
| Full | 400 | 1,200 | 1,600 |
| Selective | 400 | 187 | 587 |

The selective method avoids 1,013 decision calls on these inputs. Of its 187 calls on alternatives, 43 reconfirm the previous answer. The tests count calls at the rule function itself. Evidence processing, copying and indexing cost time too.

The report includes ten wall-clock samples and their median in nanoseconds for each method after one warm-up each. Execution order alternates. Each sample starts fresh and includes base preparation, deduplication, evidence selection, decisions and in-memory traces. File I/O, parsing, scoring, retry probes and printing are outside the timer. Treat these short local timings as machine-dependent.

Keep full replay as the reference. The measured reduction applies to this public regression set with isolated offices, fixed clocks and single additions. It establishes no general speedup, production default or accuracy on unseen histories.

## Counterexamples to try in the traces

| Input | Shortcut that would fail | Required result |
| --- | --- | --- |
| `fresh-approval-a` | Compare rate values alone | The same rate has a new revision. Reopen East pricing. |
| `old-notice-a` | Read only the latest grant | East outreach stays on hold after withdrawal. |
| `missing-signature-a` | Accept a later recording | Harbor pricing remains open for review. |
| `discount-window-a` | Include the end of the interval | The expired rate leaves Harbor pricing intact. |

The checks also remove a pricing dependency, alter a protected Harbor answer, insert future evidence and substitute a wrong task. Each defect must be detected even if the other totals look plausible.
