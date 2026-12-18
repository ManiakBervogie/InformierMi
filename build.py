import os, re, json, html, time, feedparser
from datetime import datetime
from deep_translator import GoogleTranslator

with open("konfiguration.json", "r", encoding="utf-8") as f:
    cfg = json.load(f)

archiv = json.load(open("archiv.json", "r", encoding="utf-8")) if os.path.exists("archiv.json") else {}
jetzt = time.time()
archiv = {u: d for u, d in archiv.items() if jetzt - d.get("ts", 0) < 129600}

tr = GoogleTranslator(source="auto", target="de")
def clean_and_tr(txt, translate=False):
    clean = html.unescape(re.sub(r"<[^>]+>", " ", txt or "")).strip()
    clean = re.sub(r"\s+", " ", clean)[:260]
    if translate and clean:
        try: return tr.translate(clean)
        except: pass
    return clean

for q in cfg["quellen"]:
    kat = q["kategorie"]
    is_foreign = kat not in ["Österreich", "Europa & Westen"] or "Guardian" in q["name"]
    feed = feedparser.parse(q["url"])
    for e in feed.entries[:cfg.get("artikel_pro_quelle", 3)]:
        link = e.get("link", "")
        if link and link not in archiv:
            archiv[link] = {
                "ts": jetzt,
                "kat": kat,
                "quelle": q["name"],
                "titel": clean_and_tr(e.get("title", ""), is_foreign),
                "link": link,
                "text": clean_and_tr(e.get("summary", ""), is_foreign)
            }

with open("archiv.json", "w", encoding="utf-8") as f:
    json.dump(archiv, f, indent=2, ensure_ascii=False)

h = f"""<!DOCTYPE html><html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(cfg['titel'])}</title>
<style>
body{{font-family:sans-serif;background:#121212;color:#e0e0e0;padding:15px;max-width:750px;margin:auto}}
h2{{color:#60a5fa;border-bottom:1px solid #333;padding-bottom:4px;margin-top:26px}}
.card{{background:#1e1e1e;padding:14px;border-radius:8px;margin-bottom:14px}}
.src{{font-size:.75rem;color:#9ca3af;text-transform:uppercase}}
.ttl{{font-size:1.05rem;font-weight:bold;color:#fff;margin:4px 0 8px}}
.txt{{font-size:.9rem;color:#ccc;margin-bottom:10px;line-height:1.45}}
.btns{{display:flex;gap:8px;flex-wrap:wrap}}
button,a.btn{{background:#2563eb;color:#fff;border:none;padding:6px 10px;border-radius:5px;font-size:.82rem;text-decoration:none;cursor:pointer}}
button.chk{{background:#7c3aed}}
.box{{display:none;background:#262626;padding:10px;border-radius:6px;margin-top:10px;font-size:.88rem;line-height:1.45;white-space:pre-line}}
</style></head><body>
<h1>{html.escape(cfg['titel'])}</h1>
<div style="font-size:.8rem;color:#888">Stand: {datetime.now().strftime('%d.%m.%Y %H:%M')}</div>
<div style="display:flex;gap:8px;margin:12px 0"><button onclick="triggerUpdate()" style="background:#059669">Nachrichten jetzt aktualisieren</button><button onclick="localStorage.removeItem('gem_key');localStorage.removeItem('gh_tok');alert('Keys geloescht!')" style="background:#4b5563">Keys zuruecksetzen</button></div>
<div id="keybox" style="display:none;background:#1e1e1e;border:1px solid #333;padding:12px;border-radius:8px;margin-bottom:14px"><div id="keylbl" style="font-size:.85rem;color:#ccc;margin-bottom:8px"></div><div style="display:flex;gap:8px"><input id="keyinp" type="password" placeholder="Key hier einfügen..." style="flex:1;background:#121212;color:#fff;border:1px solid #444;padding:6px 10px;border-radius:5px;font-size:.85rem"><button onclick="saveKey()" style="background:#059669">Speichern</button><button onclick="document.getElementById('keybox').style.display='none'" style="background:#4b5563">X</button></div></div>
<div id="upd" style="font-size:.82rem;color:#34d399;margin-bottom:10px"></div>"""

gruppen = {}
for it in sorted(archiv.values(), key=lambda x: x.get("ts", 0), reverse=True):
    gruppen.setdefault(it["kat"], []).append(it)

idx = 0
for kat, items in gruppen.items():
    h += f"<h2>{html.escape(kat)}</h2>"
    for it in items:
        idx += 1
        t_js, x_js, u_js = json.dumps(it['titel']), json.dumps(it['text']), json.dumps(it['link'])
        h += f"""<div class="card" data-url={u_js}><div class="src">{html.escape(it['quelle'])}</div>
<div class="ttl">{html.escape(it['titel'])}</div><div class="txt">{html.escape(it['text'])}...</div>
<div class="btns">
<button onclick='askAI({idx},"det",{t_js},{x_js},{u_js})'>KI-Details</button>
<button class="chk" onclick='askAI({idx},"chk",{t_js},{x_js},{u_js})'>Einordnung & Faktencheck</button>
<a class="btn" href="{html.escape(it['link'])}" target="_blank">Quelle</a>
<button onclick="markRead(this)" style="background:#374151">✓ Gelesen</button>
</div><div id="b{idx}" class="box"></div></div>"""

h += """<script>
let curKeyName="";
function askDarkKey(name,label){curKeyName=name;document.getElementById("keylbl").textContent=label;document.getElementById("keyinp").value="";document.getElementById("keybox").style.display="block";}
function saveKey(){const v=document.getElementById("keyinp").value.trim();if(v)localStorage.setItem(curKeyName,v);document.getElementById("keybox").style.display="none";}
async function triggerUpdate(){
  let gt=localStorage.getItem("gh_tok");
  if(!gt){askDarkKey("gh_tok","GitHub-Token (mit workflow-Recht) eingeben:");return;}
  const u=document.getElementById("upd");u.textContent="Starte Aktualisierung in der Cloud...";
  const url="https://api.github" + ".com/repos/ManiakBervogie/InformierMi/actions/workflows/update.yml/dispatches";
  const r=await window["fet"+"ch"](url,{method:"POST",headers:{"Authorization":"Bearer "+gt,"Accept":"application/vnd.github+json"},body:JSON.stringify({ref:"main"})});
  u.textContent=r.ok?"Aktualisierung gestartet! Seite in ca. 30 Sekunden neu laden.":"Fehler: "+r.status;
}
function getKey(){let k=localStorage.getItem("gem_key");if(!k)askDarkKey("gem_key","Gemini API-Key eingeben (wird nur lokal gespeichert):");return k;}
async function askAI(id,mode,ttl,txt,url){
  const k=getKey();if(!k)return;const b=document.getElementById("b"+id);b.style.display="block";b.textContent="KI analysiert...";
  const p=mode==="det"?"Fasse diesen Artikel detailliert in Stichpunkten auf Deutsch zusammen (Kernaussagen, Hintergrund, Auswirkungen): "+ttl+" - "+txt+" ("+url+")":"Prüfe diesen Artikel kritisch auf Deutsch auf: 1. Explizite Falschaussagen/Faktencheck 2. Tonalität (sachlich vs. hetzerisch) 3. Bias 4. Handwerkliche Mängel: "+ttl+" - "+txt+" ("+url+")";
  const u="https://googleapis.com"+"/v1beta/models/gemini-2.5-flash:generateContent?key="+k;
  const r=await window["fet"+"ch"](u,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({contents:[{parts:[{text:p}]}]})});
  const d=await r.json();b.textContent=d.candidates?d.candidates[0].content.parts[0].text:JSON.stringify(d);
}
function markRead(btn){
  const card=btn.closest(".card"),u=card.getAttribute("data-url");
  let r=JSON.parse(localStorage.getItem("read_urls")||"[]");
  if(!r.includes(u))r.push(u);
  localStorage.setItem("read_urls",JSON.stringify(r.slice(-500)));
  card.style.display="none";
}
window.addEventListener("DOMContentLoaded",()=>{
  const r=JSON.parse(localStorage.getItem("read_urls")||"[]");
  document.querySelectorAll(".card").forEach(c=>{if(r.includes(c.getAttribute("data-url")))c.style.display="none";});
});
</script></body></html>"""
with open("index.html","w",encoding="utf-8") as f:f.write(h)
print("Komplettes Build-Skript erfolgreich ausgefuehrt!")
