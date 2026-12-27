// Creates the settings partition (NVS) of the board, in the format of ESP-IDF, version 2.
// Only text values in one namespace, which must fit in the first page of 4096 bytes.

const PAGE = 4096;
const ENTRY = 32;
const FIRST_ENTRY = 64; // after the page header and the entry states
const MAX_ENTRIES = 126;
const TYPE_U8 = 0x01;
const TYPE_STRING = 0x21;
const encoder = new TextEncoder();

export function crc32(bytes) {
  // The CRC-32 of ESP-IDF: starts at 0, not at 0xffffffff
  let crc = 0;
  for (const byte of bytes) {
    crc ^= byte;
    for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return ~crc >>> 0;
}

function makeEntry(namespaceIndex, type, span, key, data) {
  const keyBytes = encoder.encode(key);
  if (!keyBytes.length || keyBytes.length > 15) throw new Error(`Invalid key: ${key}`);
  const entry = new Uint8Array(ENTRY).fill(0xff);
  entry.set([namespaceIndex, type, span, 0xff]);
  entry.fill(0, 8, 24);
  entry.set(keyBytes, 8);
  entry.set(data, 24);
  const checked = new Uint8Array(28);
  checked.set(entry.subarray(0, 4));
  checked.set(entry.subarray(8), 4);
  new DataView(entry.buffer).setUint32(4, crc32(checked), true);
  return entry;
}

export function createNvs(size, namespace, values) {
  if (size < 3 * PAGE || size % PAGE) throw new Error(`Invalid partition size: ${size}`);
  const image = new Uint8Array(size).fill(0xff);
  const view = new DataView(image.buffer);
  view.setUint32(0, 0xfffffffe, true); // the page is in use
  view.setUint32(4, 0, true); // page number
  image[8] = 0xfe; // version 2
  view.setUint32(28, crc32(image.subarray(4, 28)), true);

  let used = 0;
  const add = (bytes, count) => {
    if (used + count > MAX_ENTRIES) throw new Error("The settings are too long");
    image.set(bytes, FIRST_ENTRY + used * ENTRY);
    // Two bits for each entry: 11 is empty, 10 is written
    for (const end = used + count; used < end; used++) image[32 + (used >> 2)] &= ~(1 << ((used & 3) * 2));
  };

  add(makeEntry(0, TYPE_U8, 1, namespace, [1]), 1);
  for (const [key, value] of Object.entries(values)) {
    const text = encoder.encode(value + "\0");
    const count = Math.ceil(text.length / ENTRY);
    const info = new Uint8Array(8).fill(0xff);
    new DataView(info.buffer).setUint16(0, text.length, true);
    new DataView(info.buffer).setUint32(4, crc32(text), true);
    add(makeEntry(1, TYPE_STRING, count + 1, key, info), 1);
    add(text, count);
  }
  return image;
}
