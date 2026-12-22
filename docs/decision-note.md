# Which approvals depend on the corrected office?

**Reopen territory and commission in order.** One decision is directly affected, a second waits for the first, and one unrelated approval keeps its existing evidence.

## Run the first decision

From the repository root, run these commands one at a time with the [documented runtime](../README.md). They create a new folder of fictional data next to the checkout. Use an empty destination. Leave the first folder unchanged for comparison.

```sh
python -I -B -S handoff.py --init ../approval-impact-input
python -I -B -S handoff.py --folder ../approval-impact-input
```

Expect **`HOLD` (exit 3)**. Check the [first decision](example-decision.json) before interpreting a nonzero exit. The program cannot authorize an operational change.

## Change one thing

Create a second copy of the practice data.

```sh
python -I -B -S handoff.py --init ../approval-impact-second
```

In the practice folder, use `examples/approvals/incomplete.json` from the repository in place of `register.json`. Leave the queue and correction receipt intact.

```sh
python -I -B -S handoff.py --folder ../approval-impact-second
```

Expect **`UNVERIFIED` (exit 4)**. An incomplete register prevents the owner from establishing the affected set. Do not call an absent approval unaffected. Obtain the full register first. Compare the [second decision](changed-decision.json) with the first. An invalid or unverified input supplies no decision amounts.

## Take it to the owner

**Approval register owner** · Give the first owner the correction and its original receipt. Keep downstream reviewers waiting until the dependency is resolved. Preserve the unrelated credit evidence and its original scope.

Keep this note in the approved internal system. Use a reference to restricted evidence instead of copying rows into the note.

| Record | What the next person needs |
| --- | --- |
| Decision | The request, scope and action still blocked |
| Evidence | Source revision, cutoff with timezone and private reference |
| Accountability | Responsible owner, original deadline and next review time |
| Resolution | Decision, approving person, time and a way to check the result |

## Check the next cycle

Track decisions reopened per correction and how long dependent decisions wait. Inspect unchanged decisions for missing prerequisites before counting avoided work.

[Map your data](bring-your-data.md) · [Operating limits](operator-guide.md) · [Return to Approval Impact](../README.md)
