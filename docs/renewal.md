# What follows the renewal to its new reviewer?

Desk-b inherits R-17 from desk-a with one evidence question. **Obtain the signed disposition of the quoted email exception** on line 6 of notice-17. The signed method remains the portal. The marketing opt-out stays in force. The commercial owner remains seller-a.

Use Python 3.12 from Approval Graph with the matching local previews. The directory arguments load Python code. Use only trusted source directories.

~~~sh
python -I -B -S renewal_review.py --reply-dir ../../ai-gtm-co/reply-desk --desk-dir ../deal-desk ../../ai-gtm-co/reply-desk/example/renewal.json ../deal-desk/examples/renewal.json examples/renewal.json
python -I -B -S renewal_review.py --reply-dir ../../ai-gtm-co/reply-desk --desk-dir ../deal-desk ../../ai-gtm-co/reply-desk/example/renewal.json ../deal-desk/examples/renewal.json examples/renewal.json --request-only
python -I -B -S check_renewal.py --reply-dir ../../ai-gtm-co/reply-desk --desk-dir ../deal-desk
~~~

Both replay commands print local JSON and exit 3 (`HOLD`). The check exits 0. The second replay exports only the outstanding evidence request, its source binding, assignment and review controls. It leaves out prices and unrelated cases. Keep any saved output in separate approved storage. Nothing is sent, approved or booked.

## Read the same case across four events

| Date in 2027 | Event | Review impact |
| --- | --- | --- |
| February 19 | First notice | Establish a review baseline. The May 1 renewal requires notice by March 2. |
| February 22 | Signed correction | The quote moves from 12,000 to 11,000 USD cents per seat. Pricing and dependent terms reopen. |
| February 23 | Clock check | The eight-day alternative can no longer meet March 2. Availability and terms reopen. |
| February 23 | Transfer | Only the reviewer changes. The case and task key stay fixed. |

Inspect `events` in `renewal-review/1`. Each event keeps citations, the current restrictions, a frontier per demand scenario, a review gate and the causes of each reopening. A baseline records no previous approval. Unchanged facts retain their review status. A new document with the same operative values can change citations without reopening anything.

The [dependency rules](../renewal_review.py) connect price to pricing, renewal and delivery obligations to notice, exceptions to channel review and time constraints to availability. These four reviews feed terms. Marketing has an independent restriction. Review the dependency list against the actual decision before interpreting an unaffected result. The clock check runs before transfer so a change due to elapsed time remains visible.

The minimal request concerns unresolved evidence only. Each distinct unconfirmed exception channel needs one signed disposition. A signed matching exception removes that question. A blocked demand scenario remains a commercial planning issue even after the evidence arrives. A human must still decide whether any alternative is acceptable. Reviewer time remains unmeasured.

## Verify the inputs

The [transfer register](../examples/renewal.json) uses `renewal-transfer/1` and binds the scope, case, commercial owner, latest document, transfer date and complete Deal Desk policy digest. That policy in turn binds the original Reply Desk register. The transfer date is the source cutoff. The prior and new reviewers must differ. The stable task key depends on scope, case and terms review only.

The replay recomputes evidence and options from source in memory. It accepts no detached decision receipts. Keep all three registers under independent review. Digests are SHA-256 over sorted compact JSON with ASCII escapes encoded in UTF-8. They do not authenticate a reviewer or detect coordinated replacement of all trusted records. The preview models one transfer and a fixed policy. It cannot infer an omitted amendment or prove that the register is complete.

`UNVERIFIED` (4) withholds the handoff when verification fails. `REVIEW` (0) still requires a human. The request view uses `renewal-request/1` and carries the same case state. No service, model or live system is involved.
