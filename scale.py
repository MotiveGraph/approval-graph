"""Measure three offline impact strategies on independent fictional cases."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from motivegraph.approval_impact import read
from motivegraph.contract import Invalid, require
from motivegraph.temporal import digest, paths_for, query

EXAMPLE = ROOT / "examples/context"
FACTS = read(EXAMPLE / "facts.json")
BOOK = read(EXAMPLE / "register.json")
VALID = BOOK["baseline"]["valid_at"]
KNOWN = "2027-01-09T00:00:00Z"
SIZES = (1000, 10000, 100000)


def peak_bytes():
    """Process lifetime high water mark. Run one size per interpreter."""
    if sys.platform == "win32":
        import ctypes as ct

        class Counters(ct.Structure):
            _fields_ = [("size", ct.c_ulong), ("faults", ct.c_ulong),
                        ("peak", ct.c_size_t), ("other", ct.c_size_t * 7)]

        counters = Counters()
        if not ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1), ct.byref(counters), ct.sizeof(counters)):
            raise OSError("Memory measurement unavailable")
        return counters.peak
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def machine():
    return dict(system=platform.system(), architecture=platform.machine(),
                python=platform.python_version(), logical_cpus=os.cpu_count())


def impact(number, length):
    """Rebind the fictional template and reviewed baseline to a unique entity."""
    entity = f"deal-{number:024x}"
    rows = [dict(row, entity=entity) for row in FACTS["revisions"][:length]]
    packet = dict(FACTS, entity=entity, revisions=rows)
    del packet["sha256"]
    packet["sha256"] = digest(packet)
    reviewed = {row["predicate"]: row for row in rows[:12]}
    book = dict(BOOK, entity=entity, baseline=dict(BOOK["baseline"], facts_sha256=digest(reviewed)))
    result = query(packet, book, "impact", VALID, KNOWN)
    # Commit to every response field including clocks, paths, causes and reviewer.
    return [result["state"], result["affected"], result["sha256"]]


def changes(size, seed):
    # One reviewer transfer, one ownership change, one full amendment per 100.
    # The transfer is followed by a second amendment on the same case.
    selected = random.Random(seed).sample(range(size), 3 * (size // 100))
    return ([(i, 13) for i in selected[::3]] + [(i, 14) for i in selected[1::3]]
            + [(i, 17) for i in selected[2::3]] + [(i, 17) for i in selected[::6]])


def full(size, events):
    latest = dict(events)
    return [impact(i, latest.get(i, 12)) for i in range(size)]


def invalidate(answers, events):
    # No shared edges between entities. Only edited entities need a fresh query.
    for i, length in events:
        answers[i] = impact(i, length)


def save(path, key, cursor, answers):
    record = dict(schema="impact-checkpoint/1", key=key, cursor=cursor, answers=answers)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, separators=(",", ":"))
    return digest(record)


def batch_key(size, events):
    return digest([size, events, FACTS, BOOK, VALID, KNOWN])


def resume(path, expected, size, events):
    record = json.loads(path.read_bytes())
    require(record["schema"] == "impact-checkpoint/1" and digest(record) == expected
            and record["key"] == batch_key(size, events) and len(record["answers"]) == size
            and 0 <= record["cursor"] <= len(events), "CHECKPOINT")
    answers = record["answers"]
    invalidate(answers, events[record["cursor"]:])
    return answers


def limits():
    """Run negative controls through the same path validator used by query."""
    def node(i, *sources):
        return dict(id=f"n{i}", edges=[dict(relation="supports" if s == "seats" else "depends_on",
                                            status="confirmed", **{"from": s}) for s in sources])

    chain = [node(0, "seats")] + [node(i, f"n{i-1}") for i in range(1, 25)]
    dense = chain[:2] + [node(i, f"n{i-1}", f"n{i-2}") for i in range(2, 20)]
    shapes = {"cycle": [node(0, "n0")], "depth_25": chain, "paths_over_4096": dense,
              "nodes_129": [node(i, "seats") for i in range(129)],
              "inputs_65": [node(0, *(["seats"] * 65))]}
    rejected = {}
    for name, nodes in shapes.items():
        try:
            paths_for(dict(approvals=nodes), {"seats"})
        except Invalid as error:
            rejected[name] = str(error)
        else:
            raise Invalid("UNBOUNDED_GRAPH")
    return rejected


def benchmark(size, seed, path):
    require(size in SIZES, "BATCH_LIMIT")
    start = perf_counter()
    events = changes(size, seed)
    key = batch_key(size, events)
    baseline = full(size, [])
    prepared = perf_counter()
    expected = full(size, events)
    recomputed = perf_counter()
    cursor = len(events) // 2
    invalidate(baseline, events[:cursor])
    paused = perf_counter()
    pin = save(path, key, cursor, baseline)
    saved = perf_counter()
    invalidate(baseline, events[cursor:])
    updated = perf_counter()
    recovered = resume(path, pin, size, events)
    replayed = perf_counter()
    require(expected == baseline == recovered, "ANSWER_MISMATCH")
    affected = [[i, a] for i, (_, names, _) in enumerate(expected) for a in names]
    require(all((state == "HOLD") == bool(names) for state, names, _ in expected), "STATE")
    held = sum(row[0] == "HOLD" for row in expected)
    require(held == size // 40 and len(affected) == 95 * (size // 1000), "CONTROL_TOTALS")
    rejected = limits()
    return dict(schema="impact-scale/1", cases=size, seed=seed, events=len(events),
                affected=len(affected), held=held,
                affected_sha256=digest(affected), answers_sha256=digest(expected), equal=True,
                unsupported=rejected, machine=machine(), authority="none", external_actions=0,
                seconds=dict(prepare=prepared-start, full=recomputed-prepared,
                             incremental=(paused-recomputed)+(updated-saved), save=saved-paused,
                             resume=replayed-updated, total=perf_counter()-start), peak_bytes=peak_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, choices=SIZES, default=1000)
    parser.add_argument("--seed", type=int, default=38)
    args = parser.parse_args()
    try:
        with TemporaryDirectory() as tmp:
            report = benchmark(args.size, args.seed, Path(tmp) / "checkpoint.json")
    except (ValueError, OSError, MemoryError, KeyError, TypeError) as error:
        print(json.dumps(dict(state="UNVERIFIED", reason=str(error) if isinstance(error, Invalid)
                              else type(error).__name__, external_actions=0)))
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
