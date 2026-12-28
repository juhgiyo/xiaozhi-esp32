"""Play the bear and cat faces with the GIF decoder of the firmware, and pack them as the build does."""

import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOARD = ROOT / "main/boards/waveshare/esp32-s3-cam"
CASES = {"bear": "#fec600", "cat": "#ff9016"}   # the filament of each case
# The emotions that the server sends
EMOTIONS = set(
    "neutral happy laughing funny sad angry crying loving embarrassed surprised shocked thinking "
    "winking cool relaxed delicious kissy confident sleepy silly confused".split()
)
SPEC = importlib.util.spec_from_file_location(
    "build_default_assets", ROOT / "scripts/build_default_assets.py"
)
BUILD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD)

LVGL_H = r"""
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <limits.h>
#include <stdlib.h>
#define LV_USE_DRAW_SW_ASM 0
#define LV_DRAW_SW_ASM_HELIUM 1
#define LV_FS_MODE_RD 0
#define LV_FS_RES_OK 0
#define LV_FS_SEEK_SET 0
#define LV_FS_SEEK_CUR 1
typedef int lv_fs_res_t;
typedef struct { int unused; } lv_fs_file_t;
#define lv_malloc malloc
#define lv_realloc realloc
#define lv_free free
static inline int lv_fs_open(lv_fs_file_t* f, const char* n, int m) { return -1; }
static inline int lv_fs_close(lv_fs_file_t* f) { return -1; }
static inline int lv_fs_read(lv_fs_file_t* f, void* d, uint32_t n, uint32_t* r) { return -1; }
static inline int lv_fs_seek(lv_fs_file_t* f, uint32_t p, int m) { return -1; }
static inline int lv_fs_tell(lv_fs_file_t* f, uint32_t* p) { return -1; }
"""

# Prints: width height frames changed-frames duration-ms, and the color of the four corners if
# they are the same in every frame
DRIVER_C = r"""
#include "gifdec.h"
#include <stdio.h>
#include <string.h>
int main(int argc, char** argv) {
    FILE* f = fopen(argv[1], "rb");
    fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f);
    char* data = malloc(n);
    if (fread(data, 1, n, f) != (size_t)n) return 2;
    gd_GIF* g = gd_open_gif_data(data);
    if (!g) return 3;
    g->loop_count = 1;   /* the faces loop forever, so stop after one round */
    size_t size = g->width * g->height * 4;
    uint8_t* last = calloc(1, size);
    int frames = 0, changed = 0, ms = 0, corners = -1, r;
    while (frames < 1000 && (r = gd_get_frame(g)) == 1) {
        gd_render_frame(g, g->canvas);
        size_t at[4] = {0, (g->width - 1) * 4, size - g->width * 4, size - 4};
        for (int i = 0; i < 4; i++) {
            uint8_t* p = g->canvas + at[i];   /* B, G, R, A */
            int c = p[2] << 16 | p[1] << 8 | p[0];
            if (corners == -1) corners = c;
            if (corners != c || p[3] != 255) corners = -2;
        }
        if (frames && memcmp(last, g->canvas, size)) changed++;
        memcpy(last, g->canvas, size);
        ms += g->gce.delay * 10;
        frames++;
    }
    printf("%d %d %d %d %d %d\n", g->width, g->height, frames, changed, ms, corners);
    return 0;
}
"""


class BearFacesTest(unittest.TestCase):
    def test_one_face_for_each_emotion(self):
        for case in CASES:
            with self.subTest(case=case):
                self.assertEqual({p.stem for p in (BOARD / f"{case}-faces").glob("*.gif")}, EMOTIONS)

    def test_assets_index_has_faces_and_colors(self):
        for case, color in CASES.items():
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                folder = BUILD.get_emoji_collection_path(str(BOARD / f"{case}-faces"), "unused")
                faces = BUILD.process_emoji_collection(folder, directory)
                BUILD.generate_index_json(directory, None, None, faces, skin=BUILD.read_skin(folder))
                index = json.loads((Path(directory) / "index.json").read_text())
                self.assertEqual({f["name"] for f in index["emoji_collection"]}, EMOTIONS)
                self.assertEqual(index["skin"]["light"]["background_color"], color)
                self.assertEqual(index["skin"]["light"], index["skin"]["dark"])

    def test_missing_folder_fails(self):
        with self.assertRaises(ValueError):
            BUILD.get_emoji_collection_path(str(BOARD / "missing"), "unused")

    def test_firmware_decoder_plays_every_face(self):
        compiler = shlex.split(os.environ.get("CC", "cc"))
        if not compiler or not shutil.which(compiler[0]):
            self.skipTest("requires a host C compiler")
        source = ROOT / "main/display/lvgl_display/gif"
        with tempfile.TemporaryDirectory() as directory:
            build = Path(directory)
            (build / "lvgl.h").write_text(LVGL_H)
            (build / "esp_log.h").write_text("#define ESP_LOGW(...) ((void)0)\n")
            (build / "driver.c").write_text(DRIVER_C)
            result = subprocess.run(
                compiler + ["-std=c11", "-O1", "-DLV_GIF_CACHE_DECODE_DATA=0", f"-I{build}",
                            f"-I{source}", str(build / "driver.c"), str(source / "gifdec.c"),
                            "-o", str(build / "play")],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            for face in sorted(BOARD.glob("*-faces/*.gif")):
                case = face.parent.name.removesuffix("-faces")
                with self.subTest(case=case, face=face.stem):
                    result = subprocess.run([str(build / "play"), str(face)],
                                            capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    width, height, frames, changed, ms, corners = map(int, result.stdout.split())
                    self.assertEqual((width, height), (240, 220))
                    self.assertLess(frames, 1000, "the decoder did not reach the end")
                    self.assertGreater(changed, 3, "the face does not move")
                    self.assertEqual(ms, 4800 if face.stem in ("neutral", "sleepy") else 2400)
                    self.assertEqual(f"#{corners:06x}", CASES[case], "corners differ from the screen")


if __name__ == "__main__":
    unittest.main()
