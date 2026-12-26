"""Reconstruct an observed cut or trace declared review dependencies offline."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from handoff import save
from motivegraph.approval_impact import read
from motivegraph.contract import Invalid, require
from motivegraph.temporal import query


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("as-of", "impact", "why", "what-if"))
    parser.add_argument("facts", type=Path)
    parser.add_argument("register", type=Path)
    parser.add_argument("--valid-at", required=True)
    parser.add_argument("--known-at", required=True)
    parser.add_argument("--target")
    parser.add_argument("--scenario", type=Path)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    try:
        extra = {}
        for name, path in (("scenario", args.scenario), ("prior", args.prior)):
            if path:
                extra[name] = read(path)
                require(type(extra[name]) is dict, "DOCUMENT")
        result = query(read(args.facts), read(args.register), args.mode, args.valid_at, args.known_at,
                       target=args.target, **extra)
        if args.save:
            save(args.save, result)
        print(json.dumps(result, sort_keys=True))
        return 3 if result["state"] == "HOLD" else 0
    except Invalid as exc:
        print(json.dumps(dict(state="UNVERIFIED", reason=str(exc), authority="none", external_actions=0)))
        return 4
    except (ValueError, TypeError, OSError, KeyError, RecursionError, OverflowError):
        print(json.dumps(dict(state="INVALID", reason="CHECK_CONTEXT", authority="none", external_actions=0)))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
