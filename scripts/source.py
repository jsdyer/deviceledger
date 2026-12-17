"""Only the public projection is written into the Pages build."""

import argparse, datetime, hashlib, json, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist/data"


def options():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--seed", type=Path, help="Local source files for offline verification"
    )
    return p.parse_args().seed


def fetch(url, key, seed, limit=65000000):
    if seed:
        return (seed / key).read_bytes()
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "CoolCode.ca public record lookup (+https://coolcode.ca/about/)"
                },
            )
            with urllib.request.urlopen(req, timeout=180) as r:
                if r.status != 200:
                    raise OSError("Incomplete response")
                b = r.read(limit + 1)
                if not b or len(b) > limit:
                    raise ValueError("Unexpected response size")
                return b
        except OSError:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def save(name, obj, directory=OUT):
    p = directory / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def status(seed, directory=OUT, **details):
    t = (
        datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        if not seed
        else None
    )
    save("status.json", dict(checked_at=t, **details), directory)
