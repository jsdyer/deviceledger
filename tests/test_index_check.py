"""Exercise the collector and the readback using small generated exports."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from collect import identifiers_xml, index_identifiers, publish
from index_check import verify


def identifier(code, licence=1):
    return {"device_identifier": code, "original_licence_no": licence}


def examples():
    # At least one synthetic code in each of the 256 real SHA-256 buckets.
    codes = {}
    for i in range(10000):
        code = f"TEST-{i}"
        codes.setdefault(sha256(code.encode()).hexdigest()[:2], code)
        if len(codes) == 256:
            return codes
    raise AssertionError("Incomplete test population")


class IdentifierChecks(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name) / "data"
        self.licences = [["1", "active", "Licence A", "Co", "2", None, None, "I", "Device"],
                         ["2", "archived", "Licence B", "Co", "2", None, None, "X", "Device"]]
        self.parts = defaultdict(set)
        codes = examples()
        active = [identifier(code) for code in codes.values()]
        active.extend([identifier(codes["00"], 2), identifier("  " + codes["00"].lower() + "  "),
                       identifier("MISSING", 3), identifier(None)])
        # An archived identifier can appear on an active licence.
        archived = [identifier(codes["00"], 1)]
        self.sources = []
        for state, records in [("active", active), ("archived", archived)]:
            counts = index_identifiers(records, state, {"1", "2"}, self.parts)
            self.sources.append(dict(state=state, licences=1, **counts))
        publish(True, self.licences, self.parts, self.sources, output=self.output)

    def check_files(self):
        return verify(self.output, self.licences, self.parts, self.sources)

    def file(self, prefix):
        return self.output / "identifiers" / (prefix + ".json")

    def test_account_for_every_source_row_and_verify_the_actual_files(self):
        receipt = json.loads((self.output / "status.json").read_bytes())
        self.assertIsNone(receipt["checked_at"])
        self.assertEqual(receipt["verified_shards"], 256)
        self.assertEqual(receipt["links"], 258)
        self.assertEqual(receipt["sources"][0], dict(
            state="active", licences=1, identifier_rows=260, blank_rows=1,
            unmatched_rows=1, matched_rows=258, repeated_rows=1, links=257))
        self.assertEqual(receipt["sources"][1]["links"], 1)
        self.assertEqual(self.check_files(), {"links": 258, "verified_shards": 256})

    def test_same_size_changes_still_fail(self):
        path = self.file("01")
        row = json.loads(path.read_bytes())[0]
        for change in ([row[0], "2", "active"], [row[0], "1", "archived"], [row[0], "3", "active"]):
            with self.subTest(change=change):
                path.write_text(json.dumps([change]))
                with self.assertRaisesRegex(ValueError, "misplaced"):
                    self.check_files()
        path.write_text(json.dumps([row]))
        stored = json.loads(self.file("00").read_bytes())
        stored[-1] = stored[0]
        self.file("00").write_text(json.dumps(stored))
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.check_files()

    def test_wrong_bucket_fails_even_if_the_collector_wrote_what_it_expected(self):
        self.parts["01"], self.parts["02"] = self.parts["02"], self.parts["01"]
        for key in ("01", "02"):
            self.file(key).write_text(json.dumps(sorted(self.parts[key])))
        with self.assertRaisesRegex(ValueError, "misplaced"):
            self.check_files()

    def test_missing_shard_licence_substitution_and_wrong_totals(self):
        for field in ("identifier_rows", "matched_rows", "unmatched_rows",
                      "blank_rows", "repeated_rows", "links", "licences"):
            with self.subTest(field=field):
                self.sources[0][field] += 1
                with self.assertRaisesRegex(ValueError, "Unreconciled"):
                    self.check_files()
                self.sources[0][field] -= 1
        licence_file = self.output / "licences.json"
        substituted = deepcopy(self.licences)
        substituted[0][2] = "Incorrect product"
        licence_file.write_text(json.dumps(substituted))
        with self.assertRaisesRegex(ValueError, "Saved licence"):
            self.check_files()
        licence_file.write_text(json.dumps(self.licences))
        self.file("ff").unlink()
        with self.assertRaisesRegex(ValueError, "file set"):
            self.check_files()

    def test_failed_refresh_preserves_previous_lookup(self):
        previous = (self.output / "status.json").read_bytes()
        with patch("collect.verify", side_effect=ValueError("Refused")):
            with self.assertRaisesRegex(ValueError, "Refused"):
                publish(None, self.licences, self.parts, self.sources, output=self.output)
        self.assertEqual((self.output / "status.json").read_bytes(), previous)
        self.check_files()

    def test_malformed_codes_are_not_counted_as_blank(self):
        with self.assertRaisesRegex(ValueError, "identifier type"):
            index_identifiers([identifier(0)], "active", {"1"}, self.parts)

    def test_unexpected_xml_rows_and_duplicate_fields_do_not_disappear(self):
        for row in (b"<RenamedRecord/>",
                    b"<DeviceIdentifier><device_identifier><value/></device_identifier></DeviceIdentifier>",
                    b"<DeviceIdentifier><device_id>1</device_id><device_id>2</device_id></DeviceIdentifier>"):
            with self.assertRaises(ValueError):
                list(identifiers_xml(b"<Entries>" + row + b"</Entries>"))
