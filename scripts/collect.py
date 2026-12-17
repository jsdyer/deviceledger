"""Project only licence metadata and exact identifier-to-licence links."""

from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unicodedata
import xml.etree.ElementTree as ET

from index_check import verify
from source import OUT, fetch, options, save, status

API = "https://health-products.canada.ca/api/medical-devices/"


def identifiers_xml(b):
    events = ET.iterparse(io.BytesIO(b), events=("start", "end"))
    _, root = next(events)
    depth = 0
    for event, node in events:
        if event == "start":
            depth += 1
            continue
        if depth == 1:
            if node.tag.split("}")[-1] != "DeviceIdentifier":
                raise ValueError("Unexpected row in archived identifier export")
            fields = {c.tag.split("}")[-1]: c.text for c in node}
            if len(fields) != len(node) or any(len(c) for c in node):
                raise ValueError("Duplicate or nested field in archived identifier export")
            yield fields
            root.clear()
        depth -= 1


def normalize(s):
    if s is not None and not isinstance(s, str):
        raise ValueError("Unexpected identifier type")
    return unicodedata.normalize("NFKC", s or "").strip().upper()


def index_identifiers(records, state, known, parts):
    rows = blank = unmatched = matched = repeats = 0
    for record in records:
        rows += 1
        code = normalize(record["device_identifier"])
        number = str(record["original_licence_no"])
        if not code:
            blank += 1
        elif number not in known:
            unmatched += 1
        else:
            matched += 1
            prefix = hashlib.sha256(code.encode()).hexdigest()[:2]
            key = (code, number, state)
            bucket = parts[prefix]
            if key in bucket:
                repeats += 1
            else:
                bucket.add(key)
    return dict(identifier_rows=rows, blank_rows=blank, unmatched_rows=unmatched,
                matched_rows=matched, repeated_rows=repeats, links=matched - repeats)


def publish(seed, rows, parts, sources, output=OUT):
    # A failed readback must not replace the previous local lookup or its receipt.
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "candidate"
        for prefix, values in parts.items():
            save("identifiers/" + prefix + ".json", sorted(values), candidate)
        save("licences.json", rows, candidate)
        result = verify(candidate, rows, parts, sources)
        status(seed, candidate, sources=sources, companies=API + "company/?type=json", **result)
        old = Path(tmp) / "previous"
        if output.exists():
            output.rename(old)
        try:
            candidate.rename(output)
        except OSError:
            if old.exists():
                old.rename(output)
            raise


def collect(seed):
    firms = {
        r["company_id"]: r["company_name"]
        for r in json.loads(fetch(API + "company/?type=json", "device0", seed))
    }
    if len(firms) < 1000:
        raise ValueError("Incomplete companies")
    known = set()
    rows = []
    parts = defaultdict(set)
    sources = []
    # Load both licence states before matching either identifier export.
    for state, num in [("active", "18"), ("archived", "22")]:
        url = API + "licence/?state=" + state + "&type=json&lang=en"
        data = json.loads(fetch(url, "lic" + num, seed))
        if len(data) < 20000:
            raise ValueError("Unexpected licence count")
        valid = set()
        for r in data:
            n = str(r["original_licence_no"])
            if not n.isdigit() or n in valid:
                raise ValueError("Invalid licence key")
            if n in known:
                raise ValueError("Ambiguous licence number across files")
            valid.add(n)
            known.add(n)
            rows.append(
                [
                    n,
                    state,
                    r["licence_name"] or "",
                    firms.get(r["company_id"]) or "Company unavailable",
                    str(r["appl_risk_class"] or ""),
                    r["first_licence_status_dt"],
                    r["end_date"],
                    r["licence_status"],
                    r["licence_type_desc"],
                ]
            )
        sources.append(dict(state=state, licences=len(data), url=url,
                            latest=max(r["last_refresh_dt"] or "" for r in data)))
    for source in sources:
        state = source["state"]
        fmt, key = ("json", "device6") if state == "active" else ("xml", "device8")
        ids = API + "deviceidentifier/?state=" + state + "&type=" + fmt
        raw = fetch(ids, key, seed, 600000000)
        records = json.loads(raw) if fmt == "json" else identifiers_xml(raw)
        source.update(index_identifiers(records, state, known, parts), identifiers=ids)
        if source["matched_rows"] < 100000:
            raise ValueError("Incomplete identifier export")
        del records, raw
    publish(seed, rows, parts, sources)


if __name__ == "__main__":
    collect(options())
