# Which approvals reopen after a late correction?

This offline preview reconstructs one fictional deal at two observation cutoffs. The analyst saw twelve seats on January 5. A price and quantity correction arrived on January 8, effective January 3. The seller had also changed, and the buyer withdrew marketing permission. The SSO requirement and specialist schedule stayed the same.

From Approval Graph, run with Python 3.12. All commands use local JSON and the standard library.

~~~sh
python -I -B -S context.py as-of examples/context/facts.json examples/context/register.json --valid-at 2027-01-05T00:00:00Z --known-at 2027-01-05T00:00:00Z
python -I -B -S context.py impact examples/context/facts.json examples/context/register.json --valid-at 2027-01-05T00:00:00Z --known-at 2027-01-09T00:00:00Z
python -I -B -S context.py why examples/context/facts.json examples/context/register.json --valid-at 2027-01-05T00:00:00Z --known-at 2027-01-09T00:00:00Z --target terms
python -I -B -S context.py what-if examples/context/facts.json examples/context/register.json --valid-at 2027-01-05T00:00:00Z --known-at 2027-01-09T00:00:00Z --scenario examples/context/scenario.json
~~~

The first query exits 0. The other three intentionally exit 3 with a hold. Exit 4 means a failed verification and 2 means invalid input or an unusable destination. A review result never grants approval. All four commands leave inputs unchanged.

## Read the timeline

Keep January 5 as the business date. Change only the observation cutoff at midnight UTC. An impact compares that view to the [reviewed baseline](../examples/context/register.json).

| Known by | Newly visible evidence | Cumulative reviews since the baseline |
| --- | --- | --- |
| January 5 | 12 seats at 12,500 USD cents per seat | None |
| January 6 | Reviewer moves from desk-a to desk-b | None |
| January 7 | Commercial owner changes | Ownership and terms |
| January 9 | 9 seats at 11,900 cents, marketing permission withdrawn | Forecast, outreach, ownership, pricing and terms |
| January 12 | Approval expires | Same five, with expiry as another reason for terms |

The original forecast inputs yield 150,000 cents by simple multiplication. Reconstructing the corrected view yields 107,100 cents. Keep the original forecast cutoff when evaluating what the analyst knew. This illustration uses a quantity and price calculation only.

For the January 9 explanation, follow `paths.terms`. The owner reaches terms through ownership. The price and seat count reach it through pricing. The schedule still reaches terms through staffing with `changed: false`. Both security and staffing are unaffected. Resolve each path's `fact` in `before.facts` and `after.facts` for values, revision IDs, clocks and source pointers. Each pointer identifies the original CRM Diff cut and one-based record with a canonical row digest. Missing facts have no current pointer.

The [rival scenario](../examples/context/scenario.json) adds an alternative at 12,400 cents. Its comparison starts from the actual January 9 view. Only pricing and terms change in that comparison. A hypothetical value carries the scenario digest and the ID it replaces. It cannot inherit the actual source pointer. Simulation emits no tasks.

## Review the contract

- [CRM Diff output](../examples/context/facts.json) supplies `fact-revisions/1` for a single entity and scope. The [index](../motivegraph/temporal.py) checks the envelope digest, types, entity, record positions, clocks and supersession chains. It refuses quarantined data. Keep the source for independent evidence verification.
- `as-of` selects the latest observed edition per predicate whose validity covers the requested instant. Observation is inclusive. A valid interval includes its start and excludes its end. A bounded correction overlays an older edition only within that interval. The output includes observed correction links and omits future observations, including their digests. This query reconstructs facts without issuing a judgment on the baseline.
- `context-register/1` binds one reviewed baseline, its selected fact-map digest and a complete list of approval dependencies. Maintain the register independently. Each edge names its source with `from`. For a fact, use `owns` for the seller and `supports`, `restricts` or `contradicts` for other evidence. For a prerequisite approval use `depends_on`. Record `asserted`, `inferred` or `confirmed` separately. The timeline derives `corrects` only from visible supersessions. Inferred edges can trigger conservative review and cannot authorize a decision.
- `impact` and `why` reject an unavailable or expired baseline and comparisons before its observation time. A different typed value, missing required value or crossed expiry boundary affects every declared downstream path. An identical restatement keeps its new evidence pointer without reopening the approval. Expiry is inclusive at the later of the business and observation clocks. `why` limits the path explanation to the requested target and emits no tasks.
- `decision-context/1` impact includes both snapshots, every changed and unchanged path, affected and unaffected IDs, task keys and a register digest. A task's identity uses scope, entity and approval. A reviewer transfer changes assignment only. Use `--save` with a new JSON path outside the checkout. Repeat the same impact with `--prior` pointing to that receipt to get an empty `new_task_keys` list. A different cut requires a fresh comparison. Match stable keys across cuts. The CLI has no persistent queue.
- `context-scenario/1` supplies the same scope and entity with a nonempty `changes` map of existing predicates to typed replacement values. `what-if` shows differences against the observed snapshot at the same clocks. Existing holds remain on the actual record regardless of the simulation.
- All digests use SHA-256 over sorted, compact UTF-8 JSON with ASCII escapes. The receipt digest excludes its own `sha256`. A digest can detect changes against a trusted copy. It cannot verify identity, completeness, the truth of a record or authority. Supply the same complete register when replaying a cut. This preview has one static register per comparison and does not infer policy history.

## Reproduce the checks

~~~sh
python -I -B -S check_context.py
python -I -B -S check_context.py --crm-dir ../../samuelgtm/crm-diff --desk-dir ../deal-desk
~~~

The first command works standalone. [Golden paths](../examples/context/golden.json) list every route and expected impact at five cuts. The test compares the original snapshot to one built from a truncated history, tests a cycle and two routes to one approval, and verifies simulation isolation. The [held-out cases](../examples/context/held-out.json) are seven separate synthetic challenges. The comparison counts avoided reviews only after checking every path and both impact sets. The fixtures select 17 of 49 possible reviews, with 32 avoided and zero missing on these declared dependencies. The cases are public regression examples. They cannot establish performance on unseen field data.

The second command takes the paths of two trusted local source directories with matching previews. It runs CRM Diff, this graph and Deal Desk as separate processes, compares both frozen interchange files and checks reviewer transfer, expiry, one new rival and a price change in temporary storage. No network, model or service is involved.

Keep fixtures fictional. Limits are 1,000 revisions, 128 approvals, 64 incoming edges per approval, 24 steps per path and 4,096 paths across all targets. Oversized graphs fail closed. The [existing commercial event workflow](../commercial.py) stays separate. No conversion or release upgrade is required. The [MIT license](../LICENSE) covers the code and fictional examples, including the CRM Diff interchange fixture. See [license scope](../NOTICE.md).
