# Who has to reopen an approval?

The disputed branch changes from `branch-8caaff817f53462a` to `branch-cf98fed40d6e1211`. Follow one reference through three independent files before changing a downstream system.

```sh
python -I -B -S review.py examples/approvals/queue.json examples/approvals/readback.json examples/approvals/register.json --memo
```

| Review | Prior reliance | Result |
|---|---|---|
| Territory | Observed branch | Territory operations checks the new assignment |
| Commission | Territory decision | Payroll waits for the territory review |
| Credit | Expected branch and currency | Both declared facts still match |

The result is `HOLD` with exit 3. A change in the **observed** site has no effect on the expected site in this example. Credit would have to reopen if its policy also used the observed site. A missing dependency can give misleading reassurance.

## Assemble a new review

1. Obtain the [redacted queue](../examples/approvals/queue.json) from CRM Reconcile before the correction. Retain its snapshot and the original observed and expected branch references.
2. Use the [readback](../examples/approvals/readback.json) from the same steward decision. Match the event, reference, snapshot and before/after effect. A request to correct a branch is insufficient evidence that the change occurred.
3. Have the approval owners supply the [register](../examples/approvals/register.json). Give each review a stable ID, owner, affected reference, the original facts it relied on and any prerequisite IDs. Set `complete` only after confirming coverage with the owners. A blank list of prerequisites is a real assertion.
4. Replace all three arguments. Omit `--memo` for structured output. Stop on a stale snapshot, unverified relationship, missing predecessor or cycle. Repair the register from original records and replay the same decision. Never infer missing links from a matching name.

Keep the approved mapping and private source separately. Downstream readers need only opaque references. Recheck access at every handoff.

The result explains which owners have work. It cannot certify undeclared policies, change an assignment, recalculate compensation or post a payment. Retain the credit rationale alongside the two reopened reviews.
