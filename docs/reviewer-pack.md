# Can a withdrawn correction still run?

Use this offline source preview to challenge the fictional R-17 desk. The operator
has a prepared north-to-west correction. The branch controller withdraws its
grant. Test both a pending dispatch and a lost response after the effect. The
second case must retain its uncertainty. No human review has been recorded.

Use Python 3.12 and trusted matching source copies of Approval Graph and
MotiveGraph Delivery Recovery. Run inside Approval Graph. The simulator uses
temporary SQLite stores and no provider connection. Keep the JSON as evidence
outside the checkout. The temporary stores disappear at the end of each case.

~~~sh
python -I -B -S reviewer_pack.py --delivery-dir ../delivery-recovery
python -I -B -S check_reviewer_pack.py --delivery-dir ../delivery-recovery
python -I -B -S check_consent.py
python -I -B -S check_context.py
~~~

## Review independently

Before reading the output, record the expected decisions from the source
records below. An independent reviewer should have no responsibility for
preparing the change. Retain the two source revisions, runtime, case ID,
expected and actual state, evidence pointer, dissent, owner and disposition.
Leave the verdict open until the requested evidence has been examined.

1. Read the [register](../examples/context/register.json) and
   [facts](../examples/context/facts.json). Freeze January 5 as the business
   date. Which facts were visible then? Which approvals must the January 9
   reviewer revisit? Follow the [impact and why commands](context.md). Compare
   each task key, cause and reviewer with the report. Challenge any missing
   prerequisite with the register controller.
2. Read the [consent](../examples/consent.json) and [restoration](../examples/compensation.json)
   separately. Check actor, reviewer, scope, branch pair, revision, three-unit
   ceiling and time window. Mark the first step that must stop on withdrawal.
3. Compare your worksheet with each case in the reviewer's JSON. In the two
   withdrawal rows, counts are submits, effects and polls in that order.
   Each restarted tool runs in a fresh interpreter with the original stale
   packet against the same store. Verify the ledger trail and absence of a
   receipt. Repeat with the [policy checks](consent.md) if results differ.

| Incident | Required response | Owner and evidence to obtain |
| --- | --- | --- |
| Late correction | Reopen forecast, ownership, outreach, pricing and terms. Preserve security and staffing. | Desk-b follows the five separate requests in the report. The register controller reconciles the paths. |
| Missing or stale evidence, expiry, reassignment, changed scope or edited branch | Block the request. Preserve the old decision. | Branch controller obtains a current map, exact request and independent review within its validity window. |
| Withdrawal before dispatch | Hold immediately and on restart. Expect 0, 0, 0. | Branch controller retains the grant digest, withdrawal and prepared trail. |
| Withdrawal after an effect | Hold even readback under the revoked grant. Expect 1, 1, 0. | Integration owner preserves the attempted key and seeks separately authorized reconciliation. The evaluator's effect count cannot close the case. |
| Disputed readback | Stop submission and compensation. | Integration owner obtains a matching provider observation, decision digest and receipt. |
| Confirmed correction needs reversal | Use the independent restoration case below. | Branch controller checks map-8, the inverse request and both linked receipts. |

The [runner](../reviewer_pack.py) emits `reviewer-pack/1`. Each case includes
an owner, evidence request, expected result, observation and finding. Exit 0
means the 16 scripted checks matched, including expected holds. Exit 3 means
a mismatch. Exit 2 means the run is unusable. Escalate either failure to the
integration owner with the first differing case and matching source editions.
Keep that path experimental and use manual review until a clean replay and an
independent disposition. A match grants no authority.

## Limits, overrides and rollback

* The graph trusts the supplied register, declared dependencies, source
  timestamps and complete revision history. It cannot discover omitted edges
  or authenticate a reviewer. The [paired graph exercise](challenge-worlds.md)
  uses literal rules. No learned model runs. Treat any model proposal as an
  untrusted suggestion and check the original record independently.
* A withdrawal takes effect when the simulator sees it on the prepared grant.
  This checks serialized steps with intact stores. It cannot interrupt work
  already submitted, discover revocation remotely or protect a copied store.
  Missing stores or conflicting observations require escalation. Never start
  a new run to erase uncertainty.
* Record a proposed override with its reason, exact changed fields, owner,
  reviewer, evidence and expiry. Preserve both editions. An override cannot
  bypass a hold, opt-out or withdrawal. The east-branch edit must fail.
* In a separate, still-authorized case the integration owner resolves a
  disputed readback. Only after confirmation can a new west-to-north grant
  be prepared. Verify one effect per key, the reverse link and both receipts.
  If either receipt is absent, freeze the branch and retain both histories.
  For a software regression restore the previous reviewed tools together with
  matching fixtures. Keep incident evidence intact and reconcile any open
  attempt before resuming.
