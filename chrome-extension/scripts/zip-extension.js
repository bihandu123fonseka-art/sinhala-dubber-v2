/**
 * zip-extension.js
 * Creates a loadable Chrome extension .zip from the extension source.
 * Dependency-free: implements a minimal ZIP writer (deflate) using Node's zlib.
 *
 * Usage: node scripts/zip-extension.js
 * Output: dist/sinhala-dubber-v2.zip
 */

const fs = require('fs');
const path = require('path');
const zlib = require('zlib');

const ROOT = path.resolve(__dirname, '..');
const OUT_DIR = path.join(ROOT, 'dist');
const OUT_FILE = path.join(OUT_DIR, 'sinhala-dubber-v2.zip');

const INCLUDE = ['manifest.json', 'src', 'assets'];
const EXCLUDE = [
  /node_modules/,
  /\.test\.js$/,
  /\.map$/,
  /__snapshots__/,
];

// --- CRC32 (standard table) ---
const CRC_TABLE = (() => {
  const table = new Int32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    table[n] = c;
  }
  return table;
})();

function crc32(buf) {
  let crc = -1;
  for (let i = 0; i < buf.length; i++) {
    crc = (crc >>> 8) ^ CRC_TABLE[(crc ^ buf[i]) & 0xff];
  }
  return (crc ^ -1) >>> 0;
}

function collectFiles(dir, base, out) {
  const entries = fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) =>
    a.name.localeCompare(b.name)
  );
  for (const entry of entries) {
    const abs = path.join(dir, entry.name);
    const rel = path.join(base, entry.name).replace(/\\/g, '/');
    if (EXCLUDE.some((re) => re.test(rel))) continue;
    if (entry.isDirectory()) {
      collectFiles(abs, rel, out);
    } else {
      out.push(rel);
    }
  }
}

function makeZipFile(fileList, rootDir) {
  const chunks = [];
  const central = [];
  let offset = 0;

  for (const rel of fileList) {
    const data = fs.readFileSync(path.join(rootDir, rel));
    const compressed = zlib.deflateRawSync(data);
    const crc = crc32(data);
    const nameBuf = Buffer.from(rel, 'utf8');

    // Local file header
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0); // signature
    local.writeUInt16LE(20, 4); // version needed
    local.writeUInt16LE(0x0800, 6); // flags: UTF-8 names
    local.writeUInt16LE(8, 8); // method: deflate
    local.writeUInt16LE(0, 10); // mod time
    local.writeUInt16LE(0, 12); // mod date
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(compressed.length, 18);
    local.writeUInt32LE(data.length, 22);
    local.writeUInt16LE(nameBuf.length, 26);
    local.writeUInt16LE(0, 28); // extra field length

    chunks.push(local, nameBuf, compressed);

    // Central directory header
    const cen = Buffer.alloc(46);
    cen.writeUInt32LE(0x02014b50, 0); // signature
    cen.writeUInt16LE(20, 4); // version made by
    cen.writeUInt16LE(20, 6); // version needed
    cen.writeUInt16LE(0x0800, 8); // flags
    cen.writeUInt16LE(8, 10); // method
    cen.writeUInt16LE(0, 12); // mod time
    cen.writeUInt16LE(0, 14); // mod date
    cen.writeUInt32LE(crc, 16);
    cen.writeUInt32LE(compressed.length, 20);
    cen.writeUInt32LE(data.length, 24);
    cen.writeUInt16LE(nameBuf.length, 28); // file name length
    cen.writeUInt16LE(0, 30); // extra field length
    cen.writeUInt16LE(0, 32); // file comment length
    cen.writeUInt16LE(0, 34); // disk number start
    cen.writeUInt16LE(0, 36); // internal attributes
    cen.writeUInt32LE(0, 38); // external attributes
    cen.writeUInt32LE(offset, 42); // local header offset

    central.push(Buffer.concat([cen, nameBuf]));
    offset += local.length + nameBuf.length + compressed.length;
  }

  const centralBuffer = Buffer.concat(central);

  // End of central directory
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0); // signature
  eocd.writeUInt16LE(fileList.length, 8); // entries this disk
  eocd.writeUInt16LE(fileList.length, 10); // total entries
  eocd.writeUInt32LE(centralBuffer.length, 12);
  eocd.writeUInt32LE(offset, 16);

  return Buffer.concat([...chunks, centralBuffer, eocd]);
}

function main() {
  const files = [];
  for (const name of INCLUDE) {
    const abs = path.join(ROOT, name);
    if (!fs.existsSync(abs)) {
      console.warn(`Skipping missing path: ${name}`);
      continue;
    }
    if (fs.statSync(abs).isDirectory()) {
      collectFiles(abs, name, files);
    } else {
      files.push(name);
    }
  }

  if (files.length === 0) {
    console.error('No files found to zip.');
    process.exit(1);
  }

  fs.mkdirSync(OUT_DIR, { recursive: true });
  const zipBuffer = makeZipFile(files, ROOT);
  fs.writeFileSync(OUT_FILE, zipBuffer);

  const sizeKb = (zipBuffer.length / 1024).toFixed(1);
  console.log(`Created ${OUT_FILE}`);
  console.log(`  ${files.length} files, ${sizeKb} KB`);
  for (const f of files) {
    console.log(`  - ${f}`);
  }
}

main();