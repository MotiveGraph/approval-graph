"""Exercise actual graph answers, checkpoint binding, interruption and shape limits."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scale


def rejects(fn, *args):
    try:
        fn(*args)
    except scale.Invalid:
        return
    raise AssertionError("Accepted unsupported batch or checkpoint")


def check(root):
    result = scale.benchmark(1000, 38, root / "run.json")
    assert result["equal"] and result["held"] == 25 and result["affected"] == 95
    assert result["unsupported"] == dict(cycle="DEPENDENCY_CYCLE", depth_25="PATH_LIMIT",
                                         paths_over_4096="PATH_LIMIT", nodes_129="COUNT", inputs_65="COUNT")
    rejects(scale.benchmark, 100001, 38, root / "large.json")
    assert scale.changes(1000, 13) != scale.changes(1000, 38)
    events = [(0, 13), (1, 14), (0, 17)]
    expected = scale.full(3, events)
    assert [x[:2] for x in expected] == [
        ["HOLD", ["forecast", "outreach", "ownership", "pricing", "terms"]],
        ["HOLD", ["ownership", "terms"]], ["REVIEW", []]]
    assert scale.impact(0, 13)[:2] == ["REVIEW", []]
    assert scale.impact(0, 13)[2] != scale.impact(0, 12)[2]
    for cursor in range(len(events) + 1):
        path = root / f"cut-{cursor}.json"
        answers = scale.full(3, events[:cursor])
        key = scale.batch_key(3, events)
        pin = scale.save(path, key, cursor, answers)
        raw = path.read_bytes()
        assert scale.resume(path, pin, 3, events) == expected
        assert path.read_bytes() == raw
        rejects(scale.resume, path, pin, 4, events)
        rejects(scale.resume, path, pin, 3, events[::-1])
        record = json.loads(raw)
        record["answers"][0][0] = "UNVERIFIED"
        path.write_text(json.dumps(record), "utf-8")
        rejects(scale.resume, path, pin, 3, events)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check(Path(tmp))
    print("Verified scoped answers, interruption at every cursor, tampering and graph limits.")
