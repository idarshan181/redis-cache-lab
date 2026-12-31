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
    for (const id of ["link-redis", "link-db"]) { $(id).textContent = "disconnected"; $(id).className = "chip wait"; }
    setTimeout(connect, 1500);
  };
}

function render({ stats, cache, products }) {
  const conn = (id, ok) => { $(id).textContent = ok ? "connected" : "disconnected"; $(id).className = "chip " + (ok ? "ok" : "wait"); };
  conn("link-redis", stats.connections.redis); conn("link-db", stats.connections.postgres);
  const r = stats.requests;
  $("count-total").textContent = r.total; $("count-ok").textContent = r.ok; $("count-failed").textContent = r.failed;
  $("count-hits").textContent = $("cache-hits").textContent = stats.cache.hits;
  $("count-misses").textContent = $("cache-misses").textContent = stats.cache.misses;
  $("cache-keys").textContent = cache.key_count;
  $("cache-memory").textContent = cache.memory.used ? (cache.memory.used / 1048576).toFixed(1) : "-";
  $("db-records").textContent = stats.database.records;
  $("db-reads").textContent = stats.database.reads; $("db-writes").textContent = stats.database.writes;
  $("query-text").textContent = stats.database.last_sql || "-";
  $("stale-alert").hidden = !stats.stale;
  if (!stats.stale && $("verdict").classList.contains("is-stale")) {
    $("verdict").classList.remove("is-stale");
    $("verdict-note").textContent = "Stale cleared · old data gone from Redis";
  }
  document.querySelectorAll("[data-mode]").forEach((b) => b.classList.toggle("is-on", b.dataset.mode === stats.cache.mode));
  document.querySelectorAll("[data-ttl]").forEach((b) => b.classList.toggle("is-on", +b.dataset.ttl === stats.cache.ttl));
  renderCards(cache.entries);
  renderRows(products);
}

function renderCards(entries) {
  const box = $("entries");
  const keys = new Set(entries.map((e) => e.key));
  box.querySelectorAll(".entry").forEach((c) => {
    if (!keys.has(c.dataset.key) && !c.classList.contains("is-leaving")) { c.classList.add("is-leaving"); setTimeout(() => { c.remove(); empty(); }, 400); }
  });
  for (const e of entries) {
    let c = [...box.children].find((x) => x.dataset && x.dataset.key === e.key && !x.classList.contains("is-leaving"));
    if (!c) {
      c = document.createElement("div"); c.className = "entry"; c.dataset.key = e.key; c.dataset.max = 0;
      c.innerHTML = `<strong>Key: ${esc(e.key.replace("cachelab:", ""))}</strong><code></code><div class="entry-ttl"></div><div class="meter"><i></i></div><div class="meter-scale"><span>0 s</span><span class="half"></span><span class="full"></span></div><div class="entry-times"></div>`;
      box.prepend(c);
    }
    c.dataset.max = Math.max(+c.dataset.max, e.ttl_seconds);
    c.querySelector("code").textContent = e.value;
    c.querySelector(".entry-ttl").textContent = `TTL: ${e.ttl_seconds}s`;
    c.querySelector(".meter i").style.width = (100 * e.ttl_seconds / c.dataset.max) + "%";
    c.querySelector(".half").textContent = Math.round(c.dataset.max / 2) + " s";
    c.querySelector(".full").textContent = c.dataset.max + " s";
    c.querySelector(".entry-times").textContent = `Created ${time(e.created_at)} · Last access ${time(e.last_accessed_at)}`;
  }
  empty();
}
const time = (t) => new Date(t * 1000).toLocaleTimeString();
const empty = () => { $("entries-none").hidden = !!$("entries").querySelector(".entry:not(.is-leaving)"); };

function renderRows(products) {
  const sig = JSON.stringify(products);
  if (sig === prevRows) return;
  const old = new Map((prevRows ? JSON.parse(prevRows) : []).map((p) => [p.id, JSON.stringify(p)]));
  $("product-body").innerHTML = products.map((p) =>
    `<tr${old.size && old.get(p.id) !== JSON.stringify(p) ? ' class="is-changed"' : ""}><td>${p.id}</td><td>${esc(p.name)}</td><td>${Number(p.price).toFixed(2)}</td><td>${esc(p.description)}</td></tr>`).join("");
  prevRows = sig;
}

// ---------- requests ----------
async function api(method, path, body) {
  const t = performance.now();
  $("last-method").textContent = method; $("last-endpoint").textContent = path;
  $("last-status").textContent = "..."; $("api-state").textContent = method + "…"; $("api-state").className = "chip";
  let res, json = {};
  try {
    res = await fetch(path, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
    json = await res.json().catch(() => ({}));
  } catch (e) { res = { ok: false, status: 0 }; json = { detail: String(e) }; }
  const ms = Math.round(performance.now() - t);
  $("last-status").textContent = res.status || "network error";
  $("last-latency").textContent = (json.response_time_ms ?? ms) + " ms";
  const src = json.source || (json.cache_status ? "postgres" : "");
  $("last-source").textContent = src ? src.toUpperCase() : "-"; $("last-source").className = "tag " + src;
  if (!res.ok) { $("api-state").textContent = "Error"; $("api-state").className = "chip err"; }
  else { $("api-state").textContent = "Idle"; $("api-state").className = "chip"; }
  ticket(method, path, res, json.response_time_ms ?? ms);
  return { ok: res.ok, status: res.status, json };
}

// the order ticket clipped to the rail: one per request
function ticket(method, path, res, ms) {
  const t = $("slip");
  $("slip-num").textContent = "#" + ++orderNo; $("slip-call").textContent = `${method} ${path}`;
  $("slip-clock").textContent = new Date().toLocaleTimeString(); $("slip-took").textContent = ms + " ms";
  $("slip-state").textContent = res.status || "network error"; $("slip-state").className = res.ok ? "" : "err";
  t.classList.remove("is-new", "is-idle"); void t.offsetWidth; t.classList.add("is-new");
}
function ticketStatus(text, cls) { $("slip-state").textContent = text; $("slip-state").className = cls; }

function history(text, kind) {
  const li = document.createElement("li"); li.className = kind;
  li.textContent = `${new Date().toLocaleTimeString()}  ${text}`;
  $("timeline").prepend(li);
  while ($("timeline").children.length > 30) $("timeline").lastChild.remove();
}

function errText(r) {
  const j = r.json;
  return j.errors ? j.errors.map((e) => `${e.field}: ${e.message}`).join("; ") : j.detail || `HTTP ${r.status}`;
}

const STOP = { client: 12.5, api: 37.5, redis: 62.5, postgres: 87.5 }; // station centres, % of the line
const calm = matchMedia("(prefers-reduced-motion: reduce)");
function animate(path, status) {
  const seq = ++reqSeq, rider = $("runner");
  $("shortcut").classList.toggle("is-on", status === "hit");
  rider.textContent = "#" + orderNo; rider.hidden = calm.matches;
  path.forEach((n, i) => setTimeout(() => {
    if (seq !== reqSeq) return;
    rider.style.left = STOP[n] + "%";
    const el = document.querySelector(`[data-node="${n}"]`);
    el.classList.add("is-lit"); el.classList.toggle("is-green", n === "redis" && status === "hit");
    if (n === "redis" || n === "postgres") glow(n === "redis" ? "col-cache" : "col-db");
  }, i * 72));
  setTimeout(() => {
    if (seq !== reqSeq) return;
    document.querySelectorAll(".stop").forEach((x) => x.classList.remove("is-lit", "is-green"));
    $("shortcut").classList.remove("is-on"); rider.hidden = true;
  }, path.length * 72 + 400);
}
function glow(id) { const p = $(id); p.classList.add("is-flashing"); setTimeout(() => p.classList.remove("is-flashing"), 320); }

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
  $("narration").textContent = FLOW[s];
  $("verdict").textContent = s.toUpperCase(); $("verdict").className = "verdict " + s + (r.json.stale ? " is-stale" : "");
  $("verdict-note").textContent = r.json.stale ? "Stale · PostgreSQL has newer data than Redis"
    : s === "hit" ? "Served from Redis · PostgreSQL not touched" : "Key was not in Redis · loaded from PostgreSQL";
  ticketStatus(r.json.stale ? "HIT (stale)" : s.toUpperCase(), s);
  $("api-state").textContent = s === "hit" ? "Cache hit" : "Cache miss";
  history(`GET /api/products → CACHE ${s.toUpperCase()}${r.json.stale ? " (stale data)" : ""}`, s);
  animate(r.json.path, s);
}

async function resetCache() {
  const r = await api("DELETE", "/api/cache");
  if (!r.ok) { history("Reset failed: " + errText(r), "error"); return; }
  $("narration").textContent = "Cache cleared"; $("verdict").textContent = "EMPTY"; $("verdict").className = "verdict";
  $("verdict-note").textContent = "Cache cleared · next GET will miss";
  history("Redis cache cleared", "write"); animate(["client", "api", "redis", "api", "client"], "clear");
}

async function fixStale() {
  const r = await api("POST", "/api/demo/fix-stale-cache");
  notice(r.ok ? "Stale cache fixed" : errText(r), !r.ok);
  history(r.ok ? "Stale cache fixed (key deleted)" : "Fix failed: " + errText(r), r.ok ? "write" : "error");
  if (!r.ok) return;
  $("narration").textContent = "Stale key deleted — next GET reloads from PostgreSQL";
  $("verdict").textContent = "EMPTY"; $("verdict").className = "verdict";
  $("verdict-note").textContent = "Key deleted · next GET will miss";
  animate(["client", "api", "redis", "api", "client"], "clear");
}

// ---------- settings ----------
let noticeTimer;
function notice(text, bad) {
  const n = $("toast"); n.textContent = text; n.className = bad ? "is-bad" : "";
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
$("ttl-other").onclick = () => { $("ttl-seconds").hidden = $("ttl-apply").hidden = false; $("ttl-seconds").focus(); };
$("ttl-apply").onclick = () => { const v = $("ttl-seconds").value; setting("/api/settings/ttl", { ttl: +v }, `TTL set to ${v} s`); };

// ---------- advanced demos ----------
document.querySelectorAll("[data-demo]").forEach((b) => b.onclick = () => {
  const el = $("demo-" + b.dataset.demo); el.hidden = !el.hidden;
  b.classList.toggle("is-on", !el.hidden);
  $("demos").hidden = !["demo-stale", "demo-stampede", "demo-lru"].some((id) => !$(id).hidden);
});
$("act-stale").onclick = async () => {
  const r = await api("POST", "/api/demo/stale-cache", { product_id: 1, new_price: 9999 });
  if (!r.ok) { $("stale-result").textContent = errText(r); history("Stale demo failed: " + errText(r), "error"); return; }
  $("stale-result").textContent = `PostgreSQL price ${r.json.postgres_product.price}, Redis still has ${r.json.redis_cached_product?.price}.`;
  history("Stale cache simulated: PostgreSQL 9999, Redis untouched", "error");
  animate(["client", "api", "postgres", "api", "client"], "write");
};
const runs = [];
async function stampede(coalesce) {
  const r = await api("POST", "/api/demo/cache-stampede", { coalesce, count: 20 });
  if (!r.ok) { $("herd-results").textContent = errText(r); history("Stampede failed: " + errText(r), "error"); return; }
  runs.unshift({ coalesce, ...r.json }); runs.length = Math.min(runs.length, 2);
  $("herd-results").innerHTML = runs.map((x) => `<div class="herd-run"><strong>${x.coalesce ? "With" : "Without"} coalescing</strong>
    <ul class="tiles"><li><strong>${x.postgres_queries}</strong>DB queries</li><li><strong>${x.served_from_shared_fetch}</strong>Served from shared fetch</li></ul>
    <div class="meter"><i style="width:${100 * x.postgres_queries / x.total_requests}%"></i></div></div>`).join("");
  $("narration").textContent = `Stampede: 20 reads on a cold cache → ${r.json.postgres_queries} PostgreSQL ${r.json.postgres_queries === 1 ? "query" : "queries"}`;
  history(`Stampede ${coalesce ? "with" : "without"} coalescing: ${r.json.postgres_queries} DB queries`, "miss");
  $("verdict").textContent = "MISS"; $("verdict").className = "verdict miss";
  $("verdict-note").textContent = `Cold cache · ${r.json.postgres_queries} PostgreSQL ${r.json.postgres_queries === 1 ? "query" : "queries"}`;
  animate(["client", "api", "redis", "api", "postgres", "api", "redis", "api", "client"], "miss");
}
$("herd-raw").onclick = () => stampede(false); $("herd-shared").onclick = () => stampede(true);

// LRU simulation, browser only
let lru = [];
function lruDraw(gone) {
  $("lru-slots").innerHTML = lru.map((k) => `<span>${k}</span>`).join("") + (gone ? `<span class="evicted">${gone}</span>` : "");
  if (gone) setTimeout(() => $("lru-slots").querySelector(".evicted")?.remove(), 450);
}
function lruPut(k) {
  lru = lru.filter((x) => x !== k); lru.push(k);   // last = most recent
  const cap = Math.min(8, Math.max(1, +$("lru-size").value || 3));
  const evicted = []; while (lru.length > cap) evicted.push(lru.shift());
  return evicted;
}
$("lru-fill").onclick = () => {
  lru = []; const out = ["a", "b", "c", "d"].flatMap((k) => lruPut("key-" + k));
  lruDraw(out.join(" ")); $("lru-note").textContent = out.length ? `Evicted ${out.join(", ")} (least recently used)` : "Nothing evicted";
};
$("lru-touch").onclick = () => {
  if (!lru.includes("key-b")) { $("lru-note").textContent = "key-b is not in the cache, insert sample keys first"; return; }
  lruPut("key-b"); const out = lruPut("key-e");
  lruDraw(out.join(" ")); $("lru-note").textContent = `Touched key-b, inserted key-e, evicted ${out.join(", ") || "nothing"}`;
};

// ---------- product dialog ----------
const dlg = $("editor"); let dlgMode = "";
const HINT = { upd: "Leave a field empty to keep its value." };
const SAMPLES = [["Ladle", 320, "Deep steel soup ladle"], ["Colander", 540, "Wide-mesh draining bowl"], ["Whisk", 180, "Balloon wire whisk"], ["Peeler", 120, "Swivel blade peeler"]];
function validate() {
  const name = $("in-name").value.trim(), price = parseFloat($("in-price").value);
  const need = { add: name && price > 0, upd: ($("in-product").value && (name || price > 0)), del: $("in-product").value };
  const bad = (dlgMode === "add" && (name.length > 255)) || ($("in-price").value !== "" && !(price > 0));
  $("editor-hint").textContent = bad ? "Price must be above 0; name up to 255 characters." : HINT[dlgMode] || "";
  $("editor-save").disabled = !need[dlgMode] || bad;
}
function openDialog(mode) {
  dlgMode = mode; $("editor-error").textContent = ""; $("in-name").value = $("in-price").value = $("in-desc").value = "";
  $("editor-title").textContent = { add: "Add record", upd: "Update record", del: "Delete record" }[mode];
  $("field-pick").hidden = mode === "add"; $("field-name").hidden = $("field-price").hidden = mode === "del"; $("field-desc").hidden = mode !== "add";
  $("editor-sample").hidden = mode !== "add";
  $("in-product").innerHTML = JSON.parse(prevRows || "[]").map((p) => `<option value="${p.id}">${p.id} · ${esc(p.name)}</option>`).join("");
  validate(); dlg.showModal();
}
["in-product", "in-name", "in-price"].forEach((id) => $(id).oninput = validate);
$("editor-sample").onclick = () => { const s = SAMPLES[Math.floor(Math.random() * SAMPLES.length)]; [$("in-name").value, $("in-price").value, $("in-desc").value] = s; validate(); };
$("editor-close").onclick = () => dlg.close();
$("editor-form").onsubmit = async (e) => {
  e.preventDefault();
  const id = $("in-product").value, name = $("in-name").value.trim(), price = $("in-price").value;
  const r = dlgMode === "add" ? await api("POST", "/api/products", { name, price: +price, description: $("in-desc").value })
    : dlgMode === "upd" ? await api("PUT", `/api/products/${id}`, { ...(name && { name }), ...(price && { price: +price }) })
    : await api("DELETE", `/api/products/${id}`);
  if (!r.ok) { $("editor-error").textContent = errText(r); history("Write failed: " + errText(r), "error"); return; }
  dlg.close();
  $("narration").textContent = FLOW[r.json.cache_status];
  ticketStatus(r.json.cache_status.toUpperCase(), "");
  history(`${{ add: "POST", upd: "PUT", del: "DELETE" }[dlgMode]} product → ${r.json.cache_status.toUpperCase()}`, "write");
  animate(r.json.path, r.json.cache_status);
};

$("act-read").onclick = getData; $("act-flush").onclick = resetCache; $("act-repair").onclick = fixStale;
$("act-create").onclick = () => openDialog("add"); $("act-change").onclick = () => openDialog("upd"); $("act-remove").onclick = () => openDialog("del");
connect();
