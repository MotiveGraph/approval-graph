# Bring your own data

[Overview](../README.md) · [Operator guide](operator-guide.md) · [Workflow contract](../workflow.json) · [Decision schema](decision.schema.json)

**Approval register owner** · Order rechecks by dependency after the steward records a correction.

[Map the files](#input-map) · [Read the decision](#what-to-take-to-the-meeting) · [Run the supplied case](#reproduce-the-supplied-decision)

## Set up a separate folder

Use Python 3.12 from the root of a complete copy. The commands use the standard library. No service or package installation is required.

Run both lines once unchanged to practice. The first creates a new sibling folder containing fictional inputs. The second reads that folder and returns the same decision in supplied mode. A copied example is still fictional.

~~~sh
python -I -B -S handoff.py --init ../approval-impact-input
python -I -B -S handoff.py --folder ../approval-impact-input
~~~

Work in an approved private location. Keep originals read-only. Collect one complete, authorized cut and replace the examples together. Use opaque IDs wherever the contract permits. Keep credentials and unrelated records out.

## Input map

| File relative to the new folder | Example in this project |
| --- | --- |
| `queue.json` | [examples/approvals/queue.json](../examples/approvals/queue.json) |
| `readback.json` | [examples/approvals/readback.json](../examples/approvals/readback.json) |
| `register.json` | [examples/approvals/register.json](../examples/approvals/register.json) |

Use the register for the same snapshot. Counts by wave assume that all previous affected prerequisites have been resolved. An affected approval can begin only after its affected prerequisites. Recorded effects are inputs to this trace.

**Change one thing in a practice copy.** Replace register.json in the practice copy with examples/approvals/incomplete.json. A partial register cannot prove that the remaining decisions are unaffected.

[See the changed decision](changed-decision.json) · Expected state `UNVERIFIED`.

## What to take to the meeting

**Approval register owner** — Use `direct` and `ready_by_wave` to size the review, then open the register to identify the owners. The `unchanged` count is only as reliable as the register.

Name the first reviewer and agree on evidence needed before the next dependency can reopen.

| What the command checks | What the owner still needs to establish |
| --- | --- |
| Queue and correction linkage | Unregistered business rules |
| Declared register completeness and dependencies | Correctness of the owner assertion |
| Review waves after the changed fact | Any payroll change |

Read the two columns independently. They list the scope of the review and the questions outside it.

## Save the decision privately

Append `--save` and a new path outside the project to an example or folder run. For a separate receipt from the practice folder, run the line below.

~~~sh
python -I -B -S handoff.py --folder ../approval-impact-input --save ../approval-impact-decision.json
~~~

The result contains a state, an owner, the scope of the check and the next action. Completed checks also include facts and a fingerprint of the input bytes, controls, workflow and edition. A match supports repeatability. It cannot authenticate the person or system that supplied the files.

| Exit | Meaning | Owner action |
| --- | --- |
| 0 | REVIEW or successful setup | Read the evidence before approving any change. |
| 3 | HOLD | Keep the restriction in force. Follow the next action. |
| 4 | UNVERIFIED | Reacquire missing, changed or out-of-scope evidence. |
| 2 | INVALID or command error | Check the parameters, formats and output path. Ignore any incomplete output. |

Reconcile the original queue with the actual receipt. Obtain a complete register with verified prerequisites.

A completed replay and a decision answer different questions. The replay can pass while the decision is HOLD. Missing evidence can also cause a parser to reject a file. Treat every nonzero status as a stop.

## Reproduce the supplied decision

~~~sh
python -I -B -S handoff.py --describe
python -I -B -S handoff.py --example
~~~

**HOLD** · One changed site reopens two decisions. Credit retains its evidence.

Territory can begin first. Commission must wait until that review is complete. A wave reports the number of eligible reviews after the previous wave resolves. It cannot certify that anyone has acted.

[Inspect the fictional decision](example-decision.json). Send the first wave to the register owners. Recheck dependencies before the next wave.

## Local operating limits

- Only the named files are read from the input folder. Extra files are ignored. Use regular local files, up to 8 MiB each and 32 MiB combined. Individual engines can impose tighter limits.
- Review runs use a temporary local copy and reread the named inputs before returning facts. Use an approved temporary directory. An interrupted run can leave temporary files.
- Keep amounts in the reported currency and unit. Never add overlapping exposure across reports. A missing value is unknown.
- Keep the receipt private. It can expose commercial values even without raw rows. Recheck source freshness, permissions and earlier decisions before taking action. No command here sends, writes back to a provider or grants approval.

[Privacy and reporting](../SECURITY.md) · [Type and illustration notices](design/README.md)
