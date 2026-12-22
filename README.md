<h1><picture>
  <source media="(max-width: 600px)" srcset="docs/cover-small.svg">
  <img src="docs/cover.svg" width="1200" alt="Approval Impact · A branch change reopens territory and commission. Credit keeps its original evidence. Fictional example.">
</picture></h1>

[**Run the example**](#run-the-example) &nbsp; · &nbsp; [Compare two decisions](docs/decision-note.md) &nbsp; · &nbsp; [Use your data](docs/bring-your-data.md) &nbsp; · &nbsp; [Operator guide](docs/operator-guide.md) &nbsp; · &nbsp; [Input](examples/approvals/register.json) &nbsp; · &nbsp; [Saved results](docs/results.json) &nbsp; · &nbsp; [Source](motivegraph/approval_impact.py)

**A branch change reopens territory and commission. Credit keeps its original evidence.**

An operator corrects the branch on one deal. Territory used the old branch. Payroll depends on that approval. Finance used the expected site and currency, both unchanged. Reopening all three reviews would hide the reason each owner was involved.

## Run the example

Open a terminal at the root of the extracted folder. Use Python 3.12. The fictional example runs locally without installing packages or connecting an account.

~~~sh
python -I -B -S try_case.py
python -I -B -S try_case.py --json
~~~

The first command checks each saved outcome. The second prints the evidence behind it. Exit 0 from the rehearsal means the outputs match, including any holds. Open [Review.html](Review.html) locally to make your own call and compare the outcomes.

## Which owners need to revisit their decisions?

<picture>
  <source media="(max-width: 600px)" srcset="docs/decision-small.svg">
  <img src="docs/decision.svg" width="1080" alt="A branch change reopens territory and commission. Credit keeps its original evidence. Fictional case.">
</picture>

| Scenario | Result | Interpretation |
| --- | --- | --- |
| Complete register | **2 of 3** | The territory decision used the old branch directly. Commission depended on territory. Credit has no changed declared fact. |
| Missing coverage | **Unknown** | The incomplete register cannot establish what is unaffected. Exit 2 distinguishes invalid input from a valid hold. |

Read the [queue before correction](examples/approvals/queue.json) beside the [recorded result](examples/approvals/readback.json). Trace the same event, snapshot and deal through the register.

## How the decision works

Validate the before and after evidence against the same handoff. Find direct dependencies on the changed fact, then follow declared prerequisites. Require a complete, acyclic register with an owner for every relation. An incomplete register must produce no recommendation.

## Change the inputs

Copy the necessary inputs to a private folder outside the repository. Preserve a baseline and use a separate, authorized source for the facts that govern the decision. Start with the bundled example below.

~~~sh
python -I -B -S review.py examples/approvals/queue.json examples/approvals/readback.json examples/approvals/register.json
~~~

Replace the register with [the incomplete version](examples/approvals/incomplete.json). Expect INVALID with reason REGISTER. Treat missing coverage as unknown. A missing dependency cannot justify keeping an approval.

[Follow the input rules](docs/operator-guide.md) · [See the exact commands and exit codes](docs/replay.md)

## Who decides next

Send the territory evidence to sales operations first. Once that review is resolved, ask payroll to reconsider commission. Keep finance’s recorded rationale available. A missing credit dependency must be remedied by its owner.

The calculation can follow only declared relationships. Completeness is an assertion from the register owner. No result can certify the absence of undocumented policy, change pay or amend a CRM record.

## Review a folder

One changed site reopens two decisions. Credit retains its evidence. This is the fictional input for the folder command.

~~~sh
python -I -B -S handoff.py --example
~~~

Expect `HOLD` and exit 3. Send the first wave to the register owners. Recheck dependencies before the next wave.

[Set up your own folder](docs/bring-your-data.md) · [Expected summary](docs/example-decision.json) · [Change one condition](docs/changed-decision.json) · [Command reference](workflow.json)

## In the next review

Track decisions reopened per correction and how long dependent decisions wait. Inspect unchanged decisions for missing prerequisites before counting avoided work.

[Compare both results and prepare the owner’s decision note](docs/decision-note.md)

## Scope and feedback

Version 0.3.0. See the [rights notice](LICENSE). This edition adds no project-wide open-source license. After extraction, open [Handbook.html](Handbook.html) to search the guides offline. On GitHub the HTML links display source code. [Safe use](SECURITY.md) · [Report a discrepancy](CONTRIBUTING.md)

[Files also available in Revenue Skills](docs/shared-materials.md) · [Type and illustration notices](docs/design/README.md)
