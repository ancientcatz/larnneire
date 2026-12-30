import hashlib
import io
import struct
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import unity_report as report


class UnityReportTests(unittest.TestCase):
    def fixture(self, digest):
        buf = io.BytesIO()
        with ZipFile(buf, "w") as apk:
            apk.writestr("AndroidManifest.xml", b"")
            apk.writestr(report.DATA + "globalgamemanagers", b"fixture")
            apk.writestr(report.DATA + "Managed/Metadata/global-metadata.dat",
                         struct.pack("<II", 0xFAB11BAF, 31))
            apk.writestr(report.CONTENT + "content.zip", b"test")
            apk.writestr(report.CONTENT + "content.sha256", digest + "\r\n")
        return ZipFile(buf)

    @patch.object(report, "settings", return_value={})
    def test_content_and_metadata(self, settings):
        with self.fixture(hashlib.sha256(b"test").hexdigest()) as apk:
            data = report.android(apk)
        settings.assert_called_once_with(b"fixture")
        self.assertEqual(data["IL2CPPMetadataVersion"], 31)
        self.assertEqual(data["EmbeddedContent"]["Bytes"], 4)

    @patch.object(report, "settings", return_value={})
    def test_corrupt_content(self, _):
        with self.fixture("0" * 64) as apk:
            with self.assertRaisesRegex(ValueError, "mismatch"):
                report.android(apk)

    def test_read_limit(self):
        with self.assertRaises(ValueError):
            report.bounded(io.BytesIO(b"123"), 2)
