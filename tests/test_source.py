import sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import unittest
from collect import identifiers_xml, normalize


class TestIdentifier(unittest.TestCase):
    def test_xml(self):
        r = list(
            identifiers_xml(
                b'<Entries xmlns="urn:example"><DeviceIdentifier><device_identifier>a-1</device_identifier></DeviceIdentifier></Entries>'
            )
        )
        self.assertEqual(normalize(r[0]["device_identifier"]), "A-1")
