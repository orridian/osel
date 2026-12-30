/*
 * "Compare two result files" (docs/compare-files.md).
 *
 * Reads promptfoo results JSON, or CSV / JSON Lines files of scores, with the same identity and
 * refusal rules as src/osel/importers/promptfoo.py, src/osel/importers/scores.py and
 * src/osel/compare.py. tests/test_docs_compare_files.py compares the two through Node. It is never
 * meant to accept a file that osel refuses. The statistics and the result table come from
 * paired-calculator.js. Everything runs in the browser: no dependencies and no network requests,
 * nothing is stored, and file content is only ever written to the page with textContent.
 */
(function () {
  "use strict";

  const MAX_BYTES = 50 * 1024 * 1024;
  const MAX_ITEMS = 1000000;
  const MAX_DEPTH = 500;
  const MAX_LISTED = 50;
  const MAX_COLUMNS = 500; // real evaluations have far fewer; 200,000 froze the tab

  class InputError extends Error {
    constructor(message) {
      super(message);
      this.name = "InputError";
    }
  }

  // ---- Text ------------------------------------------------------------------------------------

  // Python's str.isspace set, which differs a little from String.prototype.trim.
  const SPACE = "[\\t-\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]";
  const ONE_SPACE = new RegExp("^" + SPACE + "$");
  // A loop, not /\s+$/, which some engines run in quadratic time on a long run of spaces.
  function strip(s) {
    let from = 0;
    let to = s.length;
    while (from < to && ONE_SPACE.test(s[from])) from++;
    while (to > from && ONE_SPACE.test(s[to - 1])) to--;
    return s.slice(from, to);
  }

  // For showing text from a file. Paragraph breaks and hidden direction characters are replaced: they
  // could reorder the words around the text, even from inside a <bdi>.
  const HIDDEN = /[\u001c-\u001e\u0085\u2028\u2029\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/g;
  const cut = (s, max) => (s.length > max ? s.slice(0, max) + "…" : s).replace(HIDDEN, "\ufffd");
  const quoted = (s) => "“" + cut(String(s), 60) + "”";
  const plural = (n, word) => n.toLocaleString("en-US") + " " + word + (n === 1 ? "" : "s");

  // Order by code point, as Python sorts strings.
  function byCodePoint(x, y) {
    const n = Math.min(x.length, y.length);
    for (let i = 0; i < n; ) {
      const a = x.codePointAt(i);
      const b = y.codePointAt(i);
      if (a !== b) return a - b;
      i += a > 0xffff ? 2 : 1;
    }
    return x.length - y.length;
  }

  const LONE_SURROGATE = /[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/;
  function checkUnicode(s) {
    if (LONE_SURROGATE.test(s)) {
      throw new InputError("The file contains an unpaired surrogate, which is not valid Unicode.");
    }
    return s;
  }

  function decode(bytes) {
    if (bytes.length > MAX_BYTES) {
      throw new InputError("This file is larger than 50 MB, the limit of this page. Use osel on your computer.");
    }
    if (bytes[0] === 0x1f && bytes[1] === 0x8b) {
      throw new InputError("This is a gzip file. Decompress it first, or use osel, which reads gzip scores files.");
    }
    try {
      return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes);
    } catch (e) {
      throw new InputError("This file is not UTF-8 text. Save it as UTF-8 and try again.");
    }
  }

  // ---- JSON ------------------------------------------------------------------------------------
  // A parser of our own, for three things JSON.parse cannot do: keep how a number was written
  // (Python tells 1 from 1.0 and keeps large integers exact), report repeated keys, and accept
  // NaN and Infinity as Python does. Objects are Maps, so a key such as __proto__ is only a key.

  class Num {
    constructor(raw) {
      this.raw = raw;
      this.isInt = /^-?[0-9]+$/.test(raw);
      this.value = Number(raw);
    }
  }

  const isObject = (v) => v instanceof Map;
  const get = (v, key) => (isObject(v) ? v.get(key) : undefined);
  const NUMBER_AT = /-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/y;
  const STRING_STOP = /["\\\u0000-\u001f]/g;
  const WORDS_AT = [["true", true], ["false", false], ["null", null], ["NaN", new Num("NaN")],
    ["Infinity", new Num("Infinity")], ["-Infinity", new Num("-Infinity")]];
  const ESCAPES = { '"': '"', "\\": "\\", "/": "/", b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" };

  class JsonError extends Error {}

  function parseJson(text) {
    let i = 0;
    const repeated = new WeakMap(); // object -> keys written more than once
    const fail = function (message) {
      throw new JsonError(message + " at character " + (i + 1));
    };
    const space = function () {
      while (i < text.length && (text[i] === " " || text[i] === "\n" || text[i] === "\r" || text[i] === "\t")) i++;
    };
    const string = function () {
      let out = "";
      i++;
      for (;;) {
        STRING_STOP.lastIndex = i;
        const m = STRING_STOP.exec(text);
        if (!m) fail("unterminated string");
        out += text.slice(i, m.index);
        i = m.index;
        if (m[0] === '"') {
          i++;
          return out;
        }
        if (m[0] !== "\\") fail("control character in a string");
        const c = text[i + 1];
        if (c === "u") {
          const hex = text.slice(i + 2, i + 6);
          if (!/^[0-9a-fA-F]{4}$/.test(hex)) fail("bad \\u escape");
          out += String.fromCharCode(parseInt(hex, 16));
          i += 6;
        } else {
          if (!Object.prototype.hasOwnProperty.call(ESCAPES, c)) fail("bad escape");
          out += ESCAPES[c];
          i += 2;
        }
      }
    };
    const value = function (depth) {
      if (depth > MAX_DEPTH) throw new InputError("The JSON in this file is nested too deeply.");
      space();
      const c = text[i];
      if (c === '"') return string();
      if (c === "{" || c === "[") {
        const object = c === "{";
        const close = object ? "}" : "]";
        const out = object ? new Map() : [];
        i++;
        space();
        if (text[i] === close) {
          i++;
          return out;
        }
        for (;;) {
          if (object) {
            space();
            if (text[i] !== '"') fail("expected a key");
            const key = string();
            space();
            if (text[i] !== ":") fail("expected “:”");
            i++;
            if (out.has(key)) {
              if (!repeated.has(out)) repeated.set(out, new Set());
              repeated.get(out).add(key);
            }
            out.set(key, value(depth + 1));
          } else {
            out.push(value(depth + 1));
          }
          space();
          if (text[i] === ",") i++;
          else if (text[i] === close) {
            i++;
            return out;
          } else fail("expected “,” or “" + close + "”");
        }
      }
      NUMBER_AT.lastIndex = i;
      const m = NUMBER_AT.exec(text);
      if (m) {
        i += m[0].length;
        const n = new Num(m[0]);
        if (n.isInt && m[0].length > 4300) fail("number with too many digits");
        return n;
      }
      for (const [word, result] of WORDS_AT) {
        if (text.startsWith(word, i)) {
          i += word.length;
          return result;
        }
      }
      return fail("unexpected content");
    };
    const data = value(0);
    space();
    if (i < text.length) fail("extra data");
    return { data: data, repeated: repeated };
  }

  function tryJson(text) {
    try {
      return parseJson(text);
    } catch (e) {
      if (e instanceof JsonError) return { error: e.message };
      throw e;
    }
  }

  // ---- promptfoo identity ------------------------------------------------------------------------
  // The ID is "<testIdx>-<first 12 hex digits of SHA-256 of the vars as Python canonical JSON>".

  // A number as Python's json.dumps writes it.
  function pythonNumber(n) {
    if (n.isInt) return BigInt(n.raw).toString();
    const x = n.value;
    if (!Number.isFinite(x)) return Number.isNaN(x) ? "NaN" : x > 0 ? "Infinity" : "-Infinity";
    const sign = x < 0 || Object.is(x, -0) ? "-" : "";
    const [mantissa, power] = Math.abs(x).toExponential().split("e");
    const digits = mantissa.replace(".", "");
    const exp = Number(power);
    if (x !== 0 && (exp < -4 || exp >= 16)) {
      const rest = digits.length > 1 ? "." + digits.slice(1) : "";
      return sign + digits[0] + rest + "e" + (exp < 0 ? "-" : "+") + String(Math.abs(exp)).padStart(2, "0");
    }
    if (exp < 0) return sign + "0." + "0".repeat(-exp - 1) + digits;
    if (digits.length <= exp + 1) return sign + digits + "0".repeat(exp + 1 - digits.length) + ".0";
    return sign + digits.slice(0, exp + 1) + "." + digits.slice(exp + 1);
  }

  function canonical(v) {
    if (v instanceof Num) return pythonNumber(v);
    if (typeof v === "string") return JSON.stringify(checkUnicode(v));
    if (Array.isArray(v)) return "[" + v.map(canonical).join(",") + "]";
    if (isObject(v)) {
      const keys = Array.from(v.keys()).sort(byCodePoint);
      return "{" + keys.map((k) => canonical(k) + ":" + canonical(v.get(k))).join(",") + "}";
    }
    return JSON.stringify(v);
  }

  const PRIMES = (function () {
    const out = [];
    for (let n = 2; out.length < 64; n++) if (out.every((p) => n % p)) out.push(n);
    return out;
  })();
  const fraction = (x) => ((x - Math.floor(x)) * 4294967296) >>> 0;
  const K = PRIMES.map((p) => fraction(Math.cbrt(p)));
  const H0 = PRIMES.slice(0, 8).map((p) => fraction(Math.sqrt(p)));

  // SHA-256 as hex. crypto.subtle is asynchronous and missing on pages not served over TLS.
  function sha256(text) {
    const input = utf8(text);
    const length = (((input.length + 8) >> 6) + 1) << 6;
    const data = new Uint8Array(length);
    data.set(input);
    data[input.length] = 0x80;
    const view = new DataView(data.buffer);
    view.setUint32(length - 8, Math.floor(input.length / 0x20000000));
    view.setUint32(length - 4, (input.length << 3) >>> 0);
    const h = H0.slice();
    const w = new Uint32Array(64);
    const rot = (x, n) => (x >>> n) | (x << (32 - n));
    for (let block = 0; block < length; block += 64) {
      for (let t = 0; t < 16; t++) w[t] = view.getUint32(block + 4 * t);
      for (let t = 16; t < 64; t++) {
        const s0 = rot(w[t - 15], 7) ^ rot(w[t - 15], 18) ^ (w[t - 15] >>> 3);
        const s1 = rot(w[t - 2], 17) ^ rot(w[t - 2], 19) ^ (w[t - 2] >>> 10);
        w[t] = w[t - 16] + s0 + w[t - 7] + s1;
      }
      let [a, b, c, d, e, f, g, k] = h;
      for (let t = 0; t < 64; t++) {
        const t1 = (k + (rot(e, 6) ^ rot(e, 11) ^ rot(e, 25)) + ((e & f) ^ (~e & g)) + K[t] + w[t]) | 0;
        const t2 = ((rot(a, 2) ^ rot(a, 13) ^ rot(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        k = g;
        g = f;
        f = e;
        e = (d + t1) | 0;
        d = c;
        c = b;
        b = a;
        a = (t1 + t2) | 0;
      }
      [a, b, c, d, e, f, g, k].forEach((x, j) => { h[j] = (h[j] + x) >>> 0; });
    }
    return h.map((x) => x.toString(16).padStart(8, "0")).join("");
  }

  // UTF-8 bytes of a string without lone surrogates.
  function utf8(text) {
    const out = [];
    for (const ch of text) {
      const c = ch.codePointAt(0);
      if (c < 0x80) out.push(c);
      else if (c < 0x800) out.push(0xc0 | (c >> 6), 0x80 | (c & 63));
      else if (c < 0x10000) out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63));
      else out.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 63), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63));
    }
    return Uint8Array.from(out);
  }

  // ---- Reading a file ----------------------------------------------------------------------------

  const suffixOf = function (name) {
    const m = /\.[^./\\]+$/.exec(name.toLowerCase());
    return m && m.index > 0 ? m[0] : "";
  };

  // The same choice as osel.importers.scores.file_format: the file name first, then the content.
  function fileFormat(name, text) {
    const suffix = suffixOf(name);
    if (suffix === ".jsonl" || suffix === ".ndjson") return "JSON Lines";
    if (suffix === ".json") return "JSON";
    if (suffix === ".tsv" || suffix === ".tab") return "TSV";
    if (suffix === ".csv") return "CSV";
    const start = strip(text);
    if (start.startsWith("{") || start.startsWith("[")) return "JSON";
    return start.split("\n")[0].includes("\t") ? "TSV" : "CSV";
  }

  // The bytes are kept to tell whether two files with one name are the same file.
  function loadFile(name, bytes) {
    return Object.assign(parseFile(name, bytes), { bytes: bytes });
  }

  function parseFile(name, bytes) {
    let text = decode(bytes);
    const bom = text.startsWith("\ufeff");
    if (bom) text = text.slice(1);
    const head = strip(text)[0];
    let parsed = null;
    if (head === "{" || head === "[") {
      parsed = tryJson(text);
      const results = get(get(parsed.data, "results"), "results");
      if (Array.isArray(results)) {
        if (bom) {
          throw new InputError("This promptfoo file starts with a byte-order mark (BOM), which osel refuses. " +
            "Save it as UTF-8 without BOM.");
        }
        return promptfooFile(name, parsed.data);
      }
    }
    return scoresFile(name, text.replace(/\r\n?/g, "\n"), parsed);
  }

  // ---- promptfoo ---------------------------------------------------------------------------------

  const index = function (v, field, pos) {
    if (!(v instanceof Num) || !v.isInt || v.value < 0) {
      throw new InputError("Result " + pos + " has a " + field + " that is not a non-negative integer.");
    }
    return BigInt(v.raw).toString();
  };

  const label = function (obj, ...keys) {
    for (const key of keys) {
      const v = get(obj, key);
      if (typeof v === "string" && v) return v;
    }
    return null;
  };

  function promptfooFile(name, data) {
    const summary = data.get("results");
    const version = summary.get("version");
    if (!(version instanceof Num) || (version.value !== 2 && version.value !== 3)) {
      throw new InputError("This promptfoo results version is not supported (supported: 2 and 3).");
    }
    let heads = summary.get("prompts");
    if (!Array.isArray(heads)) heads = get(get(summary.get("table"), "head"), "prompts");
    if (!Array.isArray(heads)) heads = [];
    const columns = new Map();
    summary.get("results").forEach(function (r, pos) {
      if (!isObject(r)) throw new InputError("Result " + pos + " is not an object.");
      const idx = index(r.get("promptIdx"), "promptIdx", pos);
      index(r.get("testIdx"), "testIdx", pos);
      let col = columns.get(idx);
      if (!col) {
        const h = heads[Number(idx)];
        // A prompt's label is often its whole text. Show it only if it differs from the raw prompt. It
        // may still hold the start of the prompt, and people need it to choose a column.
        const raw = label(h, "raw");
        const given = label(h, "label");
        col = { index: Number(idx), provider: label(h, "provider"), rows: [],
          prompt: raw !== null && given !== null && given !== raw ? given : null };
        columns.set(idx, col);
        if (columns.size > MAX_COLUMNS) {
          throw new InputError("This file has more than " + MAX_COLUMNS + " prompt and provider columns, more " +
            "than this page handles. Use osel import promptfoo with --column N.");
        }
      }
      if (col.provider === null) col.provider = label(r.get("provider"), "label", "id");
      col.rows.push(r);
    });
    if (!columns.size) throw new InputError("No results found in this file.");
    return {
      kind: "promptfoo",
      name: name,
      data: data,
      columns: Array.from(columns.values()).sort((a, b) => a.index - b.index),
    };
  }

  const columnText = (c) =>
    "Column " + c.index + ": provider " + quoted(c.provider || "?") +
    (c.prompt ? ", prompt " + quoted(c.prompt) : "") + " (" + plural(c.rows.length, "test") + ")";

  function finite(v, what, where) {
    const x = typeof v === "boolean" ? Number(v) : v instanceof Num ? v.value : NaN;
    if (!Number.isFinite(x)) throw new InputError("The " + what + " for " + where + " is not a finite number.");
    return x;
  }

  // Returns { items: Map id -> { score, errored }, warnings }.
  function promptfooItems(file, column) {
    const col = file.columns.find((c) => c.index === column);
    if (!col) throw new InputError("This file has no column " + column + ".");
    const repeats = ["evaluateOptions", "commandLineOptions"].some(function (key) {
      const repeat = get(get(get(file.data, "config"), key), "repeat");
      return repeat instanceof Num && repeat.value > 1;
    });
    if (repeats || col.rows.some((r) => (r.get("repeatGroupId") ?? null) !== null)) {
      throw new InputError("This file was run with --repeat: several results per test are not independent items. " +
        "Run again without --repeat, or use osel compare-repeated.");
    }
    const named = function (r) {
      const found = r.get("namedScores") ?? get(r.get("gradingResult"), "namedScores");
      return isObject(found) ? found : new Map();
    };
    if (col.rows.some((r) => named(r).has("pass") || named(r).has("score"))) {
      throw new InputError("A named metric called “pass” or “score” clashes with osel's own. " +
        "Rename the assertion metric in promptfooconfig.");
    }
    if (col.rows.length > MAX_ITEMS) throw new InputError("This page handles up to 1,000,000 items.");
    const items = new Map();
    const hashes = new Map();
    for (const r of col.rows) {
      const testIdx = BigInt(r.get("testIdx").raw).toString();
      const where = "testIdx " + testIdx;
      let vars = r.get("vars") ?? null;
      if (vars === null) vars = get(r.get("testCase"), "vars") ?? null;
      const hash = sha256(canonical(vars === null ? new Map() : vars));
      hashes.set(hash, (hashes.get(hash) || 0) + 1);
      const id = testIdx + "-" + hash.slice(0, 12);
      if (items.has(id)) {
        throw new InputError(where + " appears more than once in column " + column + ". Is this several evals in one file?");
      }
      const success = r.get("success");
      if (typeof success !== "boolean") throw new InputError("“success” for " + where + " is not true/false.");
      const grading = r.get("gradingResult");
      if (isObject(grading) && grading.has("score")) finite(grading.get("score"), "gradingResult score", where);
      else finite(r.get("score"), "score", where);
      named(r).forEach((v) => finite(v, "named metric", where));
      // failureReason 2 is a provider or grader error; older files only have the error text.
      const reason = r.get("failureReason");
      const errored = reason instanceof Num ? reason.value === 2 : Boolean(r.get("error")) && !isObject(grading);
      // The full hash is kept: osel's dataset identity tells apart two vars whose short IDs match.
      items.set(id, { score: success ? 1 : 0, errored: errored, identity: hash });
    }
    const warnings = [];
    const flags = {};
    let shared = 0;
    hashes.forEach((n) => { if (n > 1) shared += n; });
    if (shared) {
      flags.sharedVars = true;
      warnings.push(shared + " tests share their vars with another test. If the file comes from an old " +
        "promptfoo run with --repeat, those are repetitions, not independent items.");
    }
    return { items: items, warnings: warnings, flags: flags };
  }

  // ---- CSV, TSV and JSON Lines -------------------------------------------------------------------

  const jsonHint = " This page reads one JSON object per line; for other JSON files use osel import scores.";

  // Python's csv module with strict=True: a quote only starts a quoted field at the start of a field.
  function parseTable(text, delimiter) {
    const rows = [];
    let header = null;
    let fields = [];
    let i = 0;
    let line = 1;
    let start = 1;
    const invalid = () => new InputError("Line " + start + " is not valid CSV: check its quotes.");
    const n = text.length;
    while (i < n) {
      if (text[i] === "\n") {
        // An empty line between records.
        if (!fields.length) { i++; line++; start = line; continue; }
      }
      let field = "";
      if (text[i] === '"') {
        i++;
        for (;;) {
          const end = text.indexOf('"', i);
          if (end < 0) throw invalid();
          const part = text.slice(i, end);
          field += part;
          for (let k = part.indexOf("\n"); k >= 0; k = part.indexOf("\n", k + 1)) line++;
          i = end + 1;
          if (text[i] !== '"') break;
          field += '"';
          i++;
        }
        if (i < n && text[i] !== delimiter && text[i] !== "\n") throw invalid();
      } else {
        let end = i;
        while (end < n && text[end] !== delimiter && text[end] !== "\n") end++;
        field = text.slice(i, end);
        i = end;
      }
      fields.push(field);
      if (i < n && text[i] === delimiter) {
        i++;
        if (i === n) fields.push(""); else continue;
      }
      // End of a record.
      if (!(fields.length === 1 && strip(fields[0]) === "")) {
        if (header === null) {
          header = fields.map(strip);
          const other = header.length === 1 && [";", "\t", ","].find((c) => c !== delimiter && header[0].includes(c));
          if (other) {
            throw new InputError("The columns seem to be separated by " + (other === "\t" ? "a tab" : "“" + other + "”") +
              ". Save the file with commas as .csv, or with tabs as .tsv.");
          }
        } else if (fields.length !== header.length) {
          throw new InputError("Line " + start + " has " + plural(fields.length, "field") + " but the header has " +
            header.length + ". Quote any value that contains the separator.");
        } else {
          rows.push({ where: "line " + start, fields: fields });
          if (rows.length > MAX_ITEMS) throw new InputError("This page handles up to 1,000,000 items.");
        }
      }
      fields = [];
      if (text[i] === "\n") { i++; line++; }
      start = line;
    }
    return { header: header || [], rows: rows };
  }

  function parseJsonLines(text) {
    const rows = [];
    text.split("\n").forEach(function (lineText, i) {
      if (strip(lineText) === "") return;
      const where = "line " + (i + 1);
      const parsed = tryJson(lineText);
      if (parsed.error) throw new InputError("Line " + (i + 1) + " is not valid JSON (" + parsed.error + ")." + jsonHint);
      if (!isObject(parsed.data)) throw new InputError("Line " + (i + 1) + " is not a JSON object." + jsonHint);
      rows.push({ where: where, row: parsed.data, repeated: parsed.repeated });
      if (rows.length > MAX_ITEMS) throw new InputError("This page handles up to 1,000,000 items.");
    });
    return rows;
  }

  // The row's column names: its own keys, and nested objects as dotted paths.
  function leafNames(row, depth, prefix, out) {
    row.forEach(function (v, key) {
      if (isObject(v) && v.size && depth > 1 && !key.includes(".")) leafNames(v, depth - 1, prefix + key + ".", out);
      else out.add(prefix + key);
    });
  }

  function scoresFile(name, text, parsed) {
    const format = fileFormat(name, text);
    let header = null;
    let rows;
    if (format === "JSON" || format === "JSON Lines") {
      if (format === "JSON" && parsed && !parsed.error) {
        const data = parsed.data;
        const holdsRows = isObject(data) && Array.from(data.values()).some(
          (v) => (Array.isArray(v) && v.length && v.every(isObject)) || isObject(v));
        if (Array.isArray(data) || holdsRows) {
          throw new InputError("This is a JSON file but not a promptfoo results file (no “results.results” list)." +
            jsonHint);
        }
      }
      if (format === "JSON" && text.split("\n").filter((l) => strip(l) !== "").length > 1 && parsed && parsed.error) {
        const first = tryJson(text.split("\n").find((l) => strip(l) !== ""));
        if (!isObject(first.data)) {
          throw new InputError("This file is not valid JSON (" + parsed.error + ")." + jsonHint);
        }
      }
      rows = parseJsonLines(text);
    } else {
      if (parsed && isObject(tryJson(text.split("\n").find((l) => strip(l) !== "")).data)) {
        throw new InputError("The file name says " + format + " but the content is JSON Lines; rename it to .jsonl.");
      }
      const table = parseTable(text, format === "TSV" ? "\t" : ",");
      header = table.header;
      rows = table.rows;
    }
    if (!rows.length) throw new InputError("There are no rows in this file. Expected one row per question.");
    let columns = header;
    if (columns === null) {
      const names = new Set();
      rows.forEach((r) => leafNames(r.row, 4, "", names));
      columns = Array.from(names);
    }
    return { kind: "scores", name: name, format: format, columns: columns, header: header, rows: rows };
  }

  // One value per row for the named column.
  function values(file, column) {
    if (file.header !== null) {
      const at = file.header.indexOf(column);
      if (at < 0) throw missingColumn(file, column);
      if (file.header.lastIndexOf(column) !== at) {
        throw new InputError("There is more than one " + quoted(column) + " column. Rename or remove one.");
      }
      return file.rows.map((r) => r.fields[at]);
    }
    const literal = file.rows.some((r) => r.row.has(column));
    const path = literal ? [column] : column.split(".");
    let found = false;
    const out = file.rows.map(function (r) {
      let v = r.row;
      for (const key of path) {
        if (!isObject(v) || !v.has(key)) return null;
        if (r.repeated.get(v)?.has(key)) {
          throw new InputError(r.where + ": more than one " + quoted(key) + " key. Rename or remove one.");
        }
        v = v.get(key);
      }
      found = true;
      return v;
    });
    if (!found) throw missingColumn(file, column);
    return out;
  }

  const missingColumn = (file, column) =>
    new InputError("There is no " + quoted(column) + " column. The columns are " +
      cut(file.columns.slice(0, 20).map(quoted).join(", "), 300) + ".");

  function rowId(v, where) {
    if (v instanceof Num && v.isInt) return BigInt(v.raw).toString();
    if (typeof v === "string" && strip(v) !== "") return checkUnicode(v);
    if (v !== null && typeof v !== "string") {
      throw new InputError(where + ": the id must be text or a whole number.");
    }
    throw new InputError(where + ": empty id. Every row needs one.");
  }

  const WORDS = new Map([["true", 1], ["false", 0], ["pass", 1], ["fail", 0]]);
  const FLOAT = /^[+-]?(?:(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)$/;
  const isEmpty = (v) => v === null || (typeof v === "string" && strip(v) === "");
  const wordValue = function (v) {
    if (typeof v === "boolean") return Number(v);
    if (typeof v !== "string") return undefined;
    return WORDS.get(strip(v).toLowerCase());
  };

  function scoreNumber(v, where) {
    let x = null;
    if (v instanceof Num) x = v.value;
    else if (typeof v === "string") {
      const cell = strip(v);
      if (FLOAT.test(cell)) x = Number(cell);
      else if (/^[+-]?(?:nan|inf|infinity)$/i.test(cell)) x = NaN;
    }
    if (x === null) {
      throw new InputError(where + ": the score is not a number. Use 1 or 0, or only true/false or pass/fail " +
        "in the whole column, and leave a cell empty if it was not scored.");
    }
    if (!Number.isFinite(x) || Math.abs(x) > 1e100) {
      throw new InputError(where + ": the score is not a finite number. Leave the cell empty if it was not scored.");
    }
    return x;
  }

  function scoreItems(file, idColumn, scoreColumn) {
    if (idColumn === scoreColumn) throw new InputError("One column cannot be both the id and the score.");
    const ids = values(file, idColumn);
    const scores = values(file, scoreColumn);
    const items = new Map();
    const places = new Map();
    file.rows.forEach(function (r, i) {
      const id = rowId(ids[i], r.where);
      if (places.has(id)) {
        throw new InputError("The id " + quoted(id) + " appears more than once (" + places.get(id) + " and " +
          r.where + "). Each question needs one row. For several variants, repeated runs or an id made of " +
          "several columns, use osel import scores (see --where and --id).");
      }
      places.set(id, r.where);
    });
    const filled = scores.filter((v) => !isEmpty(v));
    if (!filled.length) throw new InputError("Column " + quoted(scoreColumn) + " has no scores; every cell is empty.");
    const words = filled.filter((v) => wordValue(v) !== undefined).length;
    if (words && words !== filled.length) {
      throw new InputError("Column " + quoted(scoreColumn) + " mixes true/false or pass/fail with other values. " +
        "Use only words or only numbers.");
    }
    let graded = false;
    Array.from(places.keys()).forEach(function (id, i) {
      const v = scores[i];
      const score = isEmpty(v) ? null : words ? wordValue(v) : scoreNumber(v, file.rows[i].where);
      if (score !== null && score !== 0 && score !== 1) graded = true;
      items.set(id, { score: score, errored: score === null, identity: id });
    });
    if (graded) {
      throw new InputError("Column " + quoted(scoreColumn) + " holds graded scores, not pass/fail. This page " +
        "compares pass/fail only. Run osel import scores on each file, then osel compare A B.");
    }
    const warnings = [];
    const flags = {};
    const scored = Array.from(items.values(), (v) => v.score).filter((v) => v !== null);
    if (scored.length > 1 && new Set(scored).size === 1) {
      warnings.push("Column " + quoted(scoreColumn) + ": every score is " + scored[0] + "; check that it is " +
        "the right column.");
    }
    const order = Array.from(places.keys());
    if (order.length > 1 && [0, 1].some((k) => order.every((id, i) => id === String(i + k)))) {
      flags.rowNumbers = true;
      warnings.push("The ids are just row numbers, so the comparison is only valid if both files list the " +
        "same questions in the same order.");
    }
    const parts = scoreColumn.replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().match(/[a-z]+/g) || [];
    if (parts.some((p) => /^(latency|latencies|costs?|errors?|loss(es)?|times?|tokens?)$/.test(p))) {
      flags.lowerIsBetter = true;
      warnings.push("The name " + quoted(scoreColumn) + " suggests that lower is better, but this page reads 1 " +
        "as a pass. If 1 is bad, use osel import scores with --lower-is-better.");
    }
    return { items: items, warnings: warnings, flags: flags };
  }

  // ---- Commands ----------------------------------------------------------------------------------

  // Only names that are safe inside double quotes in any common shell go into a command.
  const SAFE = /^[A-Za-z0-9 ._()+=,@-]{1,200}$/;
  const SAFE_COLUMN = /^[A-Za-z0-9 ._+=,@-]{1,200}$/;

  const OUTPUTS = ["osel-run-a.json", "osel-run-b.json"];
  // The suffix osel needs to read the file in the format this page found.
  const SUFFIXES = { CSV: ".csv", TSV: ".tsv", "JSON Lines": ".jsonl", JSON: ".json" };
  const suffixFor = (file) => (file.kind === "promptfoo" ? ".json" : SUFFIXES[file.format]);
  // Windows and macOS take names that differ only in case to be one file; Windows also drops dots
  // and spaces at the end.
  const plainName = (name) => name.toLowerCase().replace(/[. ]+$/, "");
  const sameName = (x, y) => plainName(x) === plainName(y);

  function sameContent(x, y) {
    return Boolean(x.bytes && y.bytes) && x.bytes.length === y.bytes.length &&
      x.bytes.every((byte, i) => byte === y.bytes[i]);
  }

  // The file names to print: the real ones, unless one is unsafe in a shell, two different files
  // would share a name, or a command would write over an input.
  function inputNames(files) {
    const same = sameContent(files[0], files[1]);
    let names = files.map((file, i) => (SAFE.test(file.name) ? file.name : "AB"[i] + suffixFor(file)));
    // One file dropped twice: if only one of its names is safe, or neither, print one name for both.
    if (same && suffixFor(files[0]) === suffixFor(files[1])) {
      const real = files.find((file) => SAFE.test(file.name));
      names = files.map((file) => (SAFE.test(file.name) ? file.name : real ? real.name : names[0]));
    }
    const clash = (!same && sameName(names[0], names[1])) ||
      names.some((name) => OUTPUTS.some((output) => sameName(name, output)));
    if (clash) {
      // Saving one file under its new name must not overwrite the other file. Each file can rule out
      // one prefix, so one of the three is always free.
      const renamed = (prefix) => files.map((file, i) => prefix + "ab"[same ? 0 : i] + suffixFor(file));
      names = ["osel-input-", "osel-copy-", "osel-file-"].map(renamed).find((list) =>
        list.every((name, i) => !sameName(name, files[1 - i].name)));
    }
    return names;
  }

  // What to tell the user when a printed name is not the file's own name; null if all are.
  // Text, with each file's own name as { name }: see withNames.
  function renameNote(files, names) {
    const changed = files.map((file, i) => file.name !== names[i]);
    if (!changed.some(Boolean)) return null;
    return ["Before running these commands, copy or rename your files into one folder: File A (",
      { name: quoted(files[0].name) }, ") as " + names[0] + ", and File B (",
      { name: quoted(files[1].name) }, ") as " + names[1] +
      ". The names are changed where two files share a name, a command would write over a file, or a name " +
      "is not safe in a shell."];
  }

  function commands(sides, options, names) {
    const lines = ["pip install osel"];
    sides.forEach(function (side, i) {
      const name = names[i].startsWith("-") ? "./" + names[i] : names[i];
      let line = "osel import " + side.file.kind + ' "' + name + '"';
      if (side.file.kind === "promptfoo") line += " --column " + side.column;
      else {
        for (const [flag, column, usual] of [["--id", options.id, "id"], ["--score", options.score, "score"]]) {
          if (column !== usual) {
            line += " " + flag + '="' + (SAFE_COLUMN.test(column) ? column : "YOUR_COLUMN") + '"';
          }
        }
      }
      lines.push(line + " --output " + OUTPUTS[i]);
    });
    lines.push("osel compare " + OUTPUTS.join(" ") + " --paired-method auto");
    return lines.join("\n");
  }

  // Short notes that travel with a copied summary. No file names, ids or column names: they can be private.
  function cautions(out, read) {
    const list = [];
    const [a, b] = [out.erroredA, out.erroredB];
    if (a || b) {
      const which = plural(a, "item") + " in A and " + b + " in B";
      list.push(out.kind === "promptfoo"
        ? which + " ended in a provider or grader error and " + (a + b === 1 ? "is" : "are") + " counted as " +
            (a + b === 1 ? "a fail." : "fails.")
        : which + " had no score; only the items scored in both are compared.");
    }
    const any = (flag) => read.some((r) => r.flags[flag]);
    if (out.matched === 1) list.push("only 1 item was compared, so the interval is not informative.");
    if (any("rowNumbers")) {
      list.push("the ids are only row numbers, so items are paired correctly only if both files list them in " +
        "the same order.");
    }
    if (any("lowerIsBetter")) {
      list.push("the score column name suggests that lower is better, but 1 was read as a pass.");
    }
    if (any("sharedVars")) list.push("some tests share their vars and may be repeats, not independent items.");
    return list.map((text) => "Caution: " + text);
  }

  // ---- Comparing -----------------------------------------------------------------------------------

  // sides: [{ file, column }, ...] with file from loadFile; options: { id, score }.
  // Returns { needs: ... } when a choice is missing, else the comparison.
  function compareLoaded(sides, options) {
    const [a, b] = sides;
    if (a.file.kind !== b.file.kind) {
      throw new InputError("Both files must be the same format: two promptfoo files, or two scores files.");
    }
    const chosen = { id: options.id, score: options.score };
    if (a.file.kind === "promptfoo") {
      for (const [i, side] of sides.entries()) {
        if (side.column === null || side.column === undefined) {
          if (side.file.columns.length > 1) {
            return {
              needs: "column",
              side: "AB"[i],
              columns: side.file.columns.map((c) => ({ index: c.index, text: columnText(c) })),
            };
          }
          side.column = side.file.columns[0].index;
        }
      }
    } else {
      const shared = a.file.columns.filter((c) => c !== "" && b.file.columns.includes(c));
      if (!shared.length) {
        const list = (file) => cut(file.columns.slice(0, 10).map(quoted).join(", "), 200);
        throw new InputError("The two files share no column names. A has " + list(a.file) + " and B has " +
          list(b.file) + ". Give the id column and the pass/fail column the same names in both files.");
      }
      for (const key of ["id", "score"]) {
        if (!chosen[key] && shared.includes(key)) chosen[key] = key;
      }
      if (!chosen.id || !chosen.score) return { needs: "columns", columns: shared, chosen: chosen };
    }

    const read = sides.map(function (side, i) {
      try {
        return side.file.kind === "promptfoo"
          ? promptfooItems(side.file, side.column)
          : scoreItems(side.file, chosen.id, chosen.score);
      } catch (e) {
        if (e instanceof InputError) e.message = "File " + "AB"[i] + ": " + e.message;
        throw e;
      }
    });
    return result(sides, read, chosen);
  }

  function result(sides, read, chosen) {
    const [x, y] = read.map((r) => r.items);
    const same = (id) => y.has(id) && y.get(id).identity === x.get(id).identity;
    const onlyA = Array.from(x.keys()).filter((id) => !same(id)).sort(byCodePoint);
    const onlyB = Array.from(y.keys()).filter((id) => !x.has(id) || x.get(id).identity !== y.get(id).identity)
      .sort(byCodePoint);
    const shared = Array.from(x.keys()).filter(same).sort(byCodePoint);
    const errored = (items) => Array.from(items.values()).filter((v) => v.errored).length;
    const counts = [0, 0, 0, 0]; // both pass, only A, only B, neither
    const flips = [];
    let matched = 0;
    for (const id of shared) {
      const a = x.get(id).score;
      const b = y.get(id).score;
      if (a === null || b === null) continue;
      matched++;
      counts[a ? (b ? 0 : 1) : b ? 2 : 3]++;
      if (a !== b) flips.push({ id: id, only: a ? "A" : "B" });
    }
    const out = {
      matched: matched,
      onlyA: onlyA.length,
      onlyB: onlyB.length,
      onlyAIds: onlyA.slice(0, MAX_LISTED),
      onlyBIds: onlyB.slice(0, MAX_LISTED),
      erroredA: errored(x),
      erroredB: errored(y),
      counts: counts,
      flips: flips.slice(0, MAX_LISTED),
      flipCount: flips.length,
      kind: sides[0].file.kind,
      chosen: chosen,
      warnings: [],
      refusal: null,
      stats: null,
      commands: null,
      inputs: null,
      rename: null,
      cautions: [],
    };
    read.forEach(function (r, i) {
      r.warnings.forEach((w) => out.warnings.push("File " + "AB"[i] + ": " + w));
    });
    if (onlyA.length || onlyB.length) {
      out.refusal = "These files cannot be compared: they do not hold the same items (" + onlyA.length +
        " only in A, " + onlyB.length + " only in B). osel compare refuses this too. Run both on the same " +
        "items, or remove the unmatched rows from both files, and try again.";
      return out;
    }
    if (out.erroredA || out.erroredB) {
      const which = plural(out.erroredA, "item") + " in A and " + plural(out.erroredB, "item") + " in B";
      out.warnings.unshift(
        out.kind === "promptfoo"
          ? which + " ended in a provider or grader error. osel import counts them as fails, and so does " +
              "this result. Check them before trusting it."
          : which + " were not scored (empty score). Only the " + plural(matched, "item") + " scored in both " +
              "files are compared, as osel compare does. Check the others before trusting the result."
      );
    }
    if (!matched) {
      out.refusal = "No item was scored in both files, so there is nothing to compare.";
      return out;
    }
    if (matched < 2) {
      out.warnings.push("Only 1 item was compared. That cannot show which one is better, and the interval is " +
        "not informative.");
    }
    else if (matched < 30) {
      out.warnings.push("Only " + matched + " items were compared: the interval is valid but wide, so small " +
        "changes cannot be detected.");
    }
    const paired = typeof globalThis.OSELPaired !== "undefined" ? globalThis.OSELPaired : window.OSELPaired;
    out.stats = paired.compare(...counts);
    const files = sides.map((side) => side.file);
    out.inputs = inputNames(files);
    out.rename = renameNote(files, out.inputs);
    out.commands = commands(sides, chosen, out.inputs);
    out.cautions = cautions(out, read);
    return out;
  }

  // a, b: { name, bytes, column }.
  function compareFiles(a, b, options) {
    const sides = [a, b].map(function (f, i) {
      try {
        return { file: loadFile(f.name, f.bytes), column: f.column };
      } catch (e) {
        if (e instanceof InputError) e.message = "File " + "AB"[i] + ": " + e.message;
        throw e;
      }
    });
    return compareLoaded(sides, options || {});
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { compareFiles: compareFiles, loadFile: loadFile };
    return;
  }

  // ---- The page ------------------------------------------------------------------------------------

  const byId = (name) => document.getElementById("osel-files-" + name);
  if (!byId("status")) return;

  const state = { sides: [null, null], seq: [0, 0], columns: [null, null], id: null, score: null, example: false,
    errors: [null, null] }; // why a slot holds no file; kept until that slot gets another
  const SIDES = ["a", "b"];

  function element(tag, text) {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    return e;
  }

  // A paragraph of text and file names. Each name gets its own <bdi>, so right-to-left letters in it
  // cannot move the words around it, such as "A =" and "B =".
  function withNames(parts) {
    const p = element("p");
    parts.forEach((part) => p.appendChild(typeof part === "string" ? element("span", part) : element("bdi", part.name)));
    return p;
  }

  function select(id, text, options, value, onChange) {
    const box = element("p");
    const lab = element("label", text);
    lab.setAttribute("for", id);
    const sel = element("select");
    sel.id = id;
    const first = element("option", "Choose…");
    first.value = "";
    sel.appendChild(first);
    options.forEach(function (o) {
      const option = element("option", o[1]);
      option.value = o[0];
      sel.appendChild(option);
    });
    sel.value = value;
    sel.addEventListener("change", () => onChange(sel.value));
    box.appendChild(lab);
    box.appendChild(sel);
    return box;
  }

  function choices() {
    const files = state.sides;
    SIDES.forEach(function (s, i) {
      const file = files[i];
      const box = byId("choice-" + s);
      if (!file) return box.replaceChildren();
      const note = element("p", "Read " + cut(file.name, 80) + " as " +
        (file.kind === "promptfoo" ? "promptfoo results." : "a scores file (" + plural(file.rows.length, "row") + ")."));
      box.replaceChildren(note);
      if (file.kind === "promptfoo" && file.columns.length > 1) {
        box.appendChild(select("osel-files-column-" + s, "Which prompt and provider is " + s.toUpperCase() + "?",
          file.columns.map((c) => [String(c.index), columnText(c)]),
          state.columns[i] === null ? "" : String(state.columns[i]),
          function (v) {
            state.columns[i] = v === "" ? null : Number(v);
            run();
          }));
      }
    });
    const box = byId("choice-columns");
    box.replaceChildren();
    if (!files[0] || !files[1] || files[0].kind !== "scores" || files[1].kind !== "scores") return;
    const shared = files[0].columns.filter((c) => c !== "" && files[1].columns.includes(c)).slice(0, 200);
    [["id", "Column that identifies the question"], ["score", "Column with pass or fail"]].forEach(function (c) {
      if (state[c[0]] === null && shared.includes(c[0])) state[c[0]] = c[0];
      box.appendChild(select("osel-files-column-" + c[0], c[1], shared.map((n) => [n, cut(n, 80)]),
        state[c[0]] || "", function (v) {
          state[c[0]] = v || null;
          run();
        }));
    });
  }

  function showErrors(other) {
    const messages = state.errors.concat(other || []).filter(Boolean);
    byId("error").replaceChildren(...messages.map((message) => element("p", message)));
  }

  function clearResult() {
    showErrors();
    byId("status").replaceChildren();
    byId("share").replaceChildren();
    byId("copied").textContent = "";
    byId("details").replaceChildren();
  }

  function list(title, items) {
    const box = element("div");
    box.appendChild(element("h3", title));
    const ul = element("ul");
    items.forEach((t) => ul.appendChild(element("li", t)));
    box.appendChild(ul);
    return box;
  }

  function summaryTable(r) {
    const table = element("table");
    const body = element("tbody");
    [["Matched items compared", r.matched], ["Items only in A", r.onlyA], ["Items only in B", r.onlyB],
      ["Errored or unscored in A", r.erroredA], ["Errored or unscored in B", r.erroredB]].forEach(function (row) {
      const tr = element("tr");
      const th = element("th", row[0]);
      th.setAttribute("scope", "row");
      tr.appendChild(th);
      tr.appendChild(element("td", row[1].toLocaleString("en-US")));
      body.appendChild(tr);
    });
    table.appendChild(body);
    return table;
  }

  function render(r) {
    const status = byId("status");
    const nodes = [];
    if (state.example) nodes.push(element("p", "This is made-up example data, not a real evaluation."));
    nodes.push(withNames(SIDES.flatMap(function (s, i) {
      const file = state.sides[i];
      return [s.toUpperCase() + " = ", { name: cut(file.name, 80) },
        (file.kind === "promptfoo" ? ", column " + (state.columns[i] ?? file.columns[0].index) : "") +
        (i ? " (new version)" : " (baseline), ")];
    })));
    const problems = (r.refusal ? [r.refusal] : []).concat(r.warnings);
    problems.forEach(function (text) {
      const p = element("p");
      p.className = "osel-files-warning";
      p.appendChild(element("strong", text));
      nodes.push(p);
    });
    nodes.push(summaryTable(r));
    status.replaceChildren(...nodes);
    const details = byId("details");
    details.replaceChildren();
    const short = (id) => cut(id, 80);
    if (r.onlyA) details.appendChild(list("Only in A (first " + r.onlyAIds.length + " of " + r.onlyA + ")", r.onlyAIds.map(short)));
    if (r.onlyB) details.appendChild(list("Only in B (first " + r.onlyBIds.length + " of " + r.onlyB + ")", r.onlyBIds.map(short)));
    if (r.refusal) return;
    const verdict = element("div");
    status.appendChild(verdict);
    const report = window.OSELPaired.report(r.counts);
    window.OSELPaired.show(verdict, report);
    const notes = (state.example ? ["Made-up example data, not a real evaluation."] : []).concat(r.cautions);
    window.OSELPaired.share(byId("share"), byId("copied"), report, notes);
    if (r.flipCount) {
      details.appendChild(list("Items that flipped (" + r.flips.length + " of " + r.flipCount + " shown)",
        r.flips.map((f) => short(f.id) + ": only " + f.only + " passes")));
    }
    details.appendChild(element("h3", "Repeat this on your computer"));
    if (r.rename) details.appendChild(withNames(r.rename)).className = "osel-files-warning";
    const pre = element("pre");
    pre.appendChild(element("code", r.commands));
    details.appendChild(pre);
    details.appendChild(element("p",
      (r.kind === "promptfoo" ? "In the output of the last command, read the “pass” row. " : "") +
      (state.example ? "The example files exist only on this page: use your own file names. " : "") +
      "Run the commands in the folder that holds your files."));
  }

  function run() {
    clearResult();
    const [a, b] = state.sides;
    if (!a || !b) return;
    try {
      const sides = [a, b].map((file, i) => ({ file: file, column: state.columns[i] }));
      const out = compareLoaded(sides, { id: state.id, score: state.score });
      if (!out.needs) render(out);
    } catch (e) {
      // Never fail silently: anything unexpected is announced too, with no partial result.
      clearResult();
      showErrors(e instanceof InputError
        ? e.message
        : "This page could not compare these files. Use osel on your computer.");
    }
  }

  function setFile(i, file, example) {
    state.sides[i] = file;
    state.errors[i] = null;
    state.columns[i] = null;
    state.id = state.score = null;
    state.example = example;
  }

  async function pick(i, chosen) {
    if (state.example) {
      setFile(0, null, false);
      setFile(1, null, false);
    }
    const seq = ++state.seq[i];
    setFile(i, null, false);
    clearResult();
    choices();
    if (!chosen) return;
    const who = "File " + "AB"[i] + ": ";
    try {
      if (chosen.size > MAX_BYTES) decode({ length: chosen.size });
      const bytes = new Uint8Array(await chosen.arrayBuffer());
      if (seq !== state.seq[i]) return; // a newer file was chosen while this one was read
      byId("status").textContent = "Reading File " + "AB"[i] + "…";
      await new Promise((resolve) => setTimeout(resolve, 50)); // let the message be painted first
      if (seq !== state.seq[i]) return;
      setFile(i, loadFile(chosen.name, bytes), false);
    } catch (e) {
      if (seq !== state.seq[i]) return;
      state.errors[i] = who + (e instanceof InputError ? e.message : "could not be read.");
      clearResult();
      return;
    }
    choices();
    run();
  }

  // Made-up data: 40 items on which B passes more often than A.
  function exampleFile(name, fails) {
    let text = "id,score\n";
    for (let i = 1; i <= 40; i++) text += "question-" + i + "," + (fails(i) ? 0 : 1) + "\n";
    return scoresFile(name, text, null);
  }

  function connect() {
    SIDES.forEach(function (s, i) {
      const input = byId("file-" + s);
      input.addEventListener("change", () => pick(i, input.files[0]));
      const drop = byId("drop-" + s);
      drop.addEventListener("dragover", (event) => event.preventDefault());
      drop.addEventListener("drop", function (event) {
        event.preventDefault();
        const files = event.dataTransfer.files;
        if (!files.length) return; // dragged text, not a file
        input.value = "";
        if (files.length !== 1) {
          pick(i, null); // an earlier result must not look like the answer for these files
          state.errors[i] = "Drop one file at a time on File " + s.toUpperCase() + ".";
          showErrors();
          return;
        }
        pick(i, files[0]);
      });
      input.disabled = false;
    });
    byId("example").addEventListener("click", function () {
      state.seq = [state.seq[0] + 1, state.seq[1] + 1];
      SIDES.forEach((s) => { byId("file-" + s).value = ""; });
      setFile(0, exampleFile("example-a.csv", (i) => i % 3 === 0 || i % 8 === 1), true);
      setFile(1, exampleFile("example-b.csv", (i) => i % 9 === 0 || i === 1), true);
      choices();
      run();
    });
    byId("clear").addEventListener("click", function () {
      state.seq = [state.seq[0] + 1, state.seq[1] + 1];
      SIDES.forEach(function (s, i) {
        byId("file-" + s).value = "";
        setFile(i, null, false);
      });
      clearResult();
      choices();
    });
    byId("example").disabled = byId("clear").disabled = false;
    // A file dropped beside a target must not replace the page with the file.
    for (const type of ["dragover", "drop"]) window.addEventListener(type, (event) => event.preventDefault());
  }

  connect();
})();
