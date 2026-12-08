"""Project only licence metadata and exact identifier-to-licence links."""

from source import *
import xml.etree.ElementTree as ET, io, collections, unicodedata

API = "https://health-products.canada.ca/api/medical-devices/"


def identifiers_xml(b):
    events = ET.iterparse(io.BytesIO(b), events=("start", "end"))
    _, root = next(events)
    for event, node in events:
        if event == "end" and node.tag.split("}")[-1] == "DeviceIdentifier":
            yield {c.tag.split("}")[-1]: c.text for c in node}
            root.clear()


def normalize(s):
    return unicodedata.normalize("NFKC", s or "").strip().upper()


def collect(seed):
    firms = {
        r["company_id"]: r["company_name"]
        for r in json.loads(fetch(API + "company/?type=json", "device0", seed))
    }
    if len(firms) < 1000:
        raise ValueError("Incomplete companies")
    known = set()
    rows = []
    parts = collections.defaultdict(set)
    sources = []
    for state, num, key in [("active", "18", "device6"), ("archived", "22", "device8")]:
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
        fmt = "json" if state == "active" else "xml"
        ids = API + "deviceidentifier/?state=" + state + "&type=" + fmt
        raw = fetch(ids, key, seed, 600000000)
        records = json.loads(raw) if fmt == "json" else identifiers_xml(raw)
        total = unmatched = 0
        for r in records:
            code = normalize(r["device_identifier"])
            n = str(r["original_licence_no"])
            if not code:
                continue
            if n not in known:
                unmatched += 1
                continue
            prefix = hashlib.sha256(code.encode()).hexdigest()[:2]
            parts[prefix].add((code, n, state))
            total += 1
        if total < 100000:
            raise ValueError("Incomplete identifier export")
        sources.append(
            dict(
                state=state,
                licences=len(data),
                latest=max(r["last_refresh_dt"] or "" for r in data),
                matched_rows=total,
                unmatched_rows=unmatched,
                url=url,
                identifiers=ids,
            )
        )
        del records, raw
    if len(parts) != 256:
        raise ValueError("Incomplete identifier index")
    for prefix, values in parts.items():
        save("identifiers/" + prefix + ".json", sorted(values))
    save("licences.json", rows)
    status(
        seed,
        sources=sources,
        links=sum(map(len, parts.values())),
        companies=API + "company/?type=json",
    )


if __name__ == "__main__":
    collect(options())
