#!/usr/bin/env bash
# Builds the firmware for the bear with the address of your own server, and installs it over USB.
# See docs/bear.md
#
# Usage:
#   ./scripts/bear.sh build http://192.168.1.20:8002/xiaozhi/ota/
#   ./scripts/bear.sh install [port]
#
# IDF_PATH is the folder of ESP-IDF (default ~/esp/esp-idf)

set -euo pipefail

BOARD=waveshare/esp32-s3-cam
VARIANT=esp32-s3-cam-1.83-bear
WAKE_WORD=wn10_en_heybuddy
WAKE_WORD_NAME="Hey, Buddy"
IMAGE=build/merged-binary.bin
IDF_PATH="${IDF_PATH:-$HOME/esp/esp-idf}"

cd "$(dirname "${BASH_SOURCE[0]}")/.."

step() { printf '\n==> %s\n' "$*"; }
fail() { printf '\nError: %s\n' "$*" >&2; exit 1; }

load_idf() {
    [ -f "$IDF_PATH/export.sh" ] || fail "ESP-IDF is not in $IDF_PATH. See docs/bear.md"
    export IDF_PATH
    # shellcheck disable=SC1091
    . "$IDF_PATH/export.sh" >/dev/null || fail "ESP-IDF could not be loaded. Run $IDF_PATH/install.sh esp32s3"
}

build() {
    local ota="${1:-}"
    [ -n "$ota" ] || fail "Give the OTA address of your server, such as http://192.168.1.20:8002/xiaozhi/ota/"
    curl -fs -m 5 "$ota" >/dev/null || echo "Warning: $ota does not answer now. The device needs it when it starts."
    load_idf

    step "Building $VARIANT"
    rm -f "$IMAGE"
    python scripts/build.py "$BOARD" --name "$VARIANT" --language en-US --ota-url "$ota" \
        --wake-word "$WAKE_WORD" --wake-word-display-name "$WAKE_WORD_NAME"

    step "Checking the firmware"
    [ -f "$IMAGE" ] || fail "The build did not create $IMAGE"
    grep -aqF "$ota" "$IMAGE" || fail "The firmware does not contain the address $ota"
    if grep -aqF "api.tenclass.net" "$IMAGE"; then
        fail "The firmware still contains api.tenclass.net"
    fi
    printf '\nThe firmware is ready: %s\nConnect the board and run: ./scripts/bear.sh install\n' "$IMAGE"
}

install() {
    [ -f "$IMAGE" ] || fail "Build the firmware first"
    load_idf
    step "Installing the firmware. This replaces everything on the board"
    python -m esptool --chip esp32s3 ${1:+--port "$1"} write-flash 0x0 "$IMAGE"
}

case "${1:-}" in
    build) build "${2:-}" ;;
    install) install "${2:-}" ;;
    *) fail "Usage: ./scripts/bear.sh build <OTA address> | install [port]" ;;
esac
