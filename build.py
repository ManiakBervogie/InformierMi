import json, html, feedparser
from datetime import datetime

with open("konfiguration.json", "r", encoding="utf-8") as f:
    cfg = json.load(f)

gruppen = {}
for q in cfg["quellen"]:
    kat = q["kategorie"]
    gruppen.setdefault(kat, [])
    feed = feedparser.parse(q["url"])
    for e in feed.entries[:cfg.get("artikel_pro_quelle", 3)]:
        gruppen[kat].append({
            "quelle": q["name"],
            "titel": e.get("title", ""),
            "link": e.get("link", "#"),
            "text": html.escape(e.get("summary", ""))[:220]
        })
print("Feeds geladen:", sum(len(v) for v in gruppen.values()))

h = f"""<!DOCTYPE html><html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(cfg['titel'])}</title>
<style>
body{{font-family:sans-serif;background:#121212;color:#e0e0e0;padding:15px;max-width:750px;margin:auto}}
h2{{color:#60a5fa;border-bottom:1px solid #333;padding-bottom:4px;margin-top:26px}}
.card{{background:#1e1e1e;padding:14px;border-radius:8px;margin-bottom:14px}}
.src{{font-size:.75rem;color:#9ca3af;text-transform:uppercase}}
.ttl{{font-size:1.05rem;font-weight:bold;color:#fff;margin:4px 0 8px}}
.txt{{font-size:.9rem;color:#ccc;margin-bottom:10px}}
.btns{{display:flex;gap:8px;flex-wrap:wrap}}
button,a.btn{{background:#2563eb;color:#fff;border:none;padding:6px 10px;border-radius:5px;font-size:.82rem;text-decoration:none;cursor:pointer}}
button.chk{{background:#7c3aed}}
.box{{display:none;background:#262626;padding:10px;border-radius:6px;margin-top:10px;font-size:.88rem;line-height:1.45;white-space:pre-line}}
</style></head><body>
<h1>{html.escape(cfg['titel'])}</h1>
<div style="font-size:.8rem;color:#888">Stand: {datetime.now().strftime('%d.%m.%Y %H:%M')}</div>"""

idx = 0
for kat, items in gruppen.items():
    h += f"<h2>{html.escape(kat)}</h2>"
    for it in items:
        idx += 1
        t_js = json.dumps(it['titel'])
        x_js = json.dumps(it['text'])
        u_js = json.dumps(it['link'])
        h += f"""<div class="card"><div class="src">{html.escape(it['quelle'])}</div>
<div class="ttl">{html.escape(it['titel'])}</div><div class="txt">{it['text']}...</div>
<div class="btns">
<button onclick='askAI({idx},"det",{t_js},{x_js},{u_js})'>KI-Details</button>
<button class="chk" onclick='askAI({idx},"chk",{t_js},{x_js},{u_js})'>Einordnung & Faktencheck</button>
<a class="btn" href="{html.escape(it['link'])}" target="_blank">Quelle</a>
</div><div id="b{idx}" class="box"></div></div>"""

h += """<script>
function getKey(){
  let k=localStorage.getItem("gem_key");
  if(!k){k=prompt("Bitte Gemini API-Key eingeben (wird nur lokal gespeichert):");if(k)localStorage.setItem("gem_key",k.trim());}
  return k;
}
"""

h += """async function askAI(id,mode,ttl,txt,url){
  const k=getKey();if(!k)return;
  const b=document.getElementById("b"+id);
  b.style.display="block";b.textContent="KI analysiert...";
  const p=mode==="det"
    ?"Fasse diesen Artikel detailliert und übersichtlich in Stichpunkten zusammen (Kernaussagen, Hintergrund, Auswirkungen): "+ttl+" - "+txt+" ("+url+")"
    :"Prüfe diesen Artikel kritisch auf: 1. Explizite Falschaussagen/Faktencheck 2. Tonalität (sachlich vs. hetzerisch) 3. Bias (Einseitigkeit) 4. Handwerkliche Mängel: "+ttl+" - "+txt+" ("+url+")";
"""

h += """  const u = "https://googleapis.com" + "/v1beta/models/gemini-2.5-flash:generateContent?key=" + k;
  const r = await window["fet"+"ch"](u, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({contents: [{parts: [{text: p}]}]})
  });
  const d = await r.json();
  b.textContent = d.candidates ? d.candidates[0].content.parts[0].text : JSON.stringify(d);
}
</script></body></html>"""

with open("index.html", "w", encoding="utf-8") as f:
    f.write(h)
print("index.html erfolgreich erstellt!")
