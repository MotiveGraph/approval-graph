"""The owner imports a reviewed, closed JSON document. No user-defined expressions."""
from itertools import chain
import json
from pathlib import Path
import re


CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text("utf-8"))
RELATIONS = CATALOG["relations"]
KINDS = frozenset(chain.from_iterable(CATALOG["groups"].values()))
AUTHORITIES = frozenset(p["authority"] for p in RELATIONS.values())
LIMIT = 50_000


class Invalid(ValueError):
    """Stable codes omit source text and private row contents."""


def require(value, code):
    if not value:
        raise Invalid(code)


def identifier(value):
    require(type(value) is str and re.fullmatch("[a-z][a-z0-9_-]{0,62}", value), "ID")
    return value


def tick(value):
    require(type(value) is int and 0 <= value <= 2_000_000_000, "TIME")
    return value


def fields(row, keys):
    require(type(row) is dict and row.keys() == set(keys.split()), "SHAPE")


def sequence(values, max_size, lower=0):
    require(type(values) is list and lower <= len(values) <= max_size, "COUNT")
    return values


def mapping(data, key, columns, maximum, minimum=0):
    result = {}
    for row in sequence(data[key], maximum, minimum):
        fields(row, "id " + columns)
        token = identifier(row["id"])
        require(token not in result, "DUPLICATE")
        result[token] = row
    return result


def names(values, limit, valid=None):
    ids = [identifier(x) for x in sequence(values, limit, 1)]
    require(len(set(ids)) == len(ids), "DUPLICATE")
    if valid is not None:
        require(set(ids).issubset(valid), "REFERENCE")
    return set(ids)


def validate(data):
    fields(data, "version workspace edition purposes nodes sources claims observations copies explanations")
    require(data["version"] == "mg.context/1", "VERSION")
    identifier(data["workspace"])
    require(tick(data["edition"]) >= 1, "EDITION")
    purposes = names(data["purposes"], 32)
    nodes = mapping(data, "nodes", "kind", 4096, 1)
    sources = mapping(data, "sources", "authority", 2048)
    claims = mapping(data, "claims", "case subject predicate object purposes", 8192)
    events = mapping(data, "observations", "claim source op valid until known", 16384)
    copies = mapping(data, "copies", "observation", 16384)
    models = mapping(data, "explanations", "case actor perspective hypothesis question purposes for against", 128)

    def kind(id_, allowed):
        require(identifier(id_) in nodes and nodes[id_]["kind"] in allowed, "NODE")

    for n in nodes.values():
        require(type(n["kind"]) is str and n["kind"] in KINDS, "KIND")
    for s in sources.values():
        require(identifier(s["authority"]) in AUTHORITIES, "AUTHORITY")
    triples = set()
    for c in claims.values():
        spec = RELATIONS.get(identifier(c["predicate"]))
        require(spec is not None, "PREDICATE")
        kind(c["case"], {"Opportunity"})
        kind(c["subject"], {spec["from"]})
        kind(c["object"], {spec["to"]})
        for field in ("subject", "object"):
            if nodes[c[field]]["kind"] == "Opportunity":
                require(c[field] == c["case"], "CROSS_CASE")
        require(c["subject"] != c["object"], "SELF")
        names(c["purposes"], 32, purposes)
        key = tuple(c[k] for k in ("case", "subject", "predicate", "object"))
        require(key not in triples, "ALIAS")
        triples.add(key)
    stamps = set()
    for o in events.values():
        require(identifier(o["claim"]) in claims and identifier(o["source"]) in sources, "REFERENCE")
        authority = RELATIONS[claims[o["claim"]]["predicate"]]["authority"]
        require(sources[o["source"]]["authority"] == authority, "AUTHORITY")
        require(o["op"] in ("assert", "withdraw"), "OP")
        require(tick(o["valid"]) < tick(o["until"]), "WINDOW")
        stamp = (o["claim"], o["source"], tick(o["known"]), o["valid"])
        require(stamp not in stamps, "COLLISION")
        stamps.add(stamp)
    for k, c in copies.items():
        require(k not in events and identifier(c["observation"]) in events, "COPY")

    for m in models.values():
        kind(m["case"], {"Opportunity"})
        kind(m["actor"], {"Organization", "Committee", "Team", "Person"})
        kind(m["hypothesis"], {"Hypothesis"})
        kind(m["question"], {"Question"})
        require(m["perspective"] in ("buyer", "seller", "partner"), "PERSPECTIVE")
        audience = names(m["purposes"], 32, purposes)
        seen = set()
        for side in ("for", "against"):
            for rule in sequence(m[side], 12, 1):
                clause = frozenset(names(rule, 12, claims))
                require(clause not in seen, "REPEATED_CLAUSE")
                seen.add(clause)
                for k in clause:
                    c = claims[k]
                    require(c["case"] == m["case"], "CROSS_CASE")
                    require(audience.issubset(c["purposes"]), "DISCLOSURE")
                    # Interpretations may never be their own observations.
                    require(all(nodes[c[f]]["kind"] != "Hypothesis" for f in ("subject", "object")),
                            "CIRCULAR")
    return data


def decode(text):
    def unique(pairs):
        values = dict(pairs)
        require(len(values) == len(pairs), "DUPLICATE_KEY")
        return values
    require(type(text) is str and len(text.encode("utf-8")) <= 8_388_608, "SIZE")
    try:
        return json.loads(text, object_pairs_hook=unique, parse_constant=lambda _: require(False, "NUMBER"))
    except Invalid:
        raise
    except (ValueError, RecursionError) as exc:
        raise Invalid("JSON") from exc
