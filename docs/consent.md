# Can the desk resume this correction?

Source preview for Python 3.12. The fictional desk wants to move R-17 from the north branch to the west branch. Its owner stays with the renewal desk. The branch controller reviewed this one change. Check the [shared example](../examples/consent.json) from this checkout.

~~~sh
python -I -B -S consent.py examples/consent.json
python -I -B -S check_consent.py
~~~

The first command prints `SIMULATE` and exits 0. That decision applies only to this local simulator. A policy hold names the branch controller and exits 3. An unreadable or ambiguous JSON document exits 2. All outputs declare zero external actions and no live authority.

## What the reviewer approved

The `fictional-consent/1` packet separates three records.

| Record | Check |
| --- | --- |
| `request` | One task key, commercial owner, action, actor, scope, deal, before and after branch, evidence revision, policy revision and integer cost. The only actions are `correct` and `restore`. |
| `approval` | A separate exact copy of the request, explicit approval, reviewer, issue and expiry times, and cost ceiling. The actor cannot review their own change. |
| `current` | The supplied UTC clock, actor, scope, owner, required reviewer, policy, revocation flag, cost ceiling and register evidence. Evidence must identify the same scope, deal, revision and starting branch. |

The `desk-1` rule charges three simulated units per dispatch. Both ceilings apply. UTC seconds include the issue time and exclude expiry. Changing a reviewer leaves ownership intact and requires another review. Missing evidence, extra fields, a different role or a revised branch blocks the action. A review queue entry alone supplies no consent.

The `simulation-policy/1` decision binds the request, entire grant and current context to separate SHA-256 digests of sorted, compact ASCII JSON. Delivery Recovery checks policy on each step and compares the grant and request with the prepared intent. It can reconcile only while consent still matches. Its [simulator guide](https://github.com/MotiveGraph/delivery-recovery/blob/main/docs/simulator.md) describes the store and interruptions.

To reverse a confirmed correction use the [separate restoration example](../examples/compensation.json). That request has the same task and owner, a later review, new evidence and the inverse change. Delivery Recovery also verifies the original provider receipt.

The fictional clock, reviewer identity, evidence and revocation source are trusted inputs. This preview cannot authenticate them or discover a newer register on its own. The fixture describes one local correction. No approval, CRM edit or outbound communication leaves the machine.
