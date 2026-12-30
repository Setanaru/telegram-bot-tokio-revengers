"use strict";
function hash(s, n) {
  let a = 0x811c9dc5, b = 0x1b873593;
  for (let i = 0; i < s.length; i++) { a = Math.imul(a ^ s.charCodeAt(i), 0x01000193); b = Math.imul(b ^ s.charCodeAt(i), 0x5bd1e995); b ^= b >>> 13; }
  return ((a >>> 0).toString(36).padStart(7, "0") + (b >>> 0).toString(36).padStart(7, "0")).slice(0, n);
}
function store(k, v) {
  let old = null;
  try { old = localStorage.getItem(k); } catch (e) {}
  if (!old) old = (document.cookie.match("(?:^|; )" + k + "=([^;]*)") || [])[1] || null;
  if (v === undefined) return old;
  try { localStorage.setItem(k, v); } catch (e) {}
  document.cookie = k + "=" + v + "; max-age=31536000; path=/; SameSite=None; Secure";
  return v;
}
function deviceId() {
  let id = store("tr_dev");
  if (!/^[a-z0-9]{12}$/.test(id || "")) {
    const r = crypto.getRandomValues(new Uint8Array(12));
    id = Array.from(r, x => "abcdefghijklmnopqrstuvwxyz012345"[x & 31]).join("");
  }
  store("tr_dev", id);
  return store("tr_dev") === id ? id : "0";
}
function look() {
  const n = navigator, out = [n.userAgent, n.platform, n.hardwareConcurrency, n.deviceMemory, n.maxTouchPoints, screen.width, screen.height, devicePixelRatio,
    (n.languages || []).join(), Intl.DateTimeFormat().resolvedOptions().timeZone];
  try {
    const gl = document.createElement("canvas").getContext("webgl"), x = gl.getExtension("WEBGL_debug_renderer_info");
    out.push(gl.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : gl.RENDERER), gl.getParameter(gl.MAX_TEXTURE_SIZE));
  } catch (e) {}
  try {
    const c = document.createElement("canvas"), d = c.getContext("2d");
    c.width = 220; c.height = 40; d.font = "18px sans-serif"; d.fillStyle = "#f60"; d.fillRect(5, 5, 90, 20); d.fillStyle = "#069"; d.fillText("Tokyo 東京 🏯 ғҳ", 4, 24);
    out.push(c.toDataURL());
  } catch (e) {}
  return (/iPhone|iPad|Macintosh/.test(n.userAgent) ? "i" : "a") + hash(out.join("|"), 9);
}

function model() {
  const u = navigator.userAgent, a = u.match(/Telegram-Android\/\S+ \(([^;)]+);/) || u.match(/Android [^;)]*; (?!K\))([^;)]+?)(?: Build|[;)])/), i = u.match(/(iPhone|iPad).*? OS (\d+_\d+)/);
  return a ? a[1] : i ? i[1] + " iOS " + i[2] : ["Android", "Windows", "Macintosh", "Linux"].find(x => u.includes(x)) || "0";
}
