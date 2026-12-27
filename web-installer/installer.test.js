import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { crc32, createNvs } from "./nvs.js";
import { readSettings } from "./settings.js";

const server = "http://192.168.1.20:8002/xiaozhi/ota/";

test("the settings are the same as from the tool of Espressif", (t) => {
  const python = process.env.IDF_PYTHON ?? "python3";
  try {
    execFileSync(python, ["-c", "import esp_idf_nvs_partition_gen"], { stdio: "ignore" });
  } catch {
    if (process.env.IDF_PYTHON) throw new Error("IDF_PYTHON does not have esp_idf_nvs_partition_gen");
    return t.skip("needs the Python of ESP-IDF");
  }
  const directory = mkdtempSync(join(tmpdir(), "nvs-"));
  try {
    const cases = [
      { ota_url: server },
      { ota_url: server, ssid: "Home", password: "" },
      { ota_url: server, ssid: 'Café "1", 2', password: "p,a\"s's w0rd" },
      { ota_url: "http://a/" + "x".repeat(246), ssid: "s".repeat(32), password: "f".repeat(64) },
      { ota_url: "http://a/" + "x".repeat(22) }, // exactly one entry with the final zero
    ];
    for (const values of cases) {
      const quote = (value) => `"${value.replaceAll('"', '""')}"`;
      const rows = Object.entries(values).map(([key, value]) => `${key},data,string,${quote(value)}`);
      writeFileSync(join(directory, "in.csv"), ["key,type,encoding,value", "wifi,namespace,,", ...rows, ""].join("\n"));
      execFileSync(python, ["-m", "esp_idf_nvs_partition_gen", "generate", join(directory, "in.csv"), join(directory, "out.bin"), "0x4000"]);
      const expected = readFileSync(join(directory, "out.bin"));
      assert.ok(expected.equals(Buffer.from(createNvs(0x4000, "wifi", values))), JSON.stringify(values));
    }
  } finally {
    rmSync(directory, { recursive: true });
  }
});

test("settings that do not fit are refused", () => {
  assert.throws(() => createNvs(0x4000, "wifi", { a: "x".repeat(4000) }), /too long/);
  assert.throws(() => createNvs(0x4000, "wifi", { "a-key-that-is-too-long": "" }), /Invalid key/);
  assert.equal(typeof crc32(new Uint8Array([1])), "number");
});

test("valid values are accepted", () => {
  assert.deepEqual(readSettings({ server: ` ${server} `, ssid: "", password: "" }), { ota_url: server });
  assert.deepEqual(readSettings({ server, ssid: "Home", password: "" }), { ota_url: server, ssid: "Home", password: "" });
  assert.deepEqual(readSettings({ server, ssid: " Home ", password: "12345678" }), { ota_url: server, ssid: " Home ", password: "12345678" });
});

test("invalid values are refused", () => {
  for (const bad of ["", "192.168.1.20/ota/", "ftp://a/", "http://", "http:///a", "http://a b/", "http://a/%zz", "http://a\\b/",
    "http://bär/", "http://a:0/", "http://localhost:8002/", "http://127.0.0.1/", "http://a/" + "x".repeat(247)]) {
    assert.throws(() => readSettings({ server: bad, ssid: "", password: "" }), Error, bad);
  }
  assert.throws(() => readSettings({ server, ssid: "", password: "12345678" }), /name/);
  assert.throws(() => readSettings({ server, ssid: "ü".repeat(17), password: "" }), /too long/);
  assert.throws(() => readSettings({ server, ssid: "Home", password: "short" }), /8 to 63/);
  assert.throws(() => readSettings({ server, ssid: "Home", password: "g".repeat(64) }), /8 to 63/);
});
