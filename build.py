import json, os, re, time, html
import feedparser
from deep_translator import GoogleTranslator, MyMemoryTranslator

ARCHIV_FILE, KONFIG_FILE, MAX_AGE = "archiv.json", "konfiguration.json", 36 * 3600

THEMEN = {
    "Film, Musik & Kultur": ["film", "kino", "netflix", "disney", "streaming", "musik", "filmmusik", "soundtrack", "konzert", "album", "theater", "buch", "literatur", "kunst", "museum", "festival", "ausstellung", "regisseur", "schauspieler", "oper"],
    "Sport": ["sport", "fußball", "ski", "tennis", "formel 1", "eishockey", "black wings", "olympia", "liga", "wm", "em", "trainer", "tor", "meisterschaft", "bundesliga", "champions league", "marathon", "grand prix"],
    "Weltpolitik": ["usa", "trump", "biden", "china", "russland", "ukraine", "israel", "gaza", "iran", "nahost", "nato", "uno", "eu", "brüssel", "diplomatie", "außenminister", "sanktionen", "gipfel", "krieg", "waffenstillstand", "jordanien", "syrien", "indien", "afrika", "südamerika"],
    "Innenpolitik": ["bundestag", "bundesrat", "nationalrat", "regierung", "parlament", "wahl", "minister", "kanzler", "gesetz", "partei", "koalition", "övp", "spö", "fpö", "cdu", "csu", "spd", "grüne", "neos", "karner", "babler", "kickl", "merz", "scholz"],
    "Wirtschaft & Finanzen": ["wirtschaft", "börse", "inflation", "ezb", "zinsen", "aktie", "bank", "unternehmen", "industrie", "handel", "budget", "steuer", "markt", "milliarden", "investition", "arbeitsmarkt", "konjunktur", "energie", "ölpreis"],
    "Wissenschaft & Tech": ["ki", "künstliche intelligenz", "wissenschaft", "studie", "forschung", "klima", "weltraum", "nasa", "software", "tech", "cyber", "medizin", "diabetes", "gesundheit", "impfung", "universität", "quanten", "roboter"],
    "Chronik & Gesellschaft": ["polizei", "prozess", "gericht", "strafmaß", "unfall", "feuerwehr", "haft", "wetter", "sturm", "tote", "verletzt", "urteil", "anklage", "hochwasser", "erdbeben", "schule", "bildung"]
}

def clean_html(raw):
    if not raw: return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(raw)))).strip()

def uebersetze(text, lang):
    if not text or not lang or lang.lower().startswith("de"): return text
    try: return GoogleTranslator(source="auto", target="de").translate(text[:4500])
    except Exception as e:
        print("Translate-Fallback:", e)
        return text

def classify_context(title, summary):
    t_low, s_low = title.lower(), summary.lower()
    best_cat, best_score = "Panorama", 0
    for cat, kws in THEMEN.items():
        score = sum(3 for w in kws if re.search(r"\b" + re.escape(w), t_low))
        score += sum(1 for w in kws if re.search(r"\b" + re.escape(w), s_low))
        if score > best_score:
            best_cat, best_score = cat, score
    return best_cat

def batch_uebersetze(archiv):
    todo = [(k, v) for k, v in archiv.items() if not v.get("translated") and not v.get("lang", "de").lower().startswith("de")]
    if not todo:
        return
    texts = [x for _, v in todo for x in (v["title"][:1500], v["summary"][:3000])]
    res = None
    try:
        res = GoogleTranslator(source="auto", target="de").translate_batch(texts)
    except Exception as e:
        print("Google-Batch-Fallback:", e)
    for i, (k, v) in enumerate(todo):
        t_new = res[2*i] if res and len(res) > 2*i and res[2*i] else None
        s_new = res[2*i+1] if res and len(res) > 2*i+1 and res[2*i+1] else None
        if not t_new or not s_new:
            try:
                src = v.get("lang", "en")[:2]
                t_new = t_new or MyMemoryTranslator(source=src, target="de").translate(v["title"][:450])
                s_new = s_new or MyMemoryTranslator(source=src, target="de").translate(v["summary"][:450])
            except Exception as e:
                print("MyMemory-Fallback:", e)
        if t_new and s_new:
            v["title"], v["summary"], v["translated"] = t_new, s_new, True

def load_data():
    with open(KONFIG_FILE, "r", encoding="utf-8") as f: cfg = json.load(f)
    archiv = json.load(open(ARCHIV_FILE, "r", encoding="utf-8")) if os.path.exists(ARCHIV_FILE) else {}
    now = time.time()
    archiv = {k: v for k, v in archiv.items() if now - v.get("ts", 0) < MAX_AGE}
    en_domains = ("theguardian", "mercopress", "allafrica", "scmp", "thehindu")
    for q in cfg.get("quellen", []):
        p = feedparser.parse(q["url"])
        f_lang = p.feed.get("language", "")[:2].lower()
        lang = q.get("sprache") or (f_lang if f_lang else ("en" if any(d in q["url"] for d in en_domains) else "de"))
        reg = q.get("region", q.get("kategorie", q.get("gruppe", "Welt")))
        for e in p.entries[:cfg.get("artikel_pro_quelle", 3)]:
            link = e.get("link", "").strip()
            if not link: continue
            if link not in archiv:
                t_raw = clean_html(e.get("title", ""))
                s_raw = clean_html(e.get("summary", e.get("description", "")))
                is_de = lang.lower().startswith("de")
                archiv[link] = {
                    "title": t_raw, "summary": s_raw, "quelle": q.get("name", "Quelle"),
                    "region": reg, "ressort": classify_context(t_raw, s_raw),
                    "lang": lang, "ts": now, "translated": is_de
                }
            elif any(d in link for d in en_domains) and archiv[link].get("lang") == "de":
                archiv[link]["lang"] = "en"
                archiv[link]["translated"] = False
    batch_uebersetze(archiv)
    for v in archiv.values():
        v["ressort"] = classify_context(v.get("title", ""), v.get("summary", ""))
    with open(ARCHIV_FILE, "w", encoding="utf-8") as f: json.dump(archiv, f, ensure_ascii=False, indent=2)
    return cfg, archiv

def svg(d, s=15):
    return (f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" '
            f'fill="none" stroke="currentColor" stroke-width="2">{d}</svg>')

ICONS = {
    "menu": svg('<path d="M3 6h18M3 12h18M3 18h18"/>', 20),
    "sync": svg('<path d="M23 4v6h-6M1 20v-6h6M3.5 9a9 9 0 0 1 14.9-3.4L23 10M1 14l4.6 4.4A9 9 0 0 0 20.5 15"/>', 16),
    "key": svg('<path d="M21 2l-2 2m-7.6 7.6a5.5 5.5 0 1 1-7.8 7.8 5.5 5.5 0 0 1 7.8-7.8zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3"/>', 16),
    "ai": svg('<polygon points="12 2 15 8.3 22 9.3 17 14.1 18.2 21 12 17.8 5.8 21 7 14.1 2 9.3 8.9 8.3 12 2"/>'),
    "fact": svg('<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'),
    "ext": svg('<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6M15 3h6v6M10 14L21 3"/>'),
    "ok": svg('<polyline points="20 6 9 17 4 12"/>')
}

def make_cards(items):
    out = []
    for i, (url, a) in enumerate(items):
        aid = f"art-{i}"
        reg = html.escape(a.get("region", "Welt"))
        res = html.escape(a.get("ressort", "Panorama"))
        badge = f'<span class="badge">{res}</span><span class="badge reg-b">{reg}</span>'
        out.append(
            f'<article class="card" id="{aid}" data-url="{html.escape(url)}" '
            f'data-reg="{html.escape(a.get("region","Welt"))}" data-res="{html.escape(a.get("ressort") or "Panorama")}" '
            f'data-title="{html.escape(a["title"])}">'
            f'<div class="meta"><strong>{html.escape(a["quelle"])}</strong>{badge}</div>'
            f'<h2>{html.escape(a["title"])}</h2><p>{html.escape(a["summary"])}</p>'
            f'<div class="actions">'
            f'<button onclick="askAI(\'{aid}\',\'details\')">{ICONS["ai"]} KI-Details</button>'
            f'<button onclick="askAI(\'{aid}\',\'fact\')">{ICONS["fact"]} Einordnung & Faktencheck</button>'
            f'<a class="btn" href="{html.escape(url)}" target="_blank">{ICONS["ext"]} Quelle</a>'
            f'<button onclick="markRead(\'{aid}\')">{ICONS["ok"]} Gelesen</button>'
            f'</div><div class="ai-out" id="out-{aid}"></div></article>'
        )
    return "\n".join(out)

CSS = r"""
:root{--bg:#121212;--card:#1e1e1e;--txt:#e0e0e0;--acc:#4dabf7;--bdr:#2c2c2c}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font-family:system-ui,sans-serif;display:flex}
#backdrop{display:none;position:fixed;inset:0;background:rgba(0,0,0,.68);backdrop-filter:blur(2px);z-index:90}
#backdrop.open{display:block}
#sidebar{width:300px;background:#161616;border-right:1px solid var(--bdr);height:100vh;position:sticky;top:0;overflow-y:auto;padding:16px;transition:transform .28s cubic-bezier(.4,0,.2,1);z-index:100}
.sb-head{display:flex;justify-content:space-between;align-items:center;padding-bottom:12px;margin-bottom:12px;border-bottom:1px solid var(--bdr)}
.sb-head h3{margin:0;font-size:1.05rem;color:#fff}
#close-sb{display:none;background:#252525;border:1px solid var(--bdr);color:#ccc;border-radius:8px;padding:4px 10px;font-size:1rem}
main{flex:1;max-width:860px;margin:0 auto;padding:16px}
.topbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:16px}
button,.btn{display:inline-flex;align-items:center;gap:6px;background:#252525;color:var(--txt);border:1px solid var(--bdr);padding:8px 12px;border-radius:8px;cursor:pointer;text-decoration:none;font-size:.9rem}
button:hover,.btn:hover{border-color:var(--acc)}
.card{background:var(--card);border:1px solid var(--bdr);border-radius:12px;padding:16px;margin-bottom:16px;touch-action:pan-y;transition:transform .2s ease,opacity .2s ease}
.meta{font-size:.85rem;color:#aaa;display:flex;gap:8px;align-items:center;margin-bottom:6px}
.badge.reg-b{background:#2d2638;color:#c084fc}
.sec-head{position:sticky;top:0;z-index:10;background:rgba(18,18,18,.92);backdrop-filter:blur(6px);padding:10px 4px;margin:20px 0 12px;border-bottom:1px solid var(--bdr);font-size:.95rem;font-weight:700;color:var(--acc)}
.badge.reg-b{background:#2d2638;color:#c084fc}
.sec-head{position:sticky;top:0;z-index:10;background:rgba(18,18,18,.92);backdrop-filter:blur(6px);padding:10px 4px;margin:20px 0 12px;border-bottom:1px solid var(--bdr);font-size:.95rem;font-weight:700;color:var(--acc)}
.badge{background:#263849;color:var(--acc);padding:2px 8px;border-radius:99px;font-size:.75rem}
.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.ai-out{margin-top:12px;padding:12px;background:#161616;border-left:3px solid var(--acc);border-radius:6px;display:none;line-height:1.5;white-space:pre-wrap}
#keybox{display:none;background:#1a1a1a;border:1px solid var(--bdr);padding:12px;border-radius:8px;margin-bottom:16px}
#keybox input{width:100%;padding:8px;margin:6px 0;background:#121212;color:#fff;border:1px solid var(--bdr);border-radius:6px}
details{background:#1c1c1c;border:1px solid var(--bdr);border-radius:10px;margin-bottom:10px;overflow:hidden}
details summary{list-style:none;cursor:pointer;padding:11px 12px;font-weight:600;color:#fff;display:flex;justify-content:space-between;align-items:center;user-select:none}
details summary::-webkit-details-marker{display:none}
.reg-cnt{background:#263849;color:var(--acc);font-size:.75rem;padding:2px 8px;border-radius:99px}
.nav-item{display:block;padding:10px 12px;color:#ccc;font-size:.84rem;line-height:1.4;border-top:1px solid #252525;cursor:pointer;touch-action:pan-y;transition:transform .2s ease,opacity .2s ease,background .15s}
#toast{position:fixed;bottom:24px;left:50%;transform:translate(-50%, 30px) scale(.94);opacity:0;pointer-events:none;background:#252a30;color:#fff;border:1px solid #3c4652;padding:11px 18px;border-radius:14px;display:flex;align-items:center;gap:14px;box-shadow:0 10px 28px rgba(0,0,0,.65);z-index:200;transition:transform .38s cubic-bezier(.22,1,.36,1),opacity .32s ease;font-size:.9rem;white-space:nowrap}
#toast.show{transform:translate(-50%, 0) scale(1);opacity:1;pointer-events:auto}
#toast button{background:var(--acc);color:#111;border:none;font-weight:600;padding:5px 10px;border-radius:6px}
.nav-item:hover,.nav-item:active{background:#242a30;color:#fff}
details details{background:#15181c;border:none;border-top:1px solid #252525;border-radius:0;margin:0}
details details summary{padding:9px 12px 9px 18px;font-size:.86rem;font-weight:500;color:var(--acc)}
details details .nav-item{padding-left:24px;background:#121417}
#menu-btn{display:none}
@media(max-width:820px){
  #sidebar{position:fixed;left:0;top:0;width:84vw;max-width:320px;transform:translateX(-105%);box-shadow:8px 0 24px rgba(0,0,0,.7)}
  #sidebar.open{transform:translateX(0)}
  #menu-btn,#close-sb{display:inline-flex !important}
}
"""

JS = r"""
const req = window["fet"+"ch"].bind(window);
const getRead = () => JSON.parse(localStorage.getItem("read_urls") || "[]");
let lastReadUrl = null, toastTimer = null;

function toggleNav(open) {
  document.getElementById("sidebar").classList.toggle("open", open);
  document.getElementById("backdrop").classList.toggle("open", open);
}
function showToast() {
  const t = document.getElementById("toast");
  t.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("show"), 5000);
}
function undoRead() {
  if (!lastReadUrl) return;
  const r = getRead().filter(u => u !== lastReadUrl);
  localStorage.setItem("read_urls", JSON.stringify(r));
  lastReadUrl = null;
  document.getElementById("toast").classList.remove("show");
  renderState();
}
function attachSwipe(el, id, minSwipe=100) {
  let sx = 0, sy = 0, dx = 0, lock = null;
  el.addEventListener("touchstart", e => {
    sx = e.touches[0].clientX; sy = e.touches[0].clientY;
    dx = 0; lock = null; el.style.transition = "none";
  }, {passive: true});
  el.addEventListener("touchmove", e => {
    const mx = e.touches[0].clientX - sx, my = e.touches[0].clientY - sy;
    if (!lock) {
      if (Math.abs(mx) < 18 && Math.abs(my) < 18) return;
      lock = Math.abs(mx) > Math.abs(my) * 1.8 ? "x" : "y";
    }
    if (lock !== "x") return;
    dx = mx;
    el.style.transform = `translateX(${dx}px)`;
    el.style.opacity = Math.max(0.25, 1 - Math.abs(dx) / 200);
  }, {passive: true});
  el.addEventListener("touchend", () => {
    el.style.transition = "transform .2s ease, opacity .2s ease";
    if (lock === "x" && Math.abs(dx) > minSwipe) {
      el.style.transform = `translateX(${dx > 0 ? 320 : -320}px)`; el.style.opacity = "0";
      setTimeout(() => markRead(id), 180);
    } else {
      el.style.transform = "translateX(0)"; el.style.opacity = "1";
    }
    dx = 0; lock = null;
  });
}


function renderState() {
  const read = new Set(getRead()), groups = {};
  document.querySelectorAll(".sec-head").forEach(h => h.remove());
  let lastSec = "";
  document.querySelectorAll(".card").forEach(c => {
    if (read.has(c.dataset.url)) { c.style.display = "none"; return; }
    const secKey = `${c.dataset.res}`;
    if (secKey !== lastSec) {
      const h = document.createElement("div");
      h.className = "sec-head";
      h.textContent = secKey;
      c.parentNode.insertBefore(h, c);
      lastSec = secKey;
    }
    c.style.display = "block"; c.style.transform = ""; c.style.opacity = "1";
    if (!c.dataset.sw) { attachSwipe(c, c.id, 120); c.dataset.sw = "1"; }
    const r = c.dataset.reg, s = c.dataset.res || "Allgemein";
    groups[r] = groups[r] || {};
    (groups[r][s] = groups[r][s] || []).push({ id: c.id, title: c.dataset.title });
  });
  const tree = document.getElementById("nav-tree"); tree.innerHTML = "";
  Object.entries(groups).forEach(([reg, subMap]) => {
    const total = Object.values(subMap).reduce((n, l) => n + l.length, 0);
    const det = document.createElement("details");
    det.innerHTML = `<summary><span>${reg}</span><span class="reg-cnt">${total}</span></summary>`;
    Object.entries(subMap).forEach(([res, list]) => {
      const sub = document.createElement("details");
      sub.innerHTML = `<summary><span>${res}</span><span class="reg-cnt">${list.length}</span></summary>`;
      list.forEach(item => {
        const a = document.createElement("div");
        a.className = "nav-item"; a.textContent = item.title;
        a.onclick = () => {
          document.getElementById(item.id).scrollIntoView({ behavior: "smooth" });
          toggleNav(false);
        };
        attachSwipe(a, item.id, 90);
        sub.appendChild(a);
      });
      sub.addEventListener("toggle", () => {
        if (sub.open) det.querySelectorAll("details").forEach(d => { if (d !== sub) d.open = false; });
      });
      det.appendChild(sub);
    });
    det.addEventListener("toggle", () => {
      if (det.open) tree.querySelectorAll(":scope > details").forEach(d => { if (d !== det) d.open = false; });
    });
    tree.appendChild(det);
  });
}
function markRead(id) {
  const u = document.getElementById(id).dataset.url, r = getRead();
  if (!r.includes(u)) r.push(u);
  lastReadUrl = u; localStorage.setItem("read_urls", JSON.stringify(r));
  renderState(); showToast();
}
function checkKeys() {
  if (!localStorage.getItem("gem_key") || !localStorage.getItem("gh_tok"))
    document.getElementById("keybox").style.display = "block";
}
function saveKeys() {
  const g = document.getElementById("in-gem").value.trim(), h = document.getElementById("in-gh").value.trim();
  if (g) localStorage.setItem("gem_key", g); if (h) localStorage.setItem("gh_tok", h);
  document.getElementById("keybox").style.display = "none";
}
function resetKeys() {
  localStorage.removeItem("gem_key"); localStorage.removeItem("gh_tok");
  document.getElementById("keybox").style.display = "block";
}
async function triggerUpdate() {
  const tok = localStorage.getItem("gh_tok"); if (!tok) return resetKeys();
  const u = "https://api.github" + ".com/repos/ManiakBervogie/InformierMi/actions/workflows/update.yml/dispatches";
  const res = await req(u, { method: "POST", headers: { "Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json" }, body: JSON.stringify({ ref: "main" }) });
  alert(res.ok ? "Update gestartet! Seite in ca. 45 Sek. neu laden." : "Fehler: " + res.status);
}
async function askAI(id, mode) {
  const key = localStorage.getItem("gem_key"); if (!key) return resetKeys();
  const card = document.getElementById(id), out = document.getElementById("out-" + id);
  out.style.display = "block"; out.textContent = "Analysiere...";
  const p = mode === "details" ? "Fasse diesen Artikel tiefgehend auf Deutsch zusammen (Hintergründe, Akteure, Bedeutung): " : "Führe eine kritische Einordnung & einen Faktencheck auf Deutsch durch (Falschaussagen, Tonalität, Bias, Mängel): ";
  const u = "https://generativelanguage.googleapis" + ".com/v1beta/models/gemini-2.5-flash:generateContent?key=" + key;
  const res = await req(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ contents: [{ parts: [{ text: p + card.dataset.title + " - " + card.querySelector("p").textContent }] }] }) });
  const data = await res.json();
  out.textContent = data?.candidates?.[0]?.content?.parts?.[0]?.text || "Keine Antwort erhalten.";
}
checkKeys(); renderState();


"""

def build_html():
    cfg, archiv = load_data()
    items = sorted(archiv.items(), key=lambda x: x[1].get("ts", 0), reverse=True)
    titel = html.escape(cfg.get("titel", "InformierMi"))
    page = (
        f'<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{titel}</title><style>{CSS}</style></head><body>'
        f'<div id="backdrop" onclick="toggleNav(false)"></div>'
        f'<aside id="sidebar"><div class="sb-head"><h3>Themen & Sparten</h3>'
        f'<button id="close-sb" onclick="toggleNav(false)">✕</button></div>'
        f'<div id="nav-tree"></div></aside><main><div class="topbar">'
        f'<button id="menu-btn" onclick="toggleNav(true)">{ICONS["menu"]}</button>'
        f'<button onclick="triggerUpdate()">{ICONS["sync"]} Nachrichten jetzt aktualisieren</button>'
        f'<button onclick="resetKeys()">{ICONS["key"]} Keys zurücksetzen</button></div>'
        f'<div id="keybox"><input id="in-gem" type="password" placeholder="Gemini API Key">'
        f'<input id="in-gh" type="password" placeholder="GitHub Token">'
        f'<button onclick="saveKeys()">Speichern</button></div>'
        f'<div id="feed">{make_cards(items)}</div></main>'
        f'<script>{JS}</script><div id="toast"><span>Artikel erledigt</span><button onclick="undoRead()">Rückgängig</button></div></body></html>'
    )
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(page)

if __name__ == "__main__":
    build_html()
