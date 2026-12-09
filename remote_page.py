"""
The phone remote's page (sprint item 10, as drawn 9 Dec 2026, mockups/phone_remote.html), served by remote.py. One
page, its words in 24bit7's language (filled in from TEXTS through t()), everything else in the phone's browser: the
code, which six playlists show, one column or two and the accent colour are kept by each phone for itself.
"""
import json

from i18n import t, N_

TEXTS = {
    "playing": N_("Playing Now"), "stop": N_("Stop"), "skip": N_("Skip Track"), "nothing": N_("Nothing's playing."),
    "paused": N_("Paused"), "seed": N_("Seed"), "search": N_("Search"),
    "searchHint": N_("Artist, track, album or playlist"), "buttons": N_("Your Buttons"),
    "pickNote": N_("Every playlist you've set up in 24bit7. Tick up to six to show here."),
    "pickFull": N_("Six is the most. Untick one to swap it."), "columns": N_("Columns"), "one": N_("One"),
    "two": N_("Two"), "accent": N_("Accent Colour"),
    "accentNote": N_("Teal and magenta stay as they are, for Playing Now and AI."), "done": N_("Done"),
    "sendTo": N_("Send To"), "save": N_("Save Playlist to JRiver"),
    "zoneNote": N_("Plays in this zone, as a build from the Play tab does."),
    "saveNote": N_("Plays nowhere. It lands in JRiver under Playlists > 24bit7 Recent, ready for JRemote."),
    "searchFirst": N_("search first"), "needsTrack": N_("needs a track"), "play": N_("Play"),
    "embellish": N_("Play & Embellish"), "artist": N_("Artist"), "track": N_("Track"), "album": N_("Album"),
    "playlist": N_("Playlist"), "station": N_("Pick a station"), "describe": N_("Describe the playlist"),
    "go": N_("Go"), "cancel": N_("Cancel"), "codeTitle": N_("Type the code shown in 24bit7"),
    "codeNote": N_("It's under Settings > Other > Phone Remote. You only type it once on this phone."),
    "wrongCode": N_("That code isn't right."), "away": N_("Can't reach 24bit7. Is it running, and is this phone on "
                                                         "the home WiFi?"),
    "noStations": N_("Radio has no stations yet. Press Radio once on the PC."), "ready": N_("Ready."),
    "noResults": N_("Nothing you own matches that."), "saveAs": N_("Save: {what}"),
}

ACCENTS = ("", "#5aa9ff", "#f0b429", "#f28c28", "#a78bfa", "#d5dbd8")   # "" is 24bit7's own


def _accent():
    import engine
    return (getattr(engine, "ACCENT_COLOUR", "") or "").strip() or "#7bd88f"


def manifest():
    return json.dumps({"name": "24bit7", "short_name": "24bit7", "start_url": "/", "display": "standalone",
                       "background_color": "#1e1f22", "theme_color": "#1e1f22"}).encode("utf-8")


def page():
    words = {k: t(v) for k, v in TEXTS.items()}
    return (PAGE.replace("__WORDS__", json.dumps(words, ensure_ascii=False))
                .replace("__ACCENT__", _accent())
                .replace("__ACCENTS__", json.dumps(list(ACCENTS))))


PAGE = r"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#1e1f22">
<link rel="manifest" href="/manifest.json">
<title>24bit7</title>
<style>
:root{--bg:#1e1f22;--panel:#16181a;--edge:#2c2f33;--ink:#e8ece9;--dim:#9aa19d;--accent:__ACCENT__;--teal:#2ee6d6;
--magenta:#ff4fd8;color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
padding:max(12px,env(safe-area-inset-top)) max(12px,env(safe-area-inset-right)) 24px max(12px,env(safe-area-inset-left))}
h1{font-size:20px;margin:2px 2px 10px;color:var(--accent)}
.card{background:var(--panel);border:1px solid var(--edge);border-radius:12px;padding:12px;margin-bottom:10px}
.lab{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--accent);margin-bottom:8px}
.labrow{display:flex;justify-content:space-between;align-items:center}
select,input[type=text],input[type=tel],textarea{width:100%;background:#24272b;color:var(--ink);border:1px solid var(--edge);
border-radius:8px;padding:10px;font:inherit}
button{font:inherit;cursor:pointer}
.small{background:#2a2d31;color:var(--ink);border:1px solid var(--edge);border-radius:8px;padding:10px;flex:1}
.row{display:flex;gap:8px;margin-top:10px}
.title{font-weight:700;margin-top:10px}.by{color:var(--dim);font-size:13px}
.seg{display:flex;border:1px solid var(--edge);border-radius:8px;overflow:hidden}
.seg button{flex:1;background:transparent;color:var(--dim);border:0;padding:10px}
.seg button.on{background:color-mix(in srgb,var(--accent) 18%,transparent);color:var(--accent)}
.seg button.pn.on{background:color-mix(in srgb,var(--teal) 18%,transparent);color:var(--teal)}
.hits{margin-top:6px;border:1px solid var(--edge);border-radius:8px;overflow:hidden}
.hit{display:flex;justify-content:space-between;gap:8px;padding:10px;border-bottom:1px solid var(--edge);background:#1b1d20}
.hit:last-child{border-bottom:0}.hit small{color:var(--dim)}
.chip{display:inline-block;margin-top:8px;border:1px solid var(--accent);color:var(--accent);border-radius:999px;padding:4px 10px;font-size:13px}
.six{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.six.one{grid-template-columns:minmax(0,1fr)}
.btn{background:transparent;border:1px solid var(--accent);color:var(--accent);border-radius:8px;padding:12px 6px;font-weight:700;min-height:48px}
.btn.seedy{border-color:var(--teal);color:var(--teal)}.btn.ai{border-color:var(--magenta);color:var(--magenta)}
.btn:disabled{border-color:var(--edge);color:#62686a;cursor:default}.btn small{display:block;font-weight:400;font-size:11px}
.cog{background:none;border:0;padding:2px;color:var(--dim)}
.pick label{display:flex;justify-content:space-between;align-items:center;padding:9px 2px;border-bottom:1px solid var(--edge)}
.pick small{color:var(--dim);margin-left:6px}.pick .off{color:#62686a}
.note{color:var(--dim);font-size:12px;margin-top:6px}
.sw{display:flex;gap:12px;flex-wrap:wrap}
.sw button{width:34px;height:34px;border-radius:50%;border:3px solid var(--panel);outline:2px solid transparent;padding:0}
.sw button.on{outline-color:var(--ink)}
#status{color:var(--dim);font-size:13px;padding:4px 4px 0;min-height:20px}
.go{background:var(--accent);color:#111;border:0;border-radius:8px;padding:10px;font-weight:700;flex:1}
.btn.picked{background:color-mix(in srgb,currentColor 22%,transparent)}
</style></head><body>
<h1>24bit7</h1>
<div id="codeCard" class="card" hidden>
  <div class="lab" id="codeTitle"></div>
  <input type="tel" id="codeBox" inputmode="numeric" autocomplete="off">
  <div class="note" id="codeNote"></div>
  <div class="row"><button class="go" id="codeGo"></button></div>
</div>
<div id="app" hidden>
  <div class="card">
    <div class="lab" id="lPlaying"></div>
    <select id="zone"></select>
    <div class="title" id="nowT"></div><div class="by" id="nowA"></div>
    <div class="row"><button class="small" id="stop"></button><button class="small" id="skip"></button></div>
  </div>
  <div class="card">
    <div class="lab" id="lSeed"></div>
    <div class="seg"><button class="pn on" id="segPn"></button><button id="segSearch"></button></div>
    <div id="searchBox" hidden style="margin-top:8px">
      <input type="text" id="q" autocomplete="off">
      <div class="hits" id="hits" hidden></div>
      <div id="chipRow" hidden><span class="chip" id="chip"></span></div>
    </div>
  </div>
  <div class="card">
    <div class="labrow"><div class="lab" id="lButtons" style="margin:0"></div>
      <button class="cog" id="cog" aria-label="Settings"><svg width="22" height="22" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="4" stroke-dasharray="3.1 3.2"/><circle cx="12" cy="12" r="6" fill="none" stroke="currentColor" stroke-width="2.5"/></svg></button></div>
    <div id="pick" class="pick" hidden>
      <div class="note" id="pickNote"></div><div id="pickList"></div><div class="note" id="pickFull"></div>
      <div class="lab" style="margin-top:14px" id="lColumns"></div>
      <div class="seg"><button id="col1"></button><button id="col2"></button></div>
      <div class="lab" style="margin-top:14px" id="lAccent"></div>
      <div class="sw" id="sw"></div><div class="note" id="accentNote"></div>
      <div class="row"><button class="small" id="pickDone"></button></div>
    </div>
    <div id="six" class="six" style="margin-top:10px"></div>
    <div id="extra" hidden style="margin-top:10px"></div>
  </div>
  <div class="card">
    <div class="lab" id="lSend"></div>
    <select id="out"></select>
    <div class="note" id="outNote"></div>
    <div class="row" id="saveRow" hidden><button class="go" id="saveGo"></button></div>
  </div>
  <div id="status"></div>
</div>
<script>
const W=__WORDS__, OWN="__ACCENT__", ACCENTS=__ACCENTS__;
const $=id=>document.getElementById(id);
const store={get(k,d){try{const v=localStorage.getItem("24bit7."+k);return v===null?d:JSON.parse(v)}catch(e){return d}},
  set(k,v){try{localStorage.setItem("24bit7."+k,JSON.stringify(v))}catch(e){}}};
let S={zones:[],buttons:[]}, seed=null, mode="pn", extra=null, pending=null, pressed=null;
const say=l=>{$("status").textContent=l||""};
async function api(path,body){
  const opts={headers:{"X-24bit7-Code":store.get("code","")}};
  if(body){opts.method="POST";opts.body=JSON.stringify(body);opts.headers["Content-Type"]="application/json"}
  let r;
  try{r=await fetch(path,opts)}catch(e){say(W.away);throw e}
  if(r.status===401){showCode(true);throw new Error("code")}
  return r.json();
}
function words(){
  const set=(id,k)=>{$(id).textContent=W[k]};
  set("lPlaying","playing");set("stop","stop");set("skip","skip");set("lSeed","seed");set("segPn","playing");
  set("segSearch","search");set("lButtons","buttons");set("pickNote","pickNote");set("lColumns","columns");
  set("col1","one");set("col2","two");set("lAccent","accent");set("accentNote","accentNote");set("pickDone","done");
  set("lSend","sendTo");set("codeTitle","codeTitle");set("codeNote","codeNote");set("codeGo","go");
  $("q").placeholder=W.searchHint;
}
function showCode(wrong){$("codeCard").hidden=false;$("app").hidden=true;if(wrong)$("codeNote").textContent=W.wrongCode}
async function start(){
  words();accent(store.get("accent",""));cols(store.get("cols",2));
  if(!store.get("code","")){showCode(false);return}
  try{await api("/api/hello")}catch(e){return}
  $("codeCard").hidden=true;$("app").hidden=false;
  await refresh(true);setInterval(()=>refresh(false),5000);
}
$("codeGo").onclick=async()=>{store.set("code",$("codeBox").value.trim());$("codeNote").textContent=W.codeNote;start()};
async function refresh(first){
  let s;try{s=await api("/api/state?zone="+encodeURIComponent(store.get("zone","")))}catch(e){return}
  S=s;
  if(first||$("zone").options.length!==s.zones.length){
    $("zone").innerHTML="";s.zones.forEach(z=>$("zone").add(new Option(z,z)));
    const out=store.get("out",""); $("out").innerHTML="";s.zones.forEach(z=>$("out").add(new Option(z,z)));
    $("out").add(new Option(W.save,"save"));$("out").value=out&&[...$("out").options].some(o=>o.value===out)?out:s.zone;
    outNote();
  }
  $("zone").value=s.zone;
  $("nowT").textContent=s.now?s.now.title:W.nothing;
  $("nowA").textContent=s.now?[s.now.artist,s.now.album].filter(Boolean).join(" · ")+(s.now.playing?"":" ("+W.paused+")"):"";
  if(s.status)say(s.status);else if(first)say(W.ready);
  if(first)drawSix();
}
$("zone").onchange=()=>{store.set("zone",$("zone").value);refresh(false)};
function outNote(){$("outNote").textContent=$("out").value==="save"?W.saveNote:W.zoneNote}
$("out").onchange=()=>{store.set("out",$("out").value);outNote();unpick()};
// Send To on Save Playlist to JRiver: a button is picked, not run, and Save under Send To does it (Ben, 9 Dec 2026)
function unpick(){pending=null;$("saveRow").hidden=true;document.querySelectorAll(".btn.picked").forEach(b=>b.classList.remove("picked"))}
function pick(path,b,what){unpick();pending={path,b};if(pressed)pressed.classList.add("picked");
  $("saveGo").textContent=W.saveAs.replace("{what}",what);$("saveRow").hidden=false}
$("saveGo").onclick=()=>{if(!pending)return;const p=pending;unpick();send(p.path,p.b,null)};
$("stop").onclick=async()=>{const r=await api("/api/control",{zone:$("zone").value,action:"stop"});say(r.line);refresh(false)};
$("skip").onclick=async()=>{const r=await api("/api/control",{zone:$("zone").value,action:"skip"});say(r.line);setTimeout(()=>refresh(false),800)};
function setMode(m){mode=m;$("segPn").classList.toggle("on",m==="pn");$("segSearch").classList.toggle("on",m==="search");
  $("searchBox").hidden=m!=="search";seed=null;$("q").value="";$("hits").hidden=true;$("chipRow").hidden=true;
  extra=null;drawSix();if(m==="search")$("q").focus()}
$("segPn").onclick=()=>setMode("pn");$("segSearch").onclick=()=>setMode("search");
let timer=null;
$("q").oninput=()=>{clearTimeout(timer);timer=setTimeout(find,250)};
async function find(){
  const q=$("q").value.trim();const box=$("hits");box.innerHTML="";
  if(q.length<2){box.hidden=true;return}
  const r=await api("/api/search?q="+encodeURIComponent(q));
  box.hidden=false;
  if(!r.results.length){box.innerHTML='<div class="hit"><small></small></div>';box.firstChild.firstChild.textContent=W.noResults;return}
  r.results.forEach(h=>{const d=document.createElement("div");d.className="hit";
    const n=document.createElement("span");n.textContent=h.n+(h.by?" · "+h.by:"");
    const k=document.createElement("small");k.textContent=W[h.k];d.append(n,k);
    d.onclick=()=>{seed=h;box.hidden=true;$("chip").textContent=W[h.k]+": "+h.n+(h.by?" · "+h.by:"");$("chipRow").hidden=false;extra=null;drawSix()};
    box.appendChild(d)});
}
function picks(){const all=S.buttons;let ids=store.get("six",null);
  if(!ids)ids=all.filter(b=>b.row).slice(0,6).map(b=>b.id);
  return ids.map(id=>all.find(b=>b.id===id)).filter(Boolean)}
function drawPick(){const box=$("pickList");box.innerHTML="";const ids=picks().map(b=>b.id);
  S.buttons.forEach(b=>{const l=document.createElement("label");const on=ids.includes(b.id);
    const n=document.createElement("span");n.textContent=b.name;if(!on&&ids.length>=6)n.className="off";
    const k=document.createElement("small");k.textContent=b.kind;n.appendChild(k);
    const c=document.createElement("input");c.type="checkbox";c.checked=on;c.disabled=!on&&ids.length>=6;
    c.onchange=()=>{let now=picks().map(x=>x.id);now=c.checked?now.concat(b.id):now.filter(x=>x!==b.id);
      store.set("six",now.slice(0,6));drawPick();drawSix()};
    l.append(n,c);box.appendChild(l)});
  $("pickFull").textContent=ids.length>=6?W.pickFull:""}
$("cog").onclick=()=>{$("pick").hidden=!$("pick").hidden;if(!$("pick").hidden)drawPick()};
$("pickDone").onclick=()=>{$("pick").hidden=true};
function cols(n){$("six").classList.toggle("one",n===1);$("col1").classList.toggle("on",n===1);$("col2").classList.toggle("on",n!==1);store.set("cols",n)}
$("col1").onclick=()=>cols(1);$("col2").onclick=()=>cols(2);
function accent(hex){document.documentElement.style.setProperty("--accent",hex||OWN);store.set("accent",hex);
  document.querySelectorAll("#sw button").forEach(b=>b.classList.toggle("on",b.dataset.hex===(hex||"")))}
ACCENTS.forEach(hex=>{const b=document.createElement("button");b.dataset.hex=hex;b.style.background=hex||OWN;
  b.onclick=()=>accent(hex);$("sw").appendChild(b)});
function drawSix(){
  unpick();const six=$("six");six.innerHTML="";const album=seed&&(seed.k==="album"||seed.k==="playlist");
  if(album){[["play",false],["embellish",true]].forEach(([k,emb])=>{const b=document.createElement("button");
      b.className="btn";b.textContent=W[k];b.onclick=()=>{pressed=b;send("/api/play",{seed,embellish:emb},emb?W[k]+" · "+seed.n:seed.n)};six.appendChild(b)});
    $("extra").hidden=true;return}
  picks().forEach(B=>{const b=document.createElement("button");b.className="btn"+(B.ai?" ai":"");
    let why="";
    if(B.needs!=="none"){if(mode==="search"&&!seed)why=W.searchFirst;else if(B.needs==="track"&&seed&&seed.k!=="track")why=W.needsTrack;}
    if(mode==="pn"&&B.needs!=="none")b.classList.add("seedy");
    b.disabled=!!why;b.textContent=B.name;if(why){const s=document.createElement("small");s.textContent=why;b.appendChild(s)}
    b.onclick=()=>{pressed=b;press(B)};six.appendChild(b)});
}
function body(B,more){return Object.assign({button:B.id,seed:mode==="pn"?null:seed,zone:$("zone").value,
  send:$("out").value==="save"?"":$("out").value},more||{})}
function named(B,more){return [B.name,more,B.needs==="none"?"":(mode==="pn"?W.playing:seed&&seed.n)].filter(Boolean).join(" · ")}
async function send(path,b,what){
  if(what!=null&&$("out").value==="save"){pick(path,b,what);return}
  if(!b.send&&b.send!=="")b.send=$("out").value==="save"?"":$("out").value;
  b.zone=$("zone").value;const r=await api(path,b);say(r.line);setTimeout(()=>refresh(false),1500)}
async function press(B){
  const box=$("extra");
  if(B.radio){const r=await api("/api/stations");box.innerHTML="";box.hidden=false;
    if(!r.stations.length){box.textContent=W.noStations;return}
    const l=document.createElement("div");l.className="lab";l.textContent=W.station;box.appendChild(l);
    r.stations.forEach(st=>{const d=document.createElement("div");d.className="hit";d.textContent=st.n;
      d.onclick=()=>{box.hidden=true;send("/api/run",body(B,{station:st.id}),named(B,st.n))};box.appendChild(d)});return}
  if(B.ai){box.innerHTML="";box.hidden=false;const l=document.createElement("div");l.className="lab";l.textContent=W.describe;
    const ta=document.createElement("textarea");ta.rows=3;const row=document.createElement("div");row.className="row";
    const go=document.createElement("button");go.className="go";go.textContent=W.go;
    const no=document.createElement("button");no.className="small";no.textContent=W.cancel;
    go.onclick=()=>{box.hidden=true;send("/api/run",body(B,{prompt:ta.value}),named(B,ta.value.trim().slice(0,40)))};no.onclick=()=>{box.hidden=true};
    row.append(go,no);box.append(l,ta,row);ta.focus();return}
  box.hidden=true;send("/api/run",body(B),named(B));
}
start();
</script></body></html>"""
