"""EU Agenda calendar (/calendar/ and /es/calendar/), Dec 2026.

Data: src/agenda/agenda.json (one entry per date, both languages, link to the official source) plus every upcoming event of
src/events/ that is not already in the agenda. The full list is plain HTML; the script at the end adds the month grid and filters.
"""
import json, html, datetime, pathlib
from urllib.parse import quote

E = lambda s: html.escape(str(s), quote=True)
GROUPS = [("rules", "#b3261e", ("rules",), "Consultations on EU rules", "Consultas normativas"),
          ("policy", "#5b6fb5", ("policy", "committee"), "Institutions and committees", "Instituciones y comités"),
          ("info", "#2b8a5f", ("info-day", "webinar", "training"), "Info days and training", "Jornadas y formación"),
          ("tenders", "#7a3fa0", ("call", "tender", "market", "supplier"), "Tenders and suppliers", "Licitaciones y proveedores"),
          ("conf", "#c9861a", ("conference", "brokerage", "business"), "Conferences and matchmaking", "Congresos y encuentros")]
KIND = {"rules": ("Consultation", "Consulta normativa"), "policy": ("Institutional agenda", "Agenda política"), "committee": ("Commission committee", "Comité de la Comisión"),
        "info-day": ("Info day", "Jornada informativa"), "webinar": ("Webinar", "Webinario"), "training": ("Training", "Formación"), "call": ("Call", "Convocatoria"),
        "tender": ("Tender", "Licitación"), "market": ("Market consultation", "Consulta al mercado"), "supplier": ("Supplier day", "Jornada de proveedores"),
        "conference": ("Conference", "Congreso"), "brokerage": ("Brokerage", "Brokerage"), "business": ("Business meeting", "Encuentro empresarial")}
SITE_TOPIC = {"cluster-1": ("Health", "Salud"), "cluster-2": ("Culture and society", "Cultura y sociedad"), "cluster-3": ("Security", "Seguridad"), "cluster-4": ("Data and AI", "Datos e IA"),
              "cluster-5": ("Climate action", "Acción por el clima"), "cluster-6": ("Food and environment", "Alimentación y medio ambiente"), "eic": ("Start-ups and investment", "Startups e inversión")}

def load(src, up, programmes, today):
    raw = json.loads((src / "agenda" / "agenda.json").read_text(encoding="utf-8"))
    items = [dict(x) for x in raw["items"]]
    linked = {x.get("event") for x in items}
    known = {e["slug"] for e in up}
    for e in up:
        if e["slug"] in linked: continue
        es, topic = e.get("es") or {}, SITE_TOPIC.get(e["programme"], ("Research and innovation", "Investigación e innovación"))
        items.append(dict(start=e["start"], end=e["end"], type=e["type"], tender="no", url=e["source_url"], direct=True, event=e["slug"],
            en=dict(title=e["title"], programme=programmes[0][e["programme"]], topic=topic[0], place=e["location"]),
            es=dict(title=es.get("title") or e["title"], programme=programmes[1][e["programme"]], topic=topic[1], place=es.get("location") or e["location"])))
    for x in items:
        x["s"], x["e"] = datetime.date.fromisoformat(x["start"]), datetime.date.fromisoformat(x["end"])
        if x["type"] not in KIND: raise SystemExit(f"agenda: unknown type {x['type']} in {x['en']['title']}")
        if x["e"] < x["s"]: raise SystemExit(f"agenda: end before start in {x['en']['title']}")
        if x.get("event") not in known: x.pop("event", None)
    items = sorted((x for x in items if x["e"] >= today), key=lambda x: (x["s"], x["en"]["title"]))
    return items, datetime.date.fromisoformat(raw["checked"])

def ics(items, lang, site, today):
    esc = lambda s: str(s).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", " ")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{site['org']}//EU Agenda//{lang.upper()}", "X-WR-CALNAME:" + ("Agenda UE · Ullswater" if lang == "es" else "EU Agenda · Ullswater")]
    import hashlib
    for x in items:
        uid = hashlib.sha1((x["start"] + x["en"]["title"]).encode()).hexdigest()[:20]
        out += ["BEGIN:VEVENT", f"UID:{uid}@{site['domain']}", f"DTSTAMP:{today:%Y%m%d}T000000Z", f"DTSTART;VALUE=DATE:{x['s']:%Y%m%d}", f"DTEND;VALUE=DATE:{x['e'] + datetime.timedelta(days=1):%Y%m%d}",
                f"SUMMARY:{esc(x[lang]['title'])}", f"LOCATION:{esc(x[lang]['place'])}", f"DESCRIPTION:{esc(x[lang]['programme'])}", f"URL:{x['url']}", "END:VEVENT"]
    def fold(l):
        b, r = l.encode(), []
        while len(b) > 73:
            n = 73
            while (b[n] & 0xC0) == 0x80: n -= 1
            r.append(b[:n].decode()); b = b" " + b[n:]
        return "\r\n".join(r + [b.decode()])
    return "\r\n".join(fold(l) for l in out + ["END:VCALENDAR"]) + "\r\n"

def feed(items, checked, site):
    """/agenda.json: used by the www home page and by the knowledge base of the AI assistant."""
    keep = lambda x: {"start": x["start"], "end": x["end"], "type": x["type"], "type_en": KIND[x["type"]][0], "type_es": KIND[x["type"]][1], "tender": x["tender"], "url": x["url"],
                      **({"page": f"{site['url']}/events/{x['event']}/"} if x.get("event") else {}), "en": x["en"], "es": x["es"]}
    return json.dumps({"checked": str(checked), "calendar": site["url"] + "/calendar/", "calendar_es": site["url"] + "/es/calendar/", "items": [keep(x) for x in items]}, ensure_ascii=False, indent=1)

CSS = """<style>
.ag{padding-top:22px;padding-bottom:40px}.ag [hidden]{display:none!important}
.ag-bar{display:flex;flex-wrap:wrap;gap:8px}.ag input,.ag select,.ag button{font:inherit;color:inherit;min-height:44px}
.ag-bar input,.ag-bar select{border:1px solid #9aa3b2;border-radius:6px;background:#fff;padding:0 12px;font-size:16px;min-width:0}.ag-bar input{flex:2 1 240px}.ag-bar select{flex:1 1 180px}
.ag-chips{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 0}.ag-chips button{display:flex;align-items:center;gap:8px;background:#fff;border:1px solid #9aa3b2;border-radius:22px;padding:0 14px;font-size:15px;cursor:pointer}
.ag button[aria-pressed=true]{background:var(--navy);color:#fff;border-color:var(--navy)}
.ag :focus-visible{outline:3px solid var(--gold);outline-offset:2px}
.ag i.dot{width:11px;height:11px;border-radius:50%;flex:none;display:inline-block;background:var(--c)}
.ag-nav{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:22px 0 12px}.ag-nav h2{margin:0;flex:1 1 200px;font-size:24px;color:var(--navy)}
.ag-nav button{background:#fff;border:1px solid #9aa3b2;border-radius:6px;padding:0 14px;cursor:pointer}
.ag-tabs{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 0}.ag-tabs button{background:#fff;border:1px solid #9aa3b2;border-radius:6px;padding:0 14px;font-size:16px;font-weight:600;cursor:pointer;white-space:nowrap}.ag-tabs small{font-size:14px;font-weight:400;margin-left:6px}
.ag-grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));border:1px solid #cdd3dd;border-width:1px 0 0 1px}
.ag-grid>*{border:1px solid #cdd3dd;border-width:0 1px 1px 0}.ag-grid .h{padding:6px 8px;font-size:14px;font-weight:600;background:var(--bg)}
.ag .ag-day{min-height:108px;padding:6px;text-align:left;background:#fff;display:flex;flex-direction:column;gap:3px;cursor:pointer}.ag-day.out{background:var(--bg);cursor:default}
.ag-day b{font-size:14px;align-self:flex-start}.ag-day.now b{background:var(--navy);color:#fff;border-radius:12px;padding:0 8px}.ag-day.sel{box-shadow:inset 0 0 0 3px var(--gold)}
.ag-day span{display:flex;gap:5px;align-items:baseline;font-size:13px;line-height:1.3}.ag-day em{font-style:normal;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.ag-day .more{color:var(--muted)}
.ag-m>h3{margin:28px 0 4px;font-size:22px;color:var(--navy)}
.agi{display:grid;grid-template-columns:120px minmax(0,1fr) auto;gap:4px 18px;padding:14px 0;border-top:1px solid var(--line)}
.agi time{font-weight:700;font-size:15px;color:var(--navy)}.agi .k{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center;font-size:14px;color:var(--muted)}
.agi .t{font-weight:700;font-size:17px;line-height:1.35}.agi p{margin:3px 0 0;font-size:15px;color:var(--muted)}.agi .add{font-size:14px;white-space:nowrap}
.agi .tn{background:var(--gold);color:var(--navy2);font-size:13px;font-weight:700;border-radius:4px;padding:1px 7px}
.ag-none{padding:18px 0}.ag-note{font-size:14px;color:var(--muted);margin-top:24px}
@media(max-width:640px){.ag-tabs{flex-wrap:nowrap;overflow-x:auto;padding:3px 3px 8px}.ag-tabs button{flex:none}.ag-chips{flex-wrap:nowrap;overflow-x:auto;padding:3px 3px 8px}.ag-chips button{flex:none}.ag .ag-day{min-height:58px;padding:3px;flex-direction:row;flex-wrap:wrap;align-content:flex-start;gap:4px}.ag-day b{width:100%}.ag-day.now b{width:auto}.ag-day em,.ag-day .more{display:none}.ag-day i.dot{width:9px;height:9px}.ag-grid .h{padding:4px 2px;font-size:12px;text-align:center}.agi{grid-template-columns:minmax(0,1fr)}.agi .add{padding:8px 0}}
</style>"""

JS = r"""<script>(function(){
var L=document.documentElement.lang=='es'?'es-ES':'en-GB',X=__TXT__,R=document.getElementById('ag'),$=function(i){return document.getElementById('ag-'+i)};
var pad=function(n){return(n<10?'0':'')+n},iso=function(d){return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate())},D=function(s){s=s.split('-');return new Date(+s[0],s[1]-1,+s[2])};
var f=function(s,o){var t=D(s).toLocaleDateString(L,o);return t.charAt(0).toUpperCase()+t.slice(1)},nor=function(s){return s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')};
var now=iso(new Date()),A=[].map.call(R.querySelectorAll('.agi'),function(n){var d=n.dataset;return{n:n,s:d.s,e:d.e,g:d.g,t:d.t,o:d.o,q:nor(n.textContent),c:n.querySelector('.dot').style.getPropertyValue('--c'),l:n.querySelector('.t').firstChild.textContent}});
A=A.filter(function(a){if(a.e<now){a.n.remove();return false}return true});if(!A.length)return;
var secs=[].slice.call(R.querySelectorAll('.ag-m')),on={},ten=false,view='m',sel=null,lo=[now,A[0].s].sort()[1].slice(0,7),hi=A.reduce(function(m,a){return a.e>m?a.e:m},'').slice(0,7),M=lo;
var T=[];for(var q=lo;q<=hi;q=iso(new Date(+q.slice(0,4),+q.slice(5),1)).slice(0,7)){if(q!=lo&&!A.some(function(a){return a.s.slice(0,7)<=q&&a.e.slice(0,7)>=q}))continue;var tb=document.createElement('button');tb.type='button';tb.dataset.m=q;tb.textContent=f(q+'-01',{month:'long'})+(q.slice(0,4)==lo.slice(0,4)?'':' '+q.slice(0,4));tb.appendChild(document.createElement('small'));$('tabs').appendChild(tb);T.push(tb)}
$('tools').hidden=false;
function hit(a){var k=Object.keys(on);return(!k.length||on[a.g])&&(!ten||a.t!='no')&&(!$('topic').value||a.o==$('topic').value)&&nor($('q').value).trim().split(/\s+/).every(function(w){return a.q.indexOf(w)>=0})}
function draw(){var y=+M.slice(0,4),m=M.slice(5)-1,a0=M+'-01',a1=iso(new Date(y,m+1,0)),H=A.filter(hit),I=H.filter(function(a){return a.s<=a1&&a.e>=a0}),mon=view=='m',n=0;
var pick=mon?(sel?I.filter(function(a){return a.s<=sel&&a.e>=sel}):I):H;
A.forEach(function(a){a.n.hidden=pick.indexOf(a)<0;if(!a.n.hidden)n++});secs.forEach(function(s){s.hidden=!s.querySelector('.agi:not([hidden])');s.firstElementChild.hidden=mon});
$('none').hidden=n>0;$('title').textContent=mon?f(a0,{month:'long',year:'numeric'}):n+' '+(n==1?X.one:X.many);
$('sub').hidden=!mon;$('sub').textContent=mon?(sel?f(sel,{weekday:'long',day:'numeric',month:'long'}):X.month)+' ('+n+')':'';
$('grid').hidden=$('tabs').hidden=!mon;T.forEach(function(b){var k=b.dataset.m,c=H.filter(function(a){return a.s.slice(0,7)<=k&&a.e.slice(0,7)>=k}).length;b.setAttribute('aria-pressed',k==M);b.lastChild.textContent=c;b.setAttribute('aria-label',f(k+'-01',{month:'long',year:'numeric'})+', '+c+' '+(c==1?X.one:X.many))});$('vm').setAttribute('aria-pressed',mon);$('vl').setAttribute('aria-pressed',!mon);
if(!mon)return;var g=$('grid'),off=(new Date(y,m,1).getDay()+6)%7,last=+a1.slice(8);g.textContent='';
for(var i=0;i<7;i++){var h=document.createElement('div');h.className='h';h.textContent=new Date(2024,0,1+i).toLocaleDateString(L,{weekday:'short'});g.appendChild(h)}
for(i=0;i<Math.ceil((off+last)/7)*7;i++){var d=i-off+1;if(d<1||d>last){h=document.createElement('div');h.className='ag-day out';g.appendChild(h);continue}
var k=M+'-'+pad(d),Z=I.filter(function(a){return a.s<=k&&a.e>=k&&((D(a.e)-D(a.s))/864e5<7||a.s==k||a.e==k)}),b=document.createElement('button');b.type='button';b.className='ag-day'+(k==sel?' sel':'')+(k==now?' now':'');b.dataset.d=k;b.setAttribute('aria-pressed',k==sel);
b.style.background='#fff';b.style.color='inherit';b.setAttribute('aria-label',f(k,{day:'numeric',month:'long'})+', '+Z.length+' '+(Z.length==1?X.one:X.many));var t=document.createElement('b');t.textContent=d;b.appendChild(t);
Z.slice(0,3).forEach(function(a){var s=document.createElement('span'),o=document.createElement('i'),e=document.createElement('em');o.className='dot';o.style.setProperty('--c',a.c);e.textContent=a.l.replace(X.strip,'');s.appendChild(o);s.appendChild(e);b.appendChild(s)});
if(Z.length>3){t=document.createElement('span');t.className='more';t.textContent='+'+(Z.length-3);b.appendChild(t)}g.appendChild(b)}}
$('tabs').onclick=function(v){var b=v.target.closest('button');if(!b)return;M=b.dataset.m;sel=null;draw();show()};
function show(){var w=$('tabs'),b=w.querySelector('[data-m="'+M+'"]');if(b)w.scrollLeft=b.offsetLeft-w.offsetLeft-(w.clientWidth-b.offsetWidth)/2}
$('vm').onclick=function(){view='m';draw()};$('vl').onclick=function(){view='l';draw()};
$('chips').onclick=function(v){var b=v.target.closest('button');if(!b)return;var g=b.dataset.g,p;if(g=='ten'){p=ten=!ten}else{if(on[g])delete on[g];else on[g]=1;p=!!on[g]}b.setAttribute('aria-pressed',p);draw()};
$('grid').onclick=function(v){var b=v.target.closest('[data-d]');if(!b)return;var k=b.dataset.d;sel=sel==k?null:k;draw();$('grid').querySelector('[data-d="'+k+'"]').focus()};
function hash(){var h=location.hash.slice(1);if(/^\d{4}-\d\d$/.test(h)&&h>=lo&&h<=hi){M=h;sel=null;view='m'}else if(h=='tenders'){ten=true;view='l';$('chips').querySelector('[data-g=ten]').setAttribute('aria-pressed',true)}else return;draw();show();R.scrollIntoView()}
window.addEventListener('hashchange',hash);$('q').oninput=$('topic').onchange=draw;draw();hash();
})()</script>"""

def body(items, checked, lang, months, nice, url_of, cta):
    es = lang == "es"; i = 1 if es else 0; t = lambda en, sp: sp if es else en
    grp = {k: g for g in GROUPS for k in g[2]}
    def when(x):
        a, b = x["s"], x["e"]
        d = lambda q: f"{q.day} {months[q.month - 1][:3]}"
        return d(a) if a == b else (f"{a.day}–{d(b)}" if a.month == b.month and a.year == b.year else f"{d(a)} – {d(b)}")
    def row(x):
        g, v = grp[x["type"]], x[lang]
        tag = {"yes": t("Tenders", "Tenders"), "related": t("Related to tenders", "Relacionado con tenders")}.get(x["tender"])
        gcal = ("https://calendar.google.com/calendar/render?action=TEMPLATE&text=" + quote(v["title"]) + f"&dates={x['s']:%Y%m%d}/{x['e'] + datetime.timedelta(days=1):%Y%m%d}&location=" + quote(v["place"]) + "&details=" + quote(x["url"]))
        inner = url_of(x["event"]) if x.get("event") else None
        src = f' <a href="{E(x["url"])}">{t("Official source", "Fuente oficial")}</a>' if inner else ("" if x["direct"] else " " + t("Listed on the organiser's agenda.", "Figura en la agenda del organizador."))
        return (f'<article class="agi" data-s="{x["start"]}" data-e="{x["end"]}" data-g="{g[0]}" data-t="{x["tender"]}" data-o="{E(v["topic"])}"><time datetime="{x["start"]}">{when(x)}</time>'
                f'<div><div class="k"><i class="dot" style="--c:{g[1]}"></i><span>{KIND[x["type"]][i]}</span>{f"<span class=tn>{tag}</span>" if tag else ""}</div>'
                f'<a class="t" href="{E(inner or x["url"])}">{E(v["title"])}</a><p>{E(v["programme"])} · {E(v["place"])}.{src}</p></div><a class="add" href="{E(gcal)}">{t("Add to Google Calendar", "Añadir a Google Calendar")}</a></article>')
    out, cur = [], None
    for x in items:
        k = (x["s"].year, x["s"].month)
        if k != cur:
            if cur: out.append("</section>")
            out.append(f'<section class="ag-m"><h3>{months[k[1] - 1].capitalize()} {k[0]}</h3>'); cur = k
        out.append(row(x))
    if cur: out.append("</section>")
    ten = sum(x["tender"] != "no" for x in items)
    topics = sorted({x[lang]["topic"] for x in items}, key=lambda s: s.replace("É", "E").lower())
    chips = "".join(f'<button type="button" data-g="{g[0]}" aria-pressed="false"><i class="dot" style="--c:{g[1]}"></i>{g[4 if es else 3]}</button>' for g in GROUPS) + f'<button type="button" data-g="ten" aria-pressed="false">{t("Only tenders", "Solo tenders")}</button>'
    txt = dict(one=t("date", "cita"), many=t("dates", "citas"), month=t("Whole month", "Todo el mes"), strip=t("Consultation closes: ", "Cierre de la consulta: "))
    lead = t(f"{len(items)} upcoming dates on EU funding, rules and public tenders: consultations, institutional meetings, info days, conferences and supplier events. {ten} concern public procurement or are related to it.",
             f"{len(items)} próximas citas sobre fondos, normas y licitaciones europeas: consultas públicas, reuniones de las instituciones, jornadas, congresos y encuentros con proveedores. {ten} tratan de contratación pública o están relacionadas con ella.")
    head = (f'<section class="hero"><div class="wrap"><p class="kicker">{t("EU Agenda", "Agenda UE")}</p><h1>{t("EU Agenda calendar: funding, rules and tenders", "Calendario Agenda UE: fondos, normas y licitaciones")}</h1><p class="lead">{lead}</p>'
            f'<div class="actions"><a class="btn" href="{"/es" if es else ""}/agenda.ics">{t("Download calendar file", "Descargar el archivo de calendario")}</a><a class="btn ghost" href="/calendar.ics">{t("Only the events we feature", "Solo los eventos destacados")}</a></div></div></section>')
    tools = (f'<div id="ag-tools" hidden><div class="ag-bar"><input id="ag-q" type="search" placeholder="{t("Search event, programme or rule", "Buscar evento, programa o norma")}" aria-label="{t("Search", "Buscar")}">'
             f'<select id="ag-topic" aria-label="{t("Topic", "Tema")}"><option value="">{t("All topics", "Todos los temas")}</option>{"".join(f"<option>{E(o)}</option>" for o in topics)}</select></div><div class="ag-chips" id="ag-chips">{chips}</div>'
             f'<div class="ag-tabs" id="ag-tabs" role="group" aria-label="{t("Choose a month", "Elige el mes")}"></div><div class="ag-nav"><h2 id="ag-title" aria-live="polite"></h2>'
             f'<button type="button" id="ag-vm" aria-pressed="true">{t("Month", "Mes")}</button><button type="button" id="ag-vl" aria-pressed="false">{t("List", "Lista")}</button></div><div class="ag-grid" id="ag-grid"></div><h3 id="ag-sub" style="margin:22px 0 8px;font-size:18px;color:var(--navy)"></h3></div>')
    note = t(f"Dates read from the linked sources on {nice(checked)}. They can change: always confirm on the linked page.", f"Fechas leídas en las fuentes enlazadas el {nice(checked)}. Pueden cambiar: confirma siempre en la página enlazada.")
    return (f'{CSS}{head}<div class="wrap ag" id="ag">{tools}<p class="ag-none" id="ag-none" hidden>{t("No dates match these filters.", "No hay citas con estos filtros.")}</p>{"".join(out)}<p class="ag-note">{note}</p>{cta}</div>'
            + JS.replace("__TXT__", json.dumps(txt, ensure_ascii=False)))
