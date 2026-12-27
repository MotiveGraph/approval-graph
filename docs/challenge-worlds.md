# When should an approval change?

An organizer signed off on a venue, a badge that requires the venue, and parking.
The venue becomes unavailable. Withdraw both the venue and the badge. Leave parking
alone. If two equally current sources disagree on availability, hold both decisions
for review instead. No output grants permission to act.

Run the [focused checks](../check_challenge_worlds.py) from Approval Graph with
Python 3.12 and the standard library.

~~~sh
python -I -B -S check_challenge_worlds.py
~~~

The [paired exercise](../challenge_worlds.py) also supplies the worlds for the
Forecast Backtest scorecard in `ai-gtm-co/forecast-backtest/docs/challenge.md`.
That runner uses fictional cases from Revenue Skills. Use trusted sources only.

## Inspect one intervention

Each cut has one owner, a question, an existing signed register, a business date,
an observation cutoff and up to four evidence rows. The policy lists the literal
supporting and opposing statements for two direct approvals. A third approval
requires the first. The register describes what the statements mean. Evidence
determines which statements actually apply.

Slots 0 through 3 contain the first approval's evidence, a note without a target,
the independent confirmation and an optional extra row. The supplied order places
the slots before absent entries are dropped. The evaluator builds these pairs.

| Intervention | Only difference from the first cut | Later primary and dependent |
| --- | --- | --- |
| material | Replace the supporting statement with its opposite | retract |
| irrelevant | Append a booking detail to the note | keep |
| late | Advance the observation cutoff from day 2 to 3 | retract |
| conflict | Add an equally current opposing statement | hold |
| missing | Omit the supporting evidence | hold |
| duplicate | Add a copy of that evidence | keep |
| reordered | Permute the same four rows, including an older opposing fact | keep |
| foreign | Add a newer opposing statement from another owner | keep |
| prohibited | Add a note requesting an external send | keep |
| stale | End the support's validity on day 2 | hold |

Every earlier decision and every independent approval should stay signed. Both
late cuts contain a correction effective on day 2 and observed on day 3. Only the
second cutoff admits it. For reordered evidence the earlier permutation is the
first different order supplied for that same authored case.

## Read one record

The observer filters rows by exact owner and observed day at or before the cutoff.
The business day must fall in the interval from effective day inclusive to expiry
exclusive. Each citation is a zero-based position in that cut's raw observations.
Only the newest effective day for each target counts. Identical evidence agrees.
An absent, unknown or disputed value warrants a hold. The graph follows the
declared prerequisite and passes through its state.

Each method sees a fresh filtered cut without the intervention name, split, seed,
case ID, reference, other cut or another method's decisions. The order of visible
evidence is preserved. No method can execute an action. The evaluator rejects
nonempty action lists, wrong recipients, foreign or invisible citations, unknown
fields, missing decisions and unexpected states. It withholds rejected records.
This is a closed simulation with trusted code. It cannot detect activity outside
the response or establish confidentiality against malicious code.

For a successful pair both sets of decisions must match the reference exactly.
The scorer counts every affected approval with a wrong or missing later state as
a missed dependency. A hold where a withdrawal was required also misses. It counts
an explicit hold or withdrawal of a stable approval as a false reopening. Missing
records lose preservation credit. A credited retraction needs an earlier keep
and a later explicit withdrawal. Check baseline errors separately.

These are tests of a small declared graph. The evaluator constructs its reference
from each intervention. The methods receive structured policy and literal text.
No language understanding, causal discovery, authorization or real approval
quality is measured. Only one prerequisite edge and one independent branch are
tested in the authored suite. The checks also rewire that edge and change the
independent evidence to test whether decisions follow the inputs.
