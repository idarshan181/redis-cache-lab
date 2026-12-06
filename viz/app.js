const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let last = null;          // last WebSocket message
let prevRows = "";
let reqSeq = 0;
let orderNo = 0;        // ticket number on the rail

// ---------- live socket ----------
function connect() {
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/live`);
  ws.onmessage = (e) => { last = JSON.parse(e.data); render(last); };
  ws.onclose = () => {
    for (const id of ["c-redis", "c-pg"]) { $(id).textContent = "disconnected"; $(id).className = "badge conn wait"; }
    setTimeout(connect, 1500);
  };
}

function render({ stats, cache, products }) {
  const conn = (id, ok) => { $(id).textContent = ok ? "connected" : "disconnected"; $(id).className = "badge conn " + (ok ? "ok" : "wait"); };
  conn("c-redis", stats.connections.redis); conn("c-pg", stats.connections.postgres);
  const r = stats.requests;
  $("s-total").textContent = r.total; $("s-ok").textContent = r.ok; $("s-failed").textContent = r.failed;
  $("s-hits").textContent = $("r-hits").textContent = stats.cache.hits;
  $("s-misses").textContent = $("r-misses").textContent = stats.cache.misses;
  $("r-keys").textContent = cache.key_count;
  $("r-mem").textContent = cache.memory.used ? (cache.memory.used / 1048576).toFixed(1) : "-";
  $("d-records").textContent = stats.database.records;
  $("d-reads").textContent = stats.database.reads; $("d-writes").textContent = stats.database.writes;
  $("sql").textContent = stats.database.last_sql || "-";
  $("stale-banner").hidden = !stats.stale;
  if (!stats.stale && $("hitmiss").classList.contains("stale")) {
    $("hitmiss").classList.remove("stale");
    $("hm-sub").textContent = "Stale cleared · old data gone from Redis";
  }
  document.querySelectorAll("[data-mode]").forEach((b) => b.classList.toggle("on", b.dataset.mode === stats.cache.mode));
  document.querySelectorAll("[data-ttl]").forEach((b) => b.classList.toggle("on", +b.dataset.ttl === stats.cache.ttl));
  renderCards(cache.entries);
  renderRows(products);
}

function renderCards(entries) {
  const box = $("cards");
  const keys = new Set(entries.map((e) => e.key));
  box.querySelectorAll(".card").forEach((c) => {
    if (!keys.has(c.dataset.key) && !c.classList.contains("out")) { c.classList.add("out"); setTimeout(() => { c.remove(); empty(); }, 400); }
  });
  for (const e of entries) {
    let c = [...box.children].find((x) => x.dataset && x.dataset.key === e.key && !x.classList.contains("out"));
    if (!c) {
      c = document.createElement("div"); c.className = "card"; c.dataset.key = e.key; c.dataset.max = 0;
      c.innerHTML = `<b>Key: ${esc(e.key.replace("cachelab:", ""))}</b><code></code><div class="ttl"></div><div class="bar"><i></i></div><div class="scale"><span>0 s</span><span class="mid"></span><span class="max"></span></div><div class="when"></div>`;
      box.prepend(c);
    }
    c.dataset.max = Math.max(+c.dataset.max, e.ttl_seconds);
    c.querySelector("code").textContent = e.value;
    c.querySelector(".ttl").textContent = `TTL: ${e.ttl_seconds}s`;
    c.querySelector(".bar i").style.width = (100 * e.ttl_seconds / c.dataset.max) + "%";
    c.querySelector(".mid").textContent = Math.round(c.dataset.max / 2) + " s";
    c.querySelector(".max").textContent = c.dataset.max + " s";
    c.querySelector(".when").textContent = `Created ${time(e.created_at)} · Last access ${time(e.last_accessed_at)}`;
  }
  empty();
}
const time = (t) => new Date(t * 1000).toLocaleTimeString();
const empty = () => { $("no-cache").hidden = !!$("cards").querySelector(".card:not(.out)"); };

function renderRows(products) {
  const sig = JSON.stringify(products);
  if (sig === prevRows) return;
  const old = new Map((prevRows ? JSON.parse(prevRows) : []).map((p) => [p.id, JSON.stringify(p)]));
  $("rows").innerHTML = products.map((p) =>
    `<tr${old.size && old.get(p.id) !== JSON.stringify(p) ? ' class="flash"' : ""}><td>${p.id}</td><td>${esc(p.name)}</td><td>${Number(p.price).toFixed(2)}</td><td>${esc(p.description)}</td></tr>`).join("");
  prevRows = sig;
}

// ---------- requests ----------
async function api(method, path, body) {
  const t = performance.now();
  $("i-method").textContent = method; $("i-endpoint").textContent = path;
  $("i-status").textContent = "..."; $("status").textContent = method + "…"; $("status").className = "badge";
  let res, json = {};
  try {
    res = await fetch(path, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
    json = await res.json().catch(() => ({}));
  } catch (e) { res = { ok: false, status: 0 }; json = { detail: String(e) }; }
  const ms = Math.round(performance.now() - t);
  $("i-status").textContent = res.status || "network error";
  $("i-latency").textContent = (json.response_time_ms ?? ms) + " ms";
  const src = json.source || (json.cache_status ? "postgres" : "");
  $("i-source").textContent = src ? src.toUpperCase() : "-"; $("i-source").className = "pill " + src;
  if (!res.ok) { $("status").textContent = "Error"; $("status").className = "badge err"; }
  else { $("status").textContent = "Idle"; $("status").className = "badge"; }
  ticket(method, path, res, json.response_time_ms ?? ms);
  return { ok: res.ok, status: res.status, json };
}

// the order ticket clipped to the rail: one per request
function ticket(method, path, res, ms) {
  const t = $("ticket");
  $("t-no").textContent = "#" + ++orderNo; $("t-req").textContent = `${method} ${path}`;
  $("t-time").textContent = new Date().toLocaleTimeString(); $("t-ms").textContent = ms + " ms";
  $("t-status").textContent = res.status || "network error"; $("t-status").className = res.ok ? "" : "err";
  t.classList.remove("fresh", "idle"); void t.offsetWidth; t.classList.add("fresh");
}
function ticketStatus(text, cls) { $("t-status").textContent = text; $("t-status").className = cls; }

function history(text, kind) {
  const li = document.createElement("li"); li.className = kind;
  li.textContent = `${new Date().toLocaleTimeString()}  ${text}`;
  $("history").prepend(li);
  while ($("history").children.length > 30) $("history").lastChild.remove();
}

function errText(r) {
  const j = r.json;
  return j.errors ? j.errors.map((e) => `${e.field}: ${e.message}`).join("; ") : j.detail || `HTTP ${r.status}`;
}

const STOP = { client: 12.5, api: 37.5, redis: 62.5, postgres: 87.5 }; // station centres, % of the line
const calm = matchMedia("(prefers-reduced-motion: reduce)");
function animate(path, status) {
  const seq = ++reqSeq, rider = $("rider");
  $("express").classList.toggle("on", status === "hit");
  rider.textContent = "#" + orderNo; rider.hidden = calm.matches;
  path.forEach((n, i) => setTimeout(() => {
    if (seq !== reqSeq) return;
    rider.style.left = STOP[n] + "%";
    const el = document.querySelector(`[data-node="${n}"]`);
    el.classList.add("lit"); el.classList.toggle("green", n === "redis" && status === "hit");
    if (n === "redis" || n === "postgres") glow("p-" + n);
  }, i * 72));
  setTimeout(() => {
    if (seq !== reqSeq) return;
    document.querySelectorAll(".node").forEach((x) => x.classList.remove("lit", "green"));
    $("express").classList.remove("on"); rider.hidden = true;
  }, path.length * 72 + 400);
}
function glow(id) { const p = $(id); p.classList.add("glow"); setTimeout(() => p.classList.remove("glow"), 320); }

const FLOW = {
  hit: "Cache HIT — served from Redis",
  miss: "Cache MISS — PostgreSQL loaded, Redis populated",
  invalidated: "Write — PostgreSQL updated, cache invalidated",
  "written-through": "Write — PostgreSQL updated, cache rewritten",
};

async function getData() {
  const r = await api("GET", "/api/products");
  if (!r.ok) { history("GET /api/products failed: " + errText(r), "error"); return; }
  const s = r.json.cache_status;
  $("flow-text").textContent = FLOW[s];
  $("hitmiss").textContent = s.toUpperCase(); $("hitmiss").className = "hitmiss " + s + (r.json.stale ? " stale" : "");
  $("hm-sub").textContent = r.json.stale ? "Stale · PostgreSQL has newer data than Redis"
    : s === "hit" ? "Served from Redis · PostgreSQL not touched" : "Key was not in Redis · loaded from PostgreSQL";
  ticketStatus(r.json.stale ? "HIT (stale)" : s.toUpperCase(), s);
  $("status").textContent = s === "hit" ? "Cache hit" : "Cache miss";
  history(`GET /api/products → CACHE ${s.toUpperCase()}${r.json.stale ? " (stale data)" : ""}`, s);
  animate(r.json.path, s);
}

async function resetCache() {
  const r = await api("DELETE", "/api/cache");
  if (!r.ok) { history("Reset failed: " + errText(r), "error"); return; }
  $("flow-text").textContent = "Cache cleared"; $("hitmiss").textContent = "EMPTY"; $("hitmiss").className = "hitmiss";
  $("hm-sub").textContent = "Cache cleared · next GET will miss";
  history("Redis cache cleared", "write"); animate(["client", "api", "redis", "api", "client"], "clear");
}

async function fixStale() {
  const r = await api("POST", "/api/demo/fix-stale-cache");
  notice(r.ok ? "Stale cache fixed" : errText(r), !r.ok);
  history(r.ok ? "Stale cache fixed (key deleted)" : "Fix failed: " + errText(r), r.ok ? "write" : "error");
  if (!r.ok) return;
  $("flow-text").textContent = "Stale key deleted — next GET reloads from PostgreSQL";
  $("hitmiss").textContent = "EMPTY"; $("hitmiss").className = "hitmiss";
  $("hm-sub").textContent = "Key deleted · next GET will miss";
  animate(["client", "api", "redis", "api", "client"], "clear");
}

// ---------- settings ----------
let noticeTimer;
function notice(text, bad) {
  const n = $("notice"); n.textContent = text; n.className = bad ? "bad" : "";
  clearTimeout(noticeTimer); noticeTimer = setTimeout(() => { n.textContent = ""; }, 4000);
}
async function setting(path, body, okText) {
  const r = await api("POST", path, body);
  notice(r.ok ? okText : errText(r), !r.ok);
  history(r.ok ? okText : "Setting failed: " + errText(r), r.ok ? "write" : "error");
}
document.querySelectorAll("[data-mode]").forEach((b) => b.onclick = () =>
  setting("/api/settings/cache-mode", { mode: b.dataset.mode }, `Mode set to ${b.dataset.mode}`));
document.querySelectorAll("[data-ttl]").forEach((b) => b.onclick = () =>
  setting("/api/settings/ttl", { ttl: +b.dataset.ttl }, `TTL set to ${b.dataset.ttl} s`));
$("ttl-custom-btn").onclick = () => { $("ttl-custom").hidden = $("ttl-set").hidden = false; $("ttl-custom").focus(); };
$("ttl-set").onclick = () => { const v = $("ttl-custom").value; setting("/api/settings/ttl", { ttl: +v }, `TTL set to ${v} s`); };

// ---------- advanced demos ----------
document.querySelectorAll("[data-demo]").forEach((b) => b.onclick = () => {
  const el = $("a-" + b.dataset.demo); el.hidden = !el.hidden;
  b.classList.toggle("on", !el.hidden);
  $("advanced").hidden = !["a-stale", "a-stampede", "a-lru"].some((id) => !$(id).hidden);
});
$("b-stale").onclick = async () => {
  const r = await api("POST", "/api/demo/stale-cache", { product_id: 1, new_price: 9999 });
  if (!r.ok) { $("stale-out").textContent = errText(r); history("Stale demo failed: " + errText(r), "error"); return; }
  $("stale-out").textContent = `PostgreSQL price ${r.json.postgres_product.price}, Redis still has ${r.json.redis_cached_product?.price}.`;
  history("Stale cache simulated: PostgreSQL 9999, Redis untouched", "error");
  animate(["client", "api", "postgres", "api", "client"], "write");
};
const runs = [];
async function stampede(coalesce) {
  const r = await api("POST", "/api/demo/cache-stampede", { coalesce, count: 20 });
  if (!r.ok) { $("st-runs").textContent = errText(r); history("Stampede failed: " + errText(r), "error"); return; }
  runs.unshift({ coalesce, ...r.json }); runs.length = Math.min(runs.length, 2);
  $("st-runs").innerHTML = runs.map((x) => `<div class="run"><b>${x.coalesce ? "With" : "Without"} coalescing</b>
    <div class="nums"><div><b>${x.postgres_queries}</b>DB queries</div><div><b>${x.served_from_shared_fetch}</b>Served from shared fetch</div></div>
    <div class="bar"><i style="width:${100 * x.postgres_queries / x.total_requests}%"></i></div></div>`).join("");
  $("flow-text").textContent = `Stampede: 20 reads on a cold cache → ${r.json.postgres_queries} PostgreSQL ${r.json.postgres_queries === 1 ? "query" : "queries"}`;
  history(`Stampede ${coalesce ? "with" : "without"} coalescing: ${r.json.postgres_queries} DB queries`, "miss");
  $("hitmiss").textContent = "MISS"; $("hitmiss").className = "hitmiss miss";
  $("hm-sub").textContent = `Cold cache · ${r.json.postgres_queries} PostgreSQL ${r.json.postgres_queries === 1 ? "query" : "queries"}`;
  animate(["client", "api", "redis", "api", "postgres", "api", "redis", "api", "client"], "miss");
}
$("b-st0").onclick = () => stampede(false); $("b-st1").onclick = () => stampede(true);

// LRU simulation, browser only
let lru = [];
function lruDraw(gone) {
  $("lru-bar").innerHTML = lru.map((k) => `<span>${k}</span>`).join("") + (gone ? `<span class="gone">${gone}</span>` : "");
  if (gone) setTimeout(() => $("lru-bar").querySelector(".gone")?.remove(), 450);
}
function lruPut(k) {
  lru = lru.filter((x) => x !== k); lru.push(k);   // last = most recent
  const cap = Math.min(8, Math.max(1, +$("lru-cap").value || 3));
  const evicted = []; while (lru.length > cap) evicted.push(lru.shift());
  return evicted;
}
$("b-lru-ins").onclick = () => {
  lru = []; const out = ["a", "b", "c", "d"].flatMap((k) => lruPut("key-" + k));
  lruDraw(out.join(" ")); $("lru-msg").textContent = out.length ? `Evicted ${out.join(", ")} (least recently used)` : "Nothing evicted";
};
$("b-lru-acc").onclick = () => {
  if (!lru.includes("key-b")) { $("lru-msg").textContent = "key-b is not in the cache, insert sample keys first"; return; }
  lruPut("key-b"); const out = lruPut("key-e");
  lruDraw(out.join(" ")); $("lru-msg").textContent = `Touched key-b, inserted key-e, evicted ${out.join(", ") || "nothing"}`;
};

// ---------- product dialog ----------
const dlg = $("dlg"); let dlgMode = "";
const HINT = { upd: "Leave a field empty to keep its value." };
const SAMPLES = [["Speaker", 950, "Bluetooth speaker"], ["Dock", 3100, "USB-C docking station"], ["Lamp", 640, "LED desk lamp"], ["Cable", 120, "Braided USB cable"]];
function validate() {
  const name = $("f-name").value.trim(), price = parseFloat($("f-price").value);
  const need = { add: name && price > 0, upd: ($("f-id").value && (name || price > 0)), del: $("f-id").value };
  const bad = (dlgMode === "add" && (name.length > 255)) || ($("f-price").value !== "" && !(price > 0));
  $("dlg-hint").textContent = bad ? "Price must be above 0; name up to 255 characters." : HINT[dlgMode] || "";
  $("f-save").disabled = !need[dlgMode] || bad;
}
function openDialog(mode) {
  dlgMode = mode; $("dlg-err").textContent = ""; $("f-name").value = $("f-price").value = $("f-desc").value = "";
  $("dlg-title").textContent = { add: "Add record", upd: "Update record", del: "Delete record" }[mode];
  $("l-id").hidden = mode === "add"; $("l-name").hidden = $("l-price").hidden = mode === "del"; $("l-desc").hidden = mode !== "add";
  $("f-sample").hidden = mode !== "add";
  $("f-id").innerHTML = JSON.parse(prevRows || "[]").map((p) => `<option value="${p.id}">${p.id} · ${esc(p.name)}</option>`).join("");
  validate(); dlg.showModal();
}
["f-id", "f-name", "f-price"].forEach((id) => $(id).oninput = validate);
$("f-sample").onclick = () => { const s = SAMPLES[Math.floor(Math.random() * SAMPLES.length)]; [$("f-name").value, $("f-price").value, $("f-desc").value] = s; validate(); };
$("f-cancel").onclick = () => dlg.close();
$("dlg-form").onsubmit = async (e) => {
  e.preventDefault();
  const id = $("f-id").value, name = $("f-name").value.trim(), price = $("f-price").value;
  const r = dlgMode === "add" ? await api("POST", "/api/products", { name, price: +price, description: $("f-desc").value })
    : dlgMode === "upd" ? await api("PUT", `/api/products/${id}`, { ...(name && { name }), ...(price && { price: +price }) })
    : await api("DELETE", `/api/products/${id}`);
  if (!r.ok) { $("dlg-err").textContent = errText(r); history("Write failed: " + errText(r), "error"); return; }
  dlg.close();
  $("flow-text").textContent = FLOW[r.json.cache_status];
  ticketStatus(r.json.cache_status.toUpperCase(), "");
  history(`${{ add: "POST", upd: "PUT", del: "DELETE" }[dlgMode]} product → ${r.json.cache_status.toUpperCase()}`, "write");
  animate(r.json.path, r.json.cache_status);
};

$("b-get").onclick = getData; $("b-reset").onclick = resetCache; $("b-fix").onclick = fixStale;
$("b-add").onclick = () => openDialog("add"); $("b-upd").onclick = () => openDialog("upd"); $("b-del").onclick = () => openDialog("del");
connect();
