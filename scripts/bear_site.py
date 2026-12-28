"""Put the web installer and the firmware of the last build into one folder. See docs/bear.md

Usage: python3 scripts/bear_site.py [--add] <dummy server address> [output folder]

Each build is the firmware of one case. --add adds it to the page of the same commit.

The page is public, so this refuses firmware that contains the address of a real server.
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web-installer"
FACES = ROOT / "main/boards/waveshare/esp32-s3-cam"
CASES = {"CONFIG_USE_BEAR_FACES=y": "bear", "CONFIG_USE_CAT_FACES=y": "cat"}
# The page of the Wi-Fi setup on the board itself
ALLOWED_ADDRESSES = {b"192.168.4.1"}
PRIVATE_ADDRESS = re.compile(
    rb"https?://((?:10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)[0-9.]+|[A-Za-z0-9.-]+\.local\b)"
)


def check_firmware(data: bytes, dummy: str) -> None:
    if dummy.encode() not in data:
        raise ValueError(f"the firmware was not built with the dummy address {dummy}")
    if b"api.tenclass.net" in data:
        raise ValueError("the firmware contains api.tenclass.net")
    if set(PRIVATE_ADDRESS.findall(data)) - ALLOWED_ADDRESSES:
        raise ValueError("the firmware contains an address in a home network")


def nvs_partition(csv: str) -> dict:
    for line in csv.splitlines():
        fields = [field.strip() for field in line.split("#")[0].split(",")]
        if fields[0] == "nvs":
            return {"offset": int(fields[3], 0), "size": int(fields[4], 0)}
    raise ValueError("the partition table has no nvs partition with a fixed place")


def make_site(build: Path, sdkconfig: str, output: Path, dummy: str, commit: str,
              add: bool = False) -> dict:
    case = next((CASES[line] for line in sdkconfig.splitlines() if line in CASES), None)
    if not case:
        raise ValueError("the last build is not the firmware of the bear or the cat")
    args = json.loads((build / "flasher_args.json").read_text())
    files = {int(offset, 0): build / name for offset, name in args["flash_files"].items()}
    contents = {offset: path.read_bytes() for offset, path in sorted(files.items())}
    check_firmware(b"\0".join(contents.values()), dummy)
    table = re.search(r'^CONFIG_PARTITION_TABLE_FILENAME="(.+)"$', sdkconfig, re.M).group(1)
    nvs = nvs_partition((ROOT / table).read_text())

    description = json.loads((build / "project_description.json").read_text())
    site = {"version": description["project_version"], "commit": commit, "cases": {}}
    if add:
        site = json.loads((output / "firmware.json").read_text())
        if (site["version"], site["commit"]) != (description["project_version"], commit):
            raise ValueError(f"{output} has the firmware of another version")
    elif output.exists():
        if not (output / "firmware.json").is_file() and any(output.iterdir()):
            raise ValueError(f"{output} contains something else")
        shutil.rmtree(output)
    (output / "firmware").mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "style.css", "app.js", "nvs.js", "settings.js"):
        shutil.copy2(WEB / name, output)
    esptool = WEB / "node_modules/esptool-js"
    shutil.copy2(esptool / "bundle.js", output / "esptool.js")
    shutil.copy2(esptool / "LICENSE", output / "esptool.LICENSE.txt")
    shutil.copy2(ROOT / "LICENSE", output / "LICENSE.txt")
    (output / "faces" / case).mkdir(parents=True, exist_ok=True)
    for face in ("neutral", "thinking", "happy", "sad"):
        shutil.copy2(FACES / f"{case}-faces/{face}.gif", output / "faces" / case)

    parts = []
    for offset, data in contents.items():
        digest = hashlib.sha256(data).hexdigest()
        # The name changes with the content, so a browser never mixes two versions
        path = f"firmware/{files[offset].stem}-{digest[:12]}.bin"
        (output / path).write_bytes(data)
        parts.append({"path": path, "offset": offset, "size": len(data), "sha256": digest})
    site["cases"][case] = {
        "chip": {"esp32s3": "ESP32-S3"}[description["target"]],
        "flashSize": args["flash_settings"]["flash_size"],
        "nvs": nvs,
        "parts": parts,
    }
    (output / "firmware.json").write_text(json.dumps(site, indent=2) + "\n")
    return site


def main() -> None:
    args = [arg for arg in sys.argv[1:] if arg != "--add"]
    if len(args) not in (1, 2):
        sys.exit(__doc__)
    output = Path(args[1]) if len(args) == 2 else ROOT / "build/bear-site"
    commit = subprocess.run(
        ["git", "-c", f"safe.directory={ROOT}", "rev-parse", "--short", "HEAD"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.strip()
    try:
        make_site(ROOT / "build", (ROOT / "sdkconfig").read_text(), output, args[0], commit,
                  add="--add" in sys.argv)
    except (ValueError, OSError) as error:
        sys.exit(f"Error: {error}")
    print(f"The web installer is ready: {output}")


if __name__ == "__main__":
    main()
