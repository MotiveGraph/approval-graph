# Replay the decision

[Overview](../README.md) · [Operator guide](operator-guide.md) · [Original outputs](results.json)

Run each command from the root. Exit codes belong to the underlying program. The separate rehearsal command compares each output with the original example.

## Trace approvals

~~~sh
python -I -B -S review.py examples/approvals/queue.json examples/approvals/readback.json examples/approvals/register.json
~~~

Expected process exit `3`.

The territory decision used the old branch directly. Commission depended on territory. Credit has no changed declared fact.

## Register incomplete

~~~sh
python -I -B -S review.py examples/approvals/queue.json examples/approvals/readback.json examples/approvals/incomplete.json
~~~

Expected process exit `2`.

The incomplete register cannot establish what is unaffected. Exit 2 distinguishes invalid input from a valid hold.

## Before accepting a different result

1. Save the original input and the rule or cutoff in force. Record who supplied each.
2. Change one fact in a separate copy. Write down the result you expect before running it.
3. Compare the complete evidence with a person who owns that decision. Stop on an unexplained difference.

### A useful challenge

Replace the register with [the incomplete version](../examples/approvals/incomplete.json). Expect INVALID with reason REGISTER. Treat missing coverage as unknown. A missing dependency cannot justify keeping an approval.

### Boundary

The calculation can follow only declared relationships. Completeness is an assertion from the register owner. No result can certify the absence of undocumented policy, change pay or amend a CRM record.
