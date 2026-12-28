import { ESPLoader, Transport } from "./esptool.js";
import { createNvs } from "./nvs.js";
import { readSettings } from "./settings.js";

const $ = (id) => document.getElementById(id);
const chosenCase = () => document.querySelector("[name=case]:checked").value;
const face = (name) => { $("face").src = `faces/${chosenCase()}/${name}.gif`; };
const LOG_LIMIT = 100000;
let monitorPort = null;
let monitorReader = null;
let busy = false;

function log(text) {
  const pre = $("log");
  const atEnd = pre.scrollHeight - pre.scrollTop - pre.clientHeight < 40;
  pre.textContent = (pre.textContent + text).slice(-LOG_LIMIT);
  if (atEnd) pre.scrollTop = pre.scrollHeight;
}

function show(message, { error = false, percent } = {}) {
  $("status").hidden = false;
  $("status").classList.toggle("error", error);
  $("message").textContent = message;
  $("progress").hidden = percent === undefined;
  if (percent === null) $("progress").removeAttribute("value"); // no known duration
  else if (percent !== undefined) $("progress").value = percent;
}

function setBusy(value) {
  busy = value;
  for (const element of document.querySelectorAll("#form input, #start, #monitor")) element.disabled = value;
  if (!value) updateMode();
}

const isUpdate = () => document.querySelector("[name=mode]:checked").value === "update";

function updateMode() {
  $("settings").hidden = isUpdate();
  $("start").textContent = isUpdate() ? "Connect and update" : "Connect and install";
}

function updateCase() {
  document.documentElement.dataset.case = chosenCase();
  $("title").textContent = `Install the ${chosenCase()}`;
  face("neutral");
}

async function sha256(data) {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  return Array.from(digest, (b) => b.toString(16).padStart(2, "0")).join("");
}

async function download(firmware) {
  return Promise.all(firmware.parts.map(async (part) => {
    const response = await fetch(part.path);
    if (!response.ok) throw new Error("The firmware could not be downloaded. Load the page again");
    const data = new Uint8Array(await response.arrayBuffer());
    if (await sha256(data) !== part.sha256) throw new Error("The downloaded firmware is damaged. Load the page again");
    return { data, address: part.offset };
  }));
}

async function flash(port, firmware, settings) {
  const transport = new Transport(port, false);
  try {
    show("Downloading the firmware", { percent: null });
    const fileArray = await download(firmware);
    if (settings) fileArray.push({ data: createNvs(firmware.nvs.size, "wifi", settings), address: firmware.nvs.offset });

    show("Connecting to the board", { percent: null });
    const loader = new ESPLoader({
      transport, baudrate: 460800, romBaudrate: 115200,
      terminal: { clean() {}, write: (text) => log(text), writeLine: (text) => log(text + "\n") },
    });
    await loader.main();
    // Before anything is changed
    if (loader.chip.CHIP_NAME !== firmware.chip) throw new Error(`This is a different board (${loader.chip.CHIP_NAME}). The toy needs an ${firmware.chip}`);
    const flashSize = await loader.detectFlashSize();
    if (flashSize !== firmware.flashSize) throw new Error(`This is a different board, with ${flashSize ?? "unknown"} flash memory. The toy needs ${firmware.flashSize}`);

    if (settings) {
      show("Erasing the board. This can take a minute", { percent: null });
      await loader.eraseFlash();
    }
    const total = fileArray.reduce((sum, file) => sum + file.data.length, 0);
    await loader.writeFlash({
      fileArray, flashMode: "keep", flashFreq: "keep", flashSize: "keep", eraseAll: false, compress: true,
      reportProgress(index, written, size) {
        const before = fileArray.slice(0, index).reduce((sum, file) => sum + file.data.length, 0);
        const percent = Math.min(100, (before + fileArray[index].data.length * written / size) / total * 100);
        show(`Writing the firmware: ${Math.floor(percent)}%. Do not disconnect the board`, { percent });
      },
    });
    await loader.after("hard_reset");
  } finally {
    await transport.disconnect().catch(() => {});
  }
}

async function openMonitor(port) {
  // After a restart, the USB connection of the board disappears for a moment
  for (let attempt = 0; ; attempt++) {
    try {
      await port.open({ baudRate: 115200 });
      break;
    } catch (error) {
      if (attempt >= 20) throw error;
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }
  monitorPort = port;
  $("monitor").textContent = "Stop the log";
  readMonitor(port);
}

async function readMonitor(port) {
  const decoder = new TextDecoder();
  try {
    while (monitorPort === port && port.readable) {
      monitorReader = port.readable.getReader();
      try {
        for (;;) {
          const { value, done } = await monitorReader.read();
          if (done) break;
          // Without the color codes
          log(decoder.decode(value, { stream: true }).replace(/\x1b\[[0-9;]*m/g, ""));
        }
      } finally {
        monitorReader.releaseLock();
      }
    }
  } catch (error) {
    log(`\nThe log stopped: ${error.message}\n`);
  }
  if (monitorPort === port) {
    monitorPort = null;
    $("monitor").textContent = "Show the log of the board";
  }
  await port.close().catch(() => {});
}

async function closeMonitor() {
  const port = monitorPort;
  if (!port) return;
  monitorPort = null;
  $("monitor").textContent = "Show the log of the board";
  await monitorReader?.cancel().catch(() => {});
  for (let i = 0; i < 20 && port.readable; i++) await new Promise((resolve) => setTimeout(resolve, 50));
}

const wasCancelled = (error) => error.name === "NotFoundError";

async function start(event) {
  event.preventDefault();
  if (busy) return;
  const update = isUpdate();
  const animal = chosenCase();
  let settings = null;
  try {
    if (!update) settings = readSettings({ server: $("server").value, ssid: $("ssid").value, password: $("password").value });
  } catch (error) {
    show(error.message, { error: true });
    return;
  }
  setBusy(true);
  try {
    const port = await navigator.serial.requestPort();
    await closeMonitor();
    face("thinking");
    await flash(port, (await firmwareInfo).cases[animal], settings);
    face("happy");
    show(update ? `Updated. The ${animal} restarts now.`
      : settings.ssid ? `Installed. The ${animal} restarts and joins your Wi-Fi. The first time, it shows a 6-digit code for the console of your server.`
        : `Installed. The ${animal} restarts and opens a Wi-Fi network whose name starts with Xiaozhi. Join it with your phone to set up the Wi-Fi.`);
    $("password").value = "";
    await openMonitor(port).catch(() => log("\nThe log is not available. Press RESET on the board and open it again.\n"));
  } catch (error) {
    if (wasCancelled(error)) {
      show("No board was chosen.");
    } else {
      console.error(error);
      face("sad");
      show(`${error.message}. If the connection failed, hold BOOT, briefly press RESET, release BOOT, and try again.`, { error: true });
    }
  } finally {
    setBusy(false);
  }
}

async function toggleMonitor() {
  if (monitorPort) return closeMonitor();
  try {
    await openMonitor(await navigator.serial.requestPort());
  } catch (error) {
    if (!wasCancelled(error)) show(`The log could not be opened: ${error.message}`, { error: true });
  }
}

const firmwareInfo = fetch("firmware.json").then((response) => {
  if (!response.ok) throw new Error("The firmware is missing on this page");
  return response.json();
});
firmwareInfo.then(
  (firmware) => { $("version").textContent = `Version ${firmware.version} (${firmware.commit})`; },
  (error) => { $("start").disabled = true; show(error.message, { error: true }); },
);

if ("serial" in navigator) {
  $("form").addEventListener("submit", start);
  $("monitor").addEventListener("click", toggleMonitor);
  for (const input of document.querySelectorAll("[name=mode]")) input.addEventListener("change", updateMode);
  for (const input of document.querySelectorAll("[name=case]")) input.addEventListener("change", updateCase);
  updateCase(); // the browser may have kept an earlier choice
  updateMode();
  window.addEventListener("beforeunload", (event) => { if (busy) event.preventDefault(); });
} else {
  $("unsupported").hidden = false;
  $("form").hidden = true;
  $("details").hidden = true;
}
