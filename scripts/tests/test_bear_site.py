import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("bear_site", ROOT / "scripts/bear_site.py")
SITE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SITE)
DUMMY = "http://bear.invalid/xiaozhi/ota/"


class BearSiteTest(unittest.TestCase):
    def test_real_server_addresses_are_refused(self):
        ok = DUMMY.encode() + b"\0http://192.168.4.1\0https://api.tavily.com\0"
        SITE.check_firmware(ok, DUMMY)
        for bad in (b"", ok + b"https://api.tenclass.net/x", ok + b"http://192.168.1.20:8002/",
                    ok + b"http://10.0.0.5/", ok + b"https://172.20.1.1/", ok + b"http://server.local/"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                SITE.check_firmware(bad, DUMMY)

    def test_dummy_address_of_the_script_leads_nowhere(self):
        self.assertIn(f"DUMMY_OTA={DUMMY}\n", (ROOT / "scripts/bear.sh").read_text())

    def test_nvs_partition(self):
        table = (ROOT / "partitions/v2/16m.csv").read_text()
        self.assertEqual(SITE.nvs_partition(table), {"offset": 0x9000, "size": 0x4000})

    def test_site(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            web, build, output = base / "web", base / "build", base / "site"
            (web / "node_modules/esptool-js").mkdir(parents=True)
            for name in ("index.html", "style.css", "app.js", "nvs.js", "settings.js",
                         "node_modules/esptool-js/bundle.js", "node_modules/esptool-js/LICENSE"):
                (web / name).write_text(name)
            build.mkdir()
            (build / "app.bin").write_bytes(DUMMY.encode())
            (build / "boot.bin").write_bytes(b"boot")
            (build / "flasher_args.json").write_text(json.dumps({
                "flash_files": {"0x20000": "app.bin", "0x0": "boot.bin"},
                "flash_settings": {"flash_size": "16MB"}}))
            (build / "project_description.json").write_text(
                json.dumps({"project_version": "2.6.1", "target": "esp32s3"}))
            config = 'CONFIG_USE_BEAR_FACES=y\nCONFIG_PARTITION_TABLE_FILENAME="partitions/v2/16m.csv"\n'
            with mock.patch.object(SITE, "WEB", web):
                SITE.make_site(build, config, output, DUMMY, "abc")
                bear = SITE.make_site(build, config, output, DUMMY, "abc")  # replaces its own output
                self.assertEqual(list(bear["cases"]), ["bear"])
                (build / "app.bin").write_bytes(b"cat" + DUMMY.encode())
                cat = config.replace("BEAR", "CAT")
                info = SITE.make_site(build, cat, output, DUMMY, "abc", add=True)
                with self.assertRaises(ValueError):
                    SITE.make_site(build, cat, output, DUMMY, "def", add=True)
                with self.assertRaises(ValueError):
                    SITE.make_site(build, "", output, DUMMY, "abc")
                with self.assertRaises(ValueError):
                    SITE.make_site(build, config, web, DUMMY, "abc")
            self.assertTrue((web / "index.html").exists())
            self.assertEqual(info, json.loads((output / "firmware.json").read_text()))
            self.assertEqual(info["cases"]["bear"], bear["cases"]["bear"])
            for case, app in (("bear", DUMMY.encode()), ("cat", b"cat" + DUMMY.encode())):
                toy = info["cases"][case]
                self.assertEqual([part["offset"] for part in toy["parts"]], [0, 0x20000])
                self.assertEqual((toy["chip"], toy["flashSize"]), ("ESP32-S3", "16MB"))
                self.assertEqual([(output / part["path"]).read_bytes() for part in toy["parts"]],
                                 [b"boot", app])
                self.assertEqual((output / f"faces/{case}/happy.gif").read_bytes(),
                                 (SITE.FACES / f"{case}-faces/happy.gif").read_bytes())


if __name__ == "__main__":
    unittest.main()
