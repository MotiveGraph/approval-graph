# Can the crew still go?

Two sellers see the last installation crew. At 09:00 the roster accepts East's promise and reserves crew 7 for East. At 10:00 the dispatcher checks the reservation again. A correction recorded at 09:59 says the crew has been unavailable since 09:15. The site is still open. Which approval needs another look?

Run the [fictional example](../execution.py) from the checkout with Python 3.12 and the standard library.

~~~sh
python -I -B -S execution.py
python -I -B -S execution.py --records
python -I -B -S check_execution.py
~~~

The first two commands replay five alternatives and exit 0 on a completed replay, including holds. The last runs the [regression checks](../check_execution.py). All three run offline.

| At dispatch | Decision | Evidence |
| --- | --- | --- |
| East's reservation stands | PROCEED | Crew 7 still belongs to East-17 and the exact grant is current. |
| The other seller presents East's grant | HOLD | The seller and promise differ. |
| East changes the terms | HOLD | The grant covers east-v3. The request names east-v4. |
| The late correction arrives | HOLD | The roster now reports c9. The schedule relied on c8. |
| A new inquiry follows withdrawal | HOLD | The permissions register withdrew G-17. Sales interest cannot restore it. |

In the correction's `trace`, start at `crew-7`. Its `roster-correction` row gives both clocks and the new value. Reopen the crew decision first. The schedule waits on the crew and release waits on the schedule, even though their own records still match. Follow `blocked_by` to see each step. The independent site check stays `KEEP`.

## Try a different request

Import the module from the checkout in a local Python session. Each call to `example()` builds fresh records.

~~~python
from execution import decide, example

packet = example()
assert decide(packet)["state"] == "PROCEED"
packet["request"]["audience"] = "west-site"
assert decide(packet)["reasons"] == ["CHANGED_AUDIENCE"]
~~~

`decide(packet)` reads only its argument and returns a new dictionary. Only `PROCEED` clears this simulated check. A malformed packet returns `HOLD` with a validation reason and an empty trace. A valid packet includes the window, scope differences, prerequisite checks and the final permission check. Evidence IDs sort within each check.

## What must match

- **Request.** Compare the grant ID, promise, seller, action, audience, purpose, terms and slot exactly. Terms name an immutable edition. The only supported action is `dispatch`.
- **Grant.** The permissions register must supply an active `issued` record for that grant ID. Its value is the SHA-256 digest of the complete grant, including scope, window, root and dependencies, using sorted compact JSON with ASCII escapes. Editing both copies of the terms still breaks the binding. A visible, effective `withdrawn` record permanently stops that ID. A prior conflicting binding also blocks reuse. Obtain a new grant for a revised promise.
- **Dependencies.** Every node names its authoritative source, revision, expected value and direct prerequisites. The register must have one root, no cycles, no duplicate edges and no missing or detached nodes. The roster must assign the named slot to this promise. Check every reachable revision even when its value stayed the same.
- **Readback.** Supply a complete history through `now`, with `complete_through` equal to that instant. Use UTC seconds. Include facts recorded by then and effective in the interval from `valid_from` inclusive to `valid_to` exclusive. The grant uses the same boundary rule for issue and expiry. Withdrawals and conflicting grant bindings persist after their interval ends.
- **Conflicts.** Match both subject and authoritative source. A correction must close the old interval. Overlapping assertions with different revisions or values block the decision, regardless of arrival order. Identical assertions may corroborate each other. Each fact ID must be unique. A missing current match blocks dispatch.

Use the exact fields in `example()`. Identifiers are 1 to 64 ASCII letters, digits, underscores or hyphens, starting with a letter or digit. The limits are 128 nodes and 1,024 facts per packet.

The caller supplies the clock, authority assignments, immutable identifiers and complete records. A digest checks agreement with the supplied register. It cannot authenticate a source or discover an omitted withdrawal. This exercise starts after acceptance. It neither arbitrates concurrent reservations nor locks capacity between review and dispatch. Every result has `authority="none"` and `external_actions=0`.
