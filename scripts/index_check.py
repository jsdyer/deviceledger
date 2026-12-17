"""Check the actual Pages lookup files against the collector's parsed identities."""

from collections import Counter
from hashlib import sha256
import json


def verify(directory, licences, expected, sources):
    states = {"active", "archived"}
    files = directory / "identifiers"
    prefixes = {f"{i:02x}" for i in range(256)}
    if set(expected) != prefixes or {p.name for p in files.iterdir()} != {
        prefix + ".json" for prefix in prefixes
    }:
        raise ValueError("Incomplete identifier file set")

    saved = json.loads((directory / "licences.json").read_bytes())
    if saved != licences:
        raise ValueError("Saved licence records differ from the source projection")
    known = {row[0] for row in saved}
    if len(known) != len(saved) or any(
        len(row) != 9 or not row[0].isdigit() or row[1] not in states for row in saved
    ):
        raise ValueError("Missing, ambiguous or invalid licence")
    licence_counts = Counter(row[1] for row in saved)
    del saved

    # Keep only one decoded file in memory. Exact membership, strict order
    # (no repeats) and equal length imply equality with the expected set.
    links = Counter()
    for prefix, wanted in expected.items():
        records = json.loads((files / (prefix + ".json")).read_bytes())
        if not isinstance(records, list) or not records or len(records) != len(wanted):
            raise ValueError(f"Incorrect link count in identifier file {prefix}")
        previous = None
        bucket = int(prefix, 16)
        for code, licence, state in records:
            key = (code, licence, state)
            if (not code or sha256(code.encode("utf-8")).digest()[0] != bucket
                    or licence not in known or state not in states or key not in wanted
                    or (previous is not None and key <= previous)):
                raise ValueError(f"Invalid, repeated or misplaced link in identifier file {prefix}")
            previous = key
            links[state] += 1

    # A licence may stay active even after one of its identifiers is archived.
    # Count by each file's own state, not by equating the two states.
    if len(sources) != len(states) or {s["state"] for s in sources} != states:
        raise ValueError("Incomplete source states")
    for source in sources:
        state = source["state"]
        fields = ("licences", "identifier_rows", "blank_rows", "unmatched_rows",
                  "matched_rows", "repeated_rows", "links")
        if (any(type(source[k]) is not int or source[k] < 0 for k in fields)
                or licence_counts[state] != source["licences"]
                or links[state] != source["links"]
                or source["matched_rows"] != links[state] + source["repeated_rows"]
                or source["identifier_rows"] != source["blank_rows"]
                + source["unmatched_rows"] + source["matched_rows"]):
            raise ValueError(f"Unreconciled {state} identifier or licence counts")
    return dict(links=sum(links.values()), verified_shards=len(prefixes))
