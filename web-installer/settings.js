// Checks the typed values with the same limits as the firmware, and returns the settings to write

const bytes = (text) => new TextEncoder().encode(text).length;

export function readSettings({ server, ssid, password }) {
  const url = server.trim();
  // Same rules as Ota::IsValidUrl in main/ota.cc
  let parsed;
  try {
    parsed = new URL(url);
  } catch {
    parsed = null;
  }
  if (!parsed || !/^https?:\/\/[^/]/i.test(url) || !/^[\x21-\x7e]+$/.test(url) || url.includes("\\") ||
      /%(?![0-9a-f]{2})/i.test(url) || parsed.port === "0") {
    throw new Error("Enter the full server address, such as http://192.168.1.20:8002/xiaozhi/ota/");
  }
  if (url.length > 255) throw new Error("The server address is too long");
  if (["localhost", "127.0.0.1", "[::1]"].includes(parsed.hostname)) {
    throw new Error("The bear cannot reach this address. Use the address of the server in your home network");
  }
  const settings = { ota_url: url };
  if (!ssid && password) throw new Error("Enter the Wi-Fi name, or remove the password");
  if (ssid) {
    if (bytes(ssid) > 32) throw new Error("The Wi-Fi name is too long");
    if (password && !/^[0-9a-f]{64}$/i.test(password) && (bytes(password) < 8 || bytes(password) > 63)) {
      throw new Error("A Wi-Fi password has 8 to 63 characters");
    }
    settings.ssid = ssid;
    settings.password = password;
  }
  return settings;
}
