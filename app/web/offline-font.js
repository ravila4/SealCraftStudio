/* Standalone classic-script offline font & shard loader.
   - Sealie v1.4.0: 512 indexed ~300 KiB outline shards (zero 42 MB monolithic parse!).
   - LXGW WenKai v1.530: lazy chunked TTF payload with exact byte-length & SHA-256 checks.
   No fetch, network, or implicit fallback. */
(() => {
  "use strict";
  // Keep the callback names used by the generated payloads and already-open editors.
  const hook = "__sealLibOfflineFontChunk";
  const shardHook = "__sealLibSealieShard";
  let queue = Promise.resolve();

  // Bounded LRU cache for Sealie indexed shards (~300 KiB each, max 24 in memory)
  const MAX_SHARDS = 24;
  const shardCache = new Map();
  const shardPending = new Map();

  globalThis[shardHook] = (key, data) => {
    if (!/^[0-9a-f]{3}$/.test(key) || !data || typeof data !== "object") return;
    shardCache.delete(key);
    shardCache.set(key, data);
    while (shardCache.size > MAX_SHARDS) shardCache.delete(shardCache.keys().next().value);
    const job = shardPending.get(key);
    if (job) job.data = data;
  };

  function validateManifest(m) {
    if (!m || !Number.isSafeInteger(m.byteLength) || m.byteLength <= 0 ||
        m.byteLength > 40 * 1024 * 1024 || m.chunkBytes !== 49152 ||
        m.chunkCount !== Math.ceil(m.byteLength / m.chunkBytes) ||
        !/^[0-9a-f]{64}$/.test(m.sha256)) {
      throw new Error("MANIFEST_INVALID");
    }
    if (!globalThis.crypto?.subtle) throw new Error("SHA256_UNAVAILABLE");
    return m;
  }

  async function verify(bytes, m) {
    if (bytes.byteLength !== m.byteLength) throw new Error("BYTE_LENGTH_MISMATCH");
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join("");
    if (hex !== m.sha256) throw new Error("SHA256_MISMATCH");
    return bytes;
  }

  function receive(m, src) {
    if (Object.prototype.hasOwnProperty.call(globalThis, hook)) {
      throw new Error("PAYLOAD_HOOK_OCCUPIED");
    }
    const bytes = new Uint8Array(m.byteLength);
    let offset = 0, count = 0, problem = null;
    return new Promise((resolve, reject) => {
      const script = document.createElement("script");
      function cleanup() {
        delete globalThis[hook];
        script.onload = script.onerror = null;
        script.remove();
      }
      function fail(error) { cleanup(); reject(error); }
      globalThis[hook] = chunk => {
        if (problem) return;
        try {
          const expected = Math.min(m.chunkBytes, bytes.length - offset);
          if (!expected || typeof chunk !== "string" ||
              chunk.length !== 4 * Math.ceil(expected / 3)) {
            throw new Error("PAYLOAD_CHUNK_SIZE");
          }
          const decoded = atob(chunk);
          if (decoded.length !== expected) throw new Error("PAYLOAD_CHUNK_SIZE");
          for (let i = 0; i < decoded.length; i++) bytes[offset + i] = decoded.charCodeAt(i);
          offset += decoded.length;
          count++;
        } catch (error) {
          problem = new Error("PAYLOAD_INVALID: " + error.message);
        }
      };
      script.onload = () => {
        if (problem) return fail(problem);
        if (offset !== bytes.length || count !== m.chunkCount) {
          return fail(new Error("PAYLOAD_INCOMPLETE"));
        }
        cleanup();
        resolve(bytes);
      };
      script.onerror = () => fail(new Error("PAYLOAD_UNREADABLE"));
      try {
        script.src = src;
        document.head.appendChild(script);
      } catch (error) { fail(error); }
    });
  }

  function enqueue(action) {
    const run = queue.then(action, action);
    queue = run.then(() => {}, () => {});
    return run;
  }

  function shardKeyForScalar(cp) {
    const mask = globalThis.SealCraftSealieManifest?.shardMask ?? 511;
    return (cp & mask).toString(16).padStart(3, "0");
  }

  function getCachedSealieShard(key) {
    if (!shardCache.has(key)) return null;
    const data = shardCache.get(key);
    shardCache.delete(key);
    shardCache.set(key, data);
    return data;
  }

  function loadSealieShard(key, dirOverride = null) {
    if (!/^[0-9a-f]{3}$/.test(key)) return Promise.reject(new Error("INVALID_SHARD_KEY"));
    const cached = getCachedSealieShard(key);
    if (cached) return Promise.resolve(cached);
    if (shardPending.has(key)) return shardPending.get(key).promise;
    const dir = dirOverride || globalThis.SealCraftSealieManifest?.shardDir || "./sealie-shards/";
    const job = { data: null };
    job.promise = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      let done = false;
      const timer = setTimeout(() => finish(new Error("SHARD_TIMEOUT")), 10000);
      function finish(err) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        shardPending.delete(key);
        script.onload = script.onerror = null;
        script.remove();
        if (err) reject(err);
        else resolve(job.data || shardCache.get(key));
      }
      script.onload = () => finish(job.data || shardCache.has(key) ? null : new Error("SHARD_EMPTY"));
      script.onerror = () => finish(new Error("SHARD_UNREADABLE"));
      try {
        script.src = dir + key + ".js";
        document.head.appendChild(script);
      } catch (err) { finish(err); }
    });
    shardPending.set(key, job);
    return job.promise;
  }

  async function loadBundled(key = "wenkai", srcOverride = null) {
    const fonts = {
      wenkai: [globalThis.SealCraftFontManifest, "./font-payload.js"],
      lxgwseal: [globalThis.SealCraftLxgwSealManifest, "./lxgw-seal-payload.js"],
      cns: [globalThis.SealCraftCnsManifest, "./cns-payload.js"],
      jingfeng: [globalThis.SealCraftJingfengManifest, "./jingfeng-payload.js"],
      chongxi: [globalThis.SealCraftChongxiManifest, "./chongxi-payload.js"]
    };
    const bundle = fonts[key];
    if (!bundle) throw new Error("USE_SEALIE_SHARDS");
    return enqueue(async () => {
      const m = validateManifest(bundle[0]);
      return verify(await receive(m, srcOverride || bundle[1]), m);
    });
  }

  async function loadDefault(src = "./font-payload.js") {
    return loadBundled("wenkai", src);
  }

  async function loadManual(file) {
    return enqueue(async () => {
      const m = validateManifest(globalThis.SealCraftFontManifest);
      if (!file || file.size !== m.byteLength) throw new Error("MANUAL_SIZE_MISMATCH");
      return verify(new Uint8Array(await file.arrayBuffer()), m);
    });
  }

  globalThis.SealCraftOfflineFont = Object.freeze({
    loadBundled, loadDefault, loadManual,
    shardKeyForScalar, getCachedSealieShard, loadSealieShard
  });
})();
