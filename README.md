<h1><picture>
  <source media="(max-width: 600px)" srcset="docs/cover-small.svg">
  <img src="docs/cover.svg" width="1200" alt="Approval Graph · Reopen the decisions that used a corrected CRM field.">
</picture></h1>

**Trace a correction from one CRM field to every approval that relied on it.** A site change can reopen territory ownership and commission while the evidence for credit remains intact.

```sh
python -I -B -S handoff.py --example --brief
```

**HOLD (3).** An office correction reopens two decisions. One reviewer can start now. The other needs the first review to finish. Credit stays unchanged. Run locally with Python 3.12.

**Try with a coding agent**

> Trace the corrected office through the example. Which approval can stand, which owner needs to review first and which decision has to wait? Show the dependency that justifies each answer.

[Agent starter](docs/starter.md) · [Run an agent review](docs/agent-run.md) · [Compare runs](docs/agent-run.md#compare-two-reviews)

[**Use your data**](#use-your-own-data) &nbsp; · &nbsp; [Output JSON](docs/example-decision.json) &nbsp; · &nbsp; [Register format](examples/approvals/register.json) &nbsp; · &nbsp; [Dependency traversal](motivegraph/approval_impact.py)

| Review order after a correction | What to expect |
| --- | --- |
| **Bring** | A branch queue, a readback of the reviewed decision and a register of approval dependencies. |
| **Read** | The first reviews that can start, downstream approvals that must wait and decisions whose evidence is unchanged. |
| **Approval register owner** | Give each register owner the affected decisions in dependency order. Recheck the register before later reviews begin. |

Run `python -I -B -S handoff.py --example --brief` for a short decision with the example files. Add `--brief` to your `--folder` command for the same view of a private export. The saved JSON keeps the exact values for reconciliation.

[Compare full, incremental and checkpoint replay](docs/scale.md)

[Recheck a crew reservation and permission at dispatch](docs/execution.md)

[Replay 40 fictional deal histories and 120 corrections](docs/deal-impact.md) with a pinned CRM Diff export. See why an East order changing from 12 seats to 9 reopens pricing while East SSO, the contact hold and Harbor pricing stand.

## Which owners need to revisit their decisions?

In this fictional register, territory used the old office. Commission depends on territory. Credit relies on independent evidence.

<picture>
  <source media="(max-width: 600px)" srcset="docs/decision-small.svg">
  <img src="docs/decision.svg" width="1080" alt="A branch change reopens territory and commission. Credit keeps its original evidence. Fictional case.">
</picture>

| Scenario | Result | Interpretation |
| --- | --- | --- |
| Complete register | **2 of 3** | The territory decision used the old branch directly. Commission depended on territory. Credit has no changed declared fact. |
| Missing coverage | **Unknown** | The incomplete register cannot establish what is unaffected. Exit 2 distinguishes invalid input from a valid hold. |

Read the [queue before correction](examples/approvals/queue.json) beside the [recorded result](examples/approvals/readback.json). Trace the same event, snapshot and deal through the register.

[Saved outcomes](docs/results.json)

## Check a transferred case

After [Deal Triage](https://github.com/samuelgtm/lead-routing/tree/main/deal-triage) verifies a reassignment, use the **receiving reviewer’s queue from before the correction**. Supply the actual decision readback and the register in force at that time.

~~~sh
python -I -B -S review.py PRIVATE/current.json PRIVATE/readback.json PRIVATE/register.json --assignment PRIVATE/transfer.json --memo
~~~

The transfer has to match the snapshot, deal, review slot, owner, view, grant revision and original deadline. The correction must come after scheduling. Review the directly affected territory first. Where commission depends on that territory, keep it waiting. Preserve an independent credit decision if its evidence still holds. The report grants no permission to change pay or update a CRM.

## Which approvals can still stand?

Fictional replay with one change to the input.

| Approval register | Complete | Partial |
| --- | --- | --- |
| Reviews to reopen | 2 decisions | Unknown |
| Unaffected decisions | 1 decision | Unknown |
| Review | [HOLD](docs/example-decision.json) | [UNVERIFIED](docs/changed-decision.json) |

The complete register puts territory review before commission review. With one part missing, the reviewer cannot clear the other decisions. Request the full register.

[Reproduce the change](docs/bring-your-data.md) · [Copy an agent prompt](docs/starter.md) · [See the correction route](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/routes.md#correction)

## Recheck decisions after an owner change

**Bring these records.** A proposed work queue, the decision register and an independent readback with matching references. [Field map](docs/bring-your-data.md#input-map) · [Next review](https://github.com/samuelgtm/lead-routing)

From this checkout, use Python 3.12. Create `../packets` once in a private folder outside Git. The first command creates a fictional packet. [Preflight](docs/agent-run.md#check-the-packet-before-review) checks the inputs. The last command checks that the same files reached the decision.

~~~sh
python -I -B -S agent.py init ../packets/approval-graph
python -I -B -S agent.py preflight ../packets/approval-graph --save ../approval-graph-ready.json
python -I -B -S agent.py run ../packets/approval-graph --expect ../approval-graph-ready.json --save ../approval-graph-decision.json
~~~

**Expected result · `HOLD`.** One decision is directly affected, one must wait and two need another review. Trace the dependencies before releasing work. A business hold exits with code 3.

For a real review, build a separate packet from one authorized export set. Replace every sample file together and use fresh output names. The required paths inside `approval-graph/` are `queue.json`, `readback.json`, `register.json`.

<details>
<summary>Open this review in Revenue desk</summary>

Use the matching [Revenue Skills installation](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/team.md) alongside this checkout. Start here, then switch into the sibling directory.

~~~sh
cd ../revenue-skills
python -I -B -S gtm.py workspace ../packets --out ../approval-graph-cut
python -I -B -S gtm.py run-all ../approval-graph-cut --exports ../packets --only approval-graph --out ../approval-graph-checks
python -I -B -S gtm.py dashboard ../approval-graph-cut --run ../approval-graph-checks --out ../approval-graph-desk.html
~~~

Open the local HTML file and select **Reviews** for the finding, next step and reviewer. Keep `approval-graph-checks/run.json` with the source cut. The [complete inbound review](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/team.md#inbound) requires the other packets too.

</details>

## Use your own data

Use Python 3.12 in the project root. Start in a private workspace with a new sibling folder. The first command creates sample files. The second reads that folder locally.

~~~sh
python -I -B -S handoff.py --init ../approval-impact-input
python -I -B -S handoff.py --folder ../approval-impact-input
~~~

Keep the original export read-only. Follow the [input map](docs/bring-your-data.md#input-map) to replace the sample files together for one authorized review. Run only the `--folder` command again. Keep the inputs and results outside Git.

**Read the result.** Use `direct` and `ready_by_wave` to size the review, then open the register to identify the owners. The `unchanged` count is only as reliable as the register.

[Operator guide](docs/operator-guide.md) · [Decision schema](docs/decision.schema.json) · [Save the decision privately](docs/bring-your-data.md#save-the-decision-privately)

## Review a folder

The folder command uses fictional inputs for this run. One changed site reopens two decisions. Credit retains its evidence.

~~~sh
python -I -B -S handoff.py --example
~~~

Expect `HOLD` and exit 3. Send the first wave to the register owners. Recheck dependencies before the next wave.

[Set up your own folder](docs/bring-your-data.md) · [Expected summary](docs/example-decision.json) · [Change one condition](docs/changed-decision.json) · [Command reference](workflow.json)

## Run the example

From the project root, use Python 3.12 to run the fictional case locally.

~~~sh
python -I -B -S try_case.py
python -I -B -S try_case.py --json
~~~

Use `--json` to inspect the evidence. A successful replay can include a held decision. Open [Review.html](Review.html) locally to compare the outcomes.

## How the decision works

Validate the before and after evidence against the same handoff. Find direct dependencies on the changed fact, then follow declared prerequisites. Require a complete, acyclic register with an owner for every relation. An incomplete register must produce no recommendation.

## Change the inputs

Try one change in a separate practice copy. Keep the original as a baseline.

~~~sh
python -I -B -S review.py examples/approvals/queue.json examples/approvals/readback.json examples/approvals/register.json
~~~

Replace the register with [the incomplete version](examples/approvals/incomplete.json). Expect INVALID with reason REGISTER. Treat missing coverage as unknown. A missing dependency cannot justify keeping an approval.

[Follow the input rules](docs/operator-guide.md) · [See the exact commands and exit codes](docs/replay.md)

## Who decides next

Send the territory evidence to sales operations first. Once that review is resolved, ask payroll to reconsider commission. Keep finance’s recorded rationale available. A missing credit dependency must be remedied by its owner.

The calculation can follow only declared relationships. Completeness is an assertion from the register owner. No result can certify the absence of undocumented policy, change pay or amend a CRM record.

## In the next review

Track decisions reopened per correction and how long dependent decisions wait. Inspect unchanged decisions for missing prerequisites before counting avoided work.

[Compare both results and prepare the owner’s decision note](docs/decision-note.md)

If the write timed out, first verify the original event. [Delivery Recovery](https://github.com/MotiveGraph/delivery-recovery) demonstrates a readback in a local simulator.

## Scope and feedback

Version 0.4.0. [MIT license](LICENSE) · [Scope and exclusions](NOTICE.md). After extraction, open [Handbook.html](Handbook.html) to search the guides offline. On GitHub the HTML links display source code. [Safe use](SECURITY.md) · [Report a discrepancy](CONTRIBUTING.md)

[Files also available in Revenue Skills](docs/shared-materials.md) · [Type and illustration notices](docs/design/README.md)

## Does consent still cover a stopped correction?

Check the [fictional branch change](docs/consent.md) against the current reviewer, evidence and cost limit before a simulated worker resumes. This source preview grants no live authority.

## Which approvals reopen?

```sh
python -I -B -S commercial.py examples/commercial/event.json examples/commercial/register.json --save ../impact.json --brief
python -I -B -S commercial.py examples/commercial/event.json examples/commercial/register.json --prior ../impact.json --brief
```

The deal moved to a different seller. Coverage depends directly on that seller. Terms needs coverage and release needs terms. Credit used only the amount and currency. Its stated basis remains the same. Both runs exit 3. The second run keeps the holds visible and issues zero new task keys. A key is a deduplication input for a local queue. Nothing is written to the CRM.

For your own [CRM Diff event](https://github.com/samuelgtm/crm-diff#did-the-commercial-owner-change), use an independently maintained [approval register](examples/commercial/register.json) for that exact deal. Match scope, references, both cut timestamps, original file hashes, revisions, counts and the reviewed event. Verify the review digest against the steward's separate record. Older approvals must state the facts they actually used. Bind money to currency. Declare missing dependencies before marking the register complete. Keep any input and output outside this repository.

`deal_owner` means the seller on the deal. Each rule's `owner` is responsible for the approval. A reviewer transfer can change where a task goes without changing the underlying task key. New register content requires a fresh review. A stale snapshot, event mismatch, cycle or empty rule returns UNVERIFIED (4). A complete-looking register can still omit a real approval. Confirm its coverage independently.
