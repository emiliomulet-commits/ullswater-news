#!/usr/bin/env python3
"""Ullswater Investments · EU Funding Events — static site generator.

Reads src/events/*.json and writes a complete static site to docs/.
Same model as news.ullswaterinvestments.com: plain server-side HTML, no JavaScript.
Usage: python3 src/build.py
"""
import json, html, datetime, pathlib, shutil, os, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "src", ROOT / "docs"
KEY = "fbefbc9e1523d63695cbd540bb33e4b1"  # IndexNow
TODAY = datetime.date.fromisoformat(os.environ["TODAY"]) if os.environ.get("TODAY") else datetime.date.today()

SITE = dict(domain="events.ullswaterinvestments.com", url="https://events.ullswaterinvestments.com",
    name="EU Funding Events · Ullswater Investments", short="EU Funding Events", org="Ullswater Investments",
    org_legal="Ullswater Investments S.L.", org_url="https://www.ullswaterinvestments.com",
    news_url="https://news.ullswaterinvestments.com", book_url="https://www.ullswaterinvestments.com/investment-readiness",
    email="eufunding@ullswaterinvestments.com", address="Calle Ramírez de Arellano, 17, 28043 Madrid, Spain", address_brussels="Square de Meeûs 37, 1000 Brussels, Belgium",
    description="Horizon Europe info days and brokerage events to build consortia and prepare proposals, with dates, locations and official links, checked by Ullswater Investments.")

TYPES = {"info-day": ("Info days", "Info day", "Official briefings on EU funding calls and work programmes."),
         "brokerage": ("Brokerage", "Brokerage", "Partner-search and matchmaking events to build consortia."),
         "conference": ("Conferences", "Conference", "Major EU research and innovation gatherings."),
         "training": ("Training", "Training", "Training and proposal-preparation programmes."),
         "webinar": ("Webinars", "Webinar", "Online sessions on EU funding.")}
PROGS = {"horizon-europe": "Horizon Europe (general)", "cluster-1": "Cluster 1: Health", "cluster-2": "Cluster 2: Culture and Society",
         "cluster-3": "Cluster 3: Security", "cluster-4": "Cluster 4: Digital and Industry", "cluster-5": "Cluster 5: Climate, Energy and Mobility",
         "cluster-6": "Cluster 6: Food and Bioeconomy", "widera": "WIDERA", "eic": "European Innovation Council", "digital-europe": "Digital Europe", "other": "Other programmes"}
# Shared taxonomy (Nov 2026): every programme key maps to a theme page on calls.ullswaterinvestments.com,
# the single source for calls. Reference list: https://calls.ullswaterinvestments.com/data/taxonomy.json
CALLS = "https://calls.ullswaterinvestments.com"
THEME = {"cluster-1": "health", "cluster-2": "culture-society", "cluster-3": "civil-security", "cluster-4": "digital-industry-space",
         "cluster-5": "climate-energy-mobility", "cluster-6": "food-environment", "widera": "science-widening", "eic": "eic",
         "digital-europe": "digital-europe-defence", "other": "other-eu-programmes"}
def theme_url(k): return f"{CALLS}/theme/{THEME[k]}/" if k in THEME else f"{CALLS}/"
_TITLES = {}
def call_title(cid):
    """Call title from the calls site (falls back to the id when the feed is unavailable)."""
    if not _TITLES:
        try:
            import urllib.request
            req = urllib.request.Request(CALLS + "/data/calls.json", headers={"User-Agent": "UllswaterEventsBot/1.0"})
            _TITLES.update({c["id"]: c["title"] for c in json.load(urllib.request.urlopen(req, timeout=30))["calls"]})
        except Exception as e:
            print("calls titles unavailable:", e); _TITLES["_"] = ""
    return _TITLES.get(cid) or cid
# "Apply with our support" form (Google Form, see ullswater-calls/tools/support_request_setup.gs). CALL and PAGE are replaced per page.
SUPPORT_FORM = "https://docs.google.com/forms/d/e/1FAIpQLScK2yCvR62EAVc1pRxGHuv54TqkjV2zV7310pBoPqE0klQ94w/viewform?usp=pp_url&entry.841001766=CALL&entry.2085908736=PAGE"
def support_link(label, page_url):
    from urllib.parse import quote
    if SUPPORT_FORM:
        return SUPPORT_FORM.replace("CALL", quote(label)).replace("PAGE", quote(page_url))
    return f"mailto:{SITE['email']}?subject={quote('Support request: ' + label)}&body={quote('Event/call: ' + label + chr(10) + 'Page: ' + page_url + chr(10) + chr(10) + 'Organisation, country and what you need:' + chr(10))}"
def call_url(cid):
    import re
    return f"{CALLS}/call/{re.sub(r'[^a-z0-9]+', '-', cid.lower()).strip('-')}/"
# Same network menu on www, calls, news and events
NETWORK = [("Home", "https://www.ullswaterinvestments.com/"), ("EU calls", CALLS + "/"), ("News", "https://news.ullswaterinvestments.com/"),
           ("Events", "https://events.ullswaterinvestments.com/"), ("Projects", "https://www.ullswaterinvestments.com/projects/"), ("About", "https://www.ullswaterinvestments.com/about/")]
# Spanish menu: www, news and events have /es/ versions; calls.ullswaterinvestments.com stays in English only.
NETWORK_ES = [("Inicio", "https://www.ullswaterinvestments.com/es/"), ("Convocatorias UE", CALLS + "/"), ("Noticias", "https://news.ullswaterinvestments.com/es/"),
              ("Eventos", "https://events.ullswaterinvestments.com/es/"), ("Proyectos", "https://www.ullswaterinvestments.com/es/projects/"), ("Quiénes somos", "https://www.ullswaterinvestments.com/es/about/")]
def network(cur):
    i = [t for t, _ in NETWORK].index(cur)
    return "".join(f'<a href="{u}"{" aria-current=page" if j == i else ""}>{t}</a>' for j, (t, u) in enumerate(NETWORK_ES if ES() else NETWORK))
# Webinar library (Nov 2026): recorded/past webinars with official slides, one JSON per item in src/webinars/
TOPICS = {"proposal": ("Finding calls and writing a proposal", "Official sessions on finding calls and partners, the proposal template, evaluation criteria and lump sum budgets."),
          "eligibility": ("Eligibility requirements", "Conditions an organisation must meet before it can take part."),
          "grant": ("After selection: preparing the grant", "What to do between the invitation to prepare the grant and the signature."),
          "management": ("Running the project", "Amendments, reporting, payments, dissemination, exploitation and intellectual property.")}
MODES = {"online": "Online", "onsite": "In person", "hybrid": "Hybrid"}
STATUS = {"scheduled": "", "applications-closed": "Applications closed", "cancelled": "Cancelled", "postponed": "Postponed"}

E = lambda s: html.escape(str(s), quote=True)
MON_EN = ["January","February","March","April","May","June","July","August","September","October","November","December"]
MON_ES = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"]

# ---- Bilingual site (Nov 2026): English at /, Spanish at /es/ ----
# Each event JSON may carry an "es" block: title, summary, details, why, tags, location, series_title.
LANG = "en"
def ES(): return LANG == "es"
def MONTH(i): return (MON_ES if ES() else MON_EN)[i]
def P(path): return ("/es" + path) if ES() and path.startswith("/") else path
def F(e, key, default=None):
    if ES():
        v = (e.get("es") or {}).get(key)
        if v: return v
    return e.get(key, default)
def has_es(e): return bool((e.get("es") or {}).get("title"))
def nice(d): return f"{d.day} de {MONTH(d.month-1)} de {d.year}" if ES() else f"{d.day} {MONTH(d.month-1)} {d.year}"
def span(e):
    s, t = e["s"], e["e"]
    if s == t: return nice(s)
    if (s.year, s.month) == (t.year, t.month):
        return f"{s.day}–{t.day} de {MONTH(s.month-1)} de {s.year}" if ES() else f"{s.day}–{t.day} {MONTH(s.month-1)} {s.year}"
    return f"{nice(s)} – {nice(t)}"
UI = {
    "All events": "Todos los eventos", "EU Agenda": "Agenda UE", "Calendar": "Calendario", "Past events": "Eventos pasados", "Events": "Eventos", "EU funding events": "Eventos de financiación UE",
    "EU Funding Advisors": "Asesores de financiación europea", "Editorial policy": "Política editorial", "EU Funding News": "Noticias de financiación UE",
    "Key facts": "Datos clave", "Date": "Fecha", "Type": "Tipo", "Format": "Formato", "Location": "Lugar", "Organiser": "Organizador", "Programme": "Programa", "Status": "Estado",
    "Event page and registration": "Página del evento e inscripción", "Add to calendar": "Añadir al calendario", "Apply with our support": "Solicítala con nuestro apoyo",
    "Why it matters for applicants": "Por qué importa a los solicitantes", "Source": "Fuente",
    "— always confirm dates and registration on the organiser's page before you travel.": "— confirma siempre las fechas y la inscripción en la página del organizador antes de viajar.",
    "This event has ended.": "Este evento ya se ha celebrado.", "Related calls": "Convocatorias relacionadas", ": deadline, conditions and partners": ": plazo, condiciones y socios",
    "Open calls": "Convocatorias abiertas", "All sessions of this series": "Todas las sesiones de esta serie", "See the related open calls →": "Ver las convocatorias abiertas relacionadas →",
    "Language": "Idioma", "Event types": "Tipos de evento", "Programmes": "Programas",
    "This event is only available in English for now.": "Este evento de momento solo está disponible en inglés.",
    "Moderators and speakers": "Moderadores y ponentes", "Official links": "Enlaces oficiales", "Register for the event": "Inscríbete en el evento",
    "Date and time": "Fecha y hora", "Who can join": "Quién puede participar",
}
def T(s): return UI.get(s, s) if ES() else s
TYPES_ES = {"info-day": ("Jornadas informativas", "Jornada informativa", "Sesiones oficiales sobre convocatorias y programas de trabajo de la UE."),
            "brokerage": ("Brokerage", "Brokerage", "Eventos de búsqueda de socios y matchmaking para formar consorcios."),
            "conference": ("Conferencias", "Conferencia", "Grandes encuentros europeos de investigación e innovación."),
            "training": ("Formación", "Formación", "Programas de formación y preparación de propuestas."),
            "webinar": ("Webinarios", "Webinario", "Sesiones en línea sobre financiación europea.")}
PROGS_ES = {"horizon-europe": "Horizonte Europa (general)", "cluster-1": "Clúster 1: Salud", "cluster-2": "Clúster 2: Cultura y Sociedad",
            "cluster-3": "Clúster 3: Seguridad", "cluster-4": "Clúster 4: Digital e Industria", "cluster-5": "Clúster 5: Clima, Energía y Movilidad",
            "cluster-6": "Clúster 6: Alimentación y Bioeconomía", "widera": "WIDERA", "eic": "Consejo Europeo de Innovación", "digital-europe": "Europa Digital", "other": "Otros programas"}
def TY(k): return (TYPES_ES if ES() else TYPES)[k]
def PG(k): return (PROGS_ES if ES() else PROGS)[k]
MODES_ES = {"online": "En línea", "onsite": "Presencial", "hybrid": "Híbrido"}
STATUS_ES = {"scheduled": "", "applications-closed": "Inscripción cerrada", "cancelled": "Cancelado", "postponed": "Aplazado"}
def MD(k): return (MODES_ES if ES() else MODES)[k]
def STS(k): return (STATUS_ES if ES() else STATUS).get(k, "")
SITE_ES = dict(name="Eventos de financiación europea · Ullswater Investments", short="Eventos de financiación UE",
    book_url="https://www.ullswaterinvestments.com/es/investment-readiness/", news_url="https://news.ullswaterinvestments.com/es",
    description="Jornadas informativas y eventos de brokerage de Horizonte Europa para formar consorcios y preparar propuestas, con fechas, lugares y enlaces oficiales revisados por Ullswater Investments.")
def S(k): return SITE_ES.get(k, SITE[k]) if ES() else SITE[k]

CSS = """
:root{--navy:#233567;--navy2:#1a2850;--gold:#c9a646;--ink:#1f2937;--muted:#4b5563;--line:#e5e7eb;--bg:#f5f6f8}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--ink);background:#fff;line-height:1.6}
a{color:var(--navy)}a:hover{color:var(--navy2)}
.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
header.site{background:var(--navy);color:#fff}
header.site .wrap{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:64px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:12px;flex-wrap:wrap;color:#fff;text-decoration:none;font-weight:800;letter-spacing:.01em}.brand img{display:block;width:212px;height:auto}.brand span{color:var(--gold);font-weight:600;font-size:16px;border-left:1px solid rgba(255,255,255,.35);padding-left:12px}
header.site>.wrap{padding-top:12px;padding-bottom:10px}
.mailbar{border-top:1px solid rgba(255,255,255,.14);font-size:13px}header.site .mailbar .wrap{min-height:0;padding-top:5px;padding-bottom:5px;justify-content:flex-end}.mailbar a{color:#fff;text-decoration:none}.mailbar a:hover{text-decoration:underline}.flogo{display:block;width:212px;height:auto;margin-bottom:12px}
nav.cats{background:var(--navy2)}nav.cats .wrap{display:flex;gap:4px;overflow-x:auto;padding-top:6px;padding-bottom:6px}
nav.cats a{color:#dbe2f5;text-decoration:none;font-size:14px;padding:6px 10px;border-radius:6px;white-space:nowrap}
nav.cats a:hover,nav.cats a[aria-current]{background:rgba(255,255,255,.12);color:#fff}
.top-links a{color:#fff;font-size:14px;text-decoration:none;margin-left:16px;opacity:.9}
.hdr-r{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.lang{display:flex;flex-shrink:0;border:1px solid rgba(255,255,255,.35);border-radius:6px;overflow:hidden;font-size:13px;font-weight:700}.lang a{color:#e6ebf7;text-decoration:none;padding:6px 9px;letter-spacing:.04em}.lang a[aria-current]{background:var(--gold);color:var(--navy)}.lang a:not([aria-current]):hover{background:rgba(255,255,255,.12)}
.hero{background:var(--bg);border-bottom:1px solid var(--line)}.hero .wrap{padding:40px 20px 32px}
.kicker{font-size:12px;letter-spacing:.08em;text-transform:uppercase;font-weight:700;color:#8a6a1c;margin:0 0 8px}
h1{font-size:36px;line-height:1.2;margin:0 0 12px;color:var(--navy)}
.lead{font-size:18px;color:var(--muted);margin:0;max-width:760px}
.stats{display:flex;flex-wrap:wrap;gap:12px;margin:22px 0 0;padding:0;list-style:none}
.stats li{background:#fff;border:1px solid var(--line);border-radius:8px;padding:10px 16px;font-size:14px;color:var(--muted)}.stats strong{display:block;font-size:22px;color:var(--navy);line-height:1.2}
.actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:20px}
.btn{display:inline-block;background:var(--gold);color:var(--navy);font-weight:700;text-decoration:none;padding:10px 18px;border-radius:6px;white-space:nowrap}
.btn.ghost{background:#fff;border:1px solid var(--line);font-weight:600}
.month{padding:28px 0 4px}.month h2{color:var(--navy);font-size:24px;margin:0 0 12px}
.ev{display:grid;grid-template-columns:96px 1fr;gap:18px;border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin:0 0 14px;background:#fff}
.date{background:var(--navy);color:#fff;border-radius:8px;text-align:center;padding:10px 6px;align-self:start}
.date b{display:block;font-size:22px;line-height:1.15}.date i{font-style:normal;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:#dbe2f5}
.ev h3{font-size:19px;line-height:1.3;margin:0 0 4px}.ev h3 a{text-decoration:none}.ev p{margin:6px 0 0;color:var(--muted);font-size:15px}
.meta{font-size:13px;color:var(--muted);display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center}
.tag{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#fff;background:var(--navy);border-radius:4px;padding:3px 8px;text-decoration:none}
.tag.b{background:#8a6a1c}.tag.c{background:#555}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 0}.chips a{font-size:14px;border:1px solid var(--line);border-radius:999px;padding:4px 12px;text-decoration:none;background:#fff}
article.post{max-width:760px;margin:0 auto;padding:36px 20px 56px}article.post h1{font-size:34px}
.dek{font-size:19px;color:var(--muted);margin:0 0 16px}
.facts{background:var(--bg);border-left:4px solid var(--gold);border-radius:8px;padding:18px 22px;margin:24px 0}
.facts h2{font-size:15px;text-transform:uppercase;letter-spacing:.06em;margin:0 0 10px;color:var(--navy)}
.facts dl{display:grid;grid-template-columns:minmax(120px,170px) 1fr;gap:6px 16px;margin:0}.facts dt{font-weight:700;color:var(--navy)}.facts dd{margin:0}
.body p{font-size:17px;margin:0 0 16px}
.why{border-top:1px solid var(--line);margin-top:28px;padding-top:20px}.why h2,.src h2{font-size:20px;color:var(--navy);margin:0 0 8px}
.src{border:1px solid var(--line);border-radius:8px;padding:16px 20px;margin-top:24px}.src p{margin:0}
.cta{background:var(--navy);color:#fff;border-radius:10px;padding:22px 24px;margin:32px 0;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
.cta strong{font-size:18px}.cta p{margin:4px 0 0;color:#dbe2f5;font-size:15px}
.tags{margin-top:20px;display:flex;flex-wrap:wrap;gap:6px}.tags span{font-size:13px;background:var(--bg);border:1px solid var(--line);border-radius:999px;padding:2px 10px;color:var(--muted)}
.crumbs{font-size:13px;color:var(--muted);margin-bottom:14px}.crumbs a{color:var(--muted)}
.spk{list-style:none;padding:0;margin:0}.spk li{border-bottom:1px solid var(--line);padding:12px 0;font-size:16px}.spk li:last-child{border-bottom:0}
.notice{background:#fff4d6;border-radius:8px;padding:12px 16px;margin:16px 0}
.about{max-width:760px;margin:0 auto;padding:36px 20px 56px}.about p,.about li{font-size:17px}
footer.site{background:var(--navy);color:#dbe2f5;font-size:14px}footer.site .wrap{padding:28px 20px;display:flex;flex-wrap:wrap;gap:24px;justify-content:space-between}footer.site a{color:#fff}
@media(max-width:640px){header.site .mailbar .wrap{justify-content:flex-start}.brand{gap:4px 12px}.brand span{border:0;padding:0;width:100%}.hdr-r{width:100%;justify-content:space-between}h1,article.post h1{font-size:28px}.facts dl{grid-template-columns:1fr}.top-links{display:flex;overflow-x:auto;width:100%;padding-bottom:6px}.top-links a{margin:0 14px 0 0;white-space:nowrap}.ev{grid-template-columns:72px 1fr;gap:12px;padding:14px}.date b{font-size:18px}}
"""

def org_ld():
    return {"@type": "Organization", "@id": SITE["org_url"] + "/#org", "name": SITE["org"], "legalName": SITE["org_legal"], "url": SITE["org_url"], "email": SITE["email"],
            "sameAs": ["https://www.wikidata.org/wiki/Q142106306", "https://www.linkedin.com/company/ullswater-investments", "https://www.youtube.com/@ullswaterinvestments", "https://www.ullswaterinvestments.com/"],
            "logo": {"@type": "ImageObject", "url": SITE["url"] + "/assets/logo.png", "width": 512, "height": 512}}

# Default language shared by all Ullswater sites (master copy: ullswater-www/scripts/ulang.js): the visitor's own
# EN/ES choice first, then country (Spain + Spanish-speaking Latin America -> Spanish, rest -> English).
def _ulang():
    js = re.sub(r"/\*.*?\*/", "", (SRC / "ulang.js").read_text(encoding="utf-8"), flags=re.S)
    return "<style>html.ulang-wait body{visibility:hidden}</style><script>" + "\n".join(l.strip() for l in js.splitlines() if l.strip()) + "</script>"
ULANG = _ulang()


def page(title, desc, path, body, ld=None, cur=None, noindex=False, og="website", bilingual=True):
    """path is the English path; the Spanish page lives at /es + path."""
    canon = SITE["url"] + P(path)
    # Webinars hub (/webinars/) is English only: in English it replaces the "Webinars" type listing; in Spanish it is linked as "Biblioteca de webinars (EN)".
    items = [("/calendar/", T("EU Agenda"), "calendar"), ("/", T("All events"), "home")] + [(f"/type/{k}/", TY(k)[0], k) for k in TYPES if k in USED and (ES() or k != "webinar")] + \
            [("@/webinars/", "Biblioteca de webinars (EN)" if ES() else "Webinars", "webinars"), ("/past/", T("Past events"), "past")]
    navs = "".join(f'<a href="{h[1:] if h.startswith("@") else P(h)}"{" aria-current=page" if k == cur else ""}>{E(t)}</a>' for h, t, k in items)
    alt = (f'<link rel="alternate" hreflang="en" href="{SITE["url"]}{path}"><link rel="alternate" hreflang="es" href="{SITE["url"]}/es{path}"><link rel="alternate" hreflang="x-default" href="{SITE["url"]}{path}">' if bilingual else "")
    switch = (f'<nav class="lang" aria-label="{T("Language")}"><a href="{path}" hreflang="en" lang="en"{"" if ES() else ' aria-current="true"'}>EN</a>'
              f'<a href="/es{path}" hreflang="es" lang="es"{' aria-current="true"' if ES() else ""}>ES</a></nav>' if bilingual else "")
    ld = list(ld or [])
    name = re.split(r" [·|] (EU Funding Events|Eventos de financiación UE|Ullswater)", title)[0].strip()
    if not noindex and not ld:
        ld.append({"@context": "https://schema.org", "@type": "CollectionPage" if path.startswith(("/type/", "/series/", "/calendar/", "/past/")) else "WebPage",
                   "name": name, "url": canon, "description": desc, "inLanguage": LANG, "publisher": org_ld()})
    if not noindex and path != "/" and not any(x.get("@type") == "BreadcrumbList" for x in ld):
        ld.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": T("EU funding events"), "item": SITE["url"] + P("/")},
            {"@type": "ListItem", "position": 2, "name": name, "item": canon}]})
    lds = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld)
    return f"""<!DOCTYPE html>
<html lang="{LANG}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{canon}">{alt}{ULANG}
<meta name="robots" content="{'noindex, follow' if noindex else 'index, follow, max-snippet:-1, max-image-preview:large'}">
<meta property="og:site_name" content="{E(S('name'))}"><meta property="og:type" content="{og}"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{canon}"><meta property="og:locale" content="{'es_ES' if ES() else 'en_GB'}"><meta property="og:image" content="{SITE['url']}/assets/og.png"><meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/rss+xml" title="{E(S('name'))}" href="{SITE['url']}{P('/feed.xml')}"><link rel="icon" href="/assets/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style>{lds}</head><body>
<header class="site"><div class="wrap"><a class="brand" href="{P('/')}" aria-label="Ullswater Investments · {E(S('short'))}"><img src="/assets/logo.svg" alt="Ullswater Investments" width="212" height="28"><span>{E(S('short'))}</span></a>
<div class="hdr-r"><nav class="top-links" aria-label="Ullswater Investments">{network("Events")}</nav>{switch}</div></div>
<div class="mailbar"><div class="wrap"><!--email_off--><a href="mailto:{SITE['email']}">✉ {SITE['email']}</a><!--/email_off--></div></div></header>
<nav class="cats" aria-label="{T('Event types')}"><div class="wrap">{navs}</div></nav>
<main>{body}</main>
<footer class="site"><div class="wrap"><div><img class="flogo" src="/assets/logo.svg" alt="Ullswater Investments" width="212" height="28" loading="lazy"><strong style="color:#fff">{E(SITE['org_legal'])}</strong><br>{T("EU Funding Advisors")} · Madrid: {E(SITE['address'])} · Brussels: {E(SITE['address_brussels'])}<br><!--email_off--><a href="mailto:{SITE['email']}">{SITE['email']}</a><!--/email_off--></div>
<div><a href="{SITE['org_url']}{'/es/' if ES() else ''}">ullswaterinvestments.com</a> · <a href="{S('news_url')}/">{T("EU Funding News")}</a> · <a href="{P('/about/')}">{T("Editorial policy")}</a> · <a href="/sitemap.xml">Sitemap</a><br>© {TODAY.year} {E(SITE['org_legal'])}</div></div></footer>
<script src="https://ullswater-ai.emilio-mulet-b52.workers.dev/widget.js" defer data-site="events"></script>
</body></html>"""

def load():
    ev = []
    for f in sorted((SRC / "events").glob("*.json")):
        e = json.loads(f.read_text(encoding="utf-8"))
        e["s"], e["e"] = datetime.date.fromisoformat(e["start"]), datetime.date.fromisoformat(e["end"])
        e["old_path"] = f"/{e['s'].year}/{e['s'].month:02d}/{e['slug']}/"
        e["path"] = f"/events/{e['slug']}/"
        ev.append(e)
    return sorted(ev, key=lambda x: (x["s"], x["title"]))

def load_webinars():
    ws = []
    for f in sorted((SRC / "webinars").glob("*.json")) if (SRC / "webinars").exists() else []:
        w = json.loads(f.read_text(encoding="utf-8"))
        w["d"] = datetime.date.fromisoformat(w["date"]); w["path"] = f"/webinars/{w['slug']}/"
        ws.append(w)
    return sorted(ws, key=lambda x: x["d"], reverse=True)

def wcard(w):
    note = ('<span class="tag b">Video</span>' if w.get("videos") else "") + ('<span class="tag c">Older edition</span>' if w.get("superseded_by") else "")
    return f"""<div class="ev"><div class="date"><b>{w['d'].day}</b><i>{MON_EN[w['d'].month-1][:3]} {w['d'].year}</i></div>
<div><div class="meta"><span class="tag">Library</span>{note}<span>{E(w['organiser'].split(',')[0])}</span><span>{E(PROGS[w['programme']])}</span></div>
<h3><a href="{w['path']}">{E(w['title'])}</a></h3><p>{E(w['summary'])}</p><p class="meta">Available: {E(w['materials'])}</p></div></div>"""

# Recorded webinars (Nov 2026): official YouTube recordings shown in our own page. Nothing loads from YouTube until the
# visitor presses play (thumbnail served from our site, then a youtube-nocookie.com player). Each build checks with
# YouTube's oEmbed service that the video is still public and embeddable; if not, the page falls back to the slides.
_YT = {}
def yt_ok(vid):
    if vid not in _YT:
        import urllib.request, urllib.error
        try:
            urllib.request.urlopen(urllib.request.Request(f"https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={vid}", headers={"User-Agent": "UllswaterEventsBot/1.0"}), timeout=20)
            _YT[vid] = True
        except urllib.error.HTTPError as e:
            _YT[vid] = e.code not in (401, 403, 404); print(f"video {vid}: HTTP {e.code}")
        except Exception as e:
            _YT[vid] = True; print(f"video {vid}: check skipped ({e})")
    return _YT[vid]
def yt_thumb(vid):
    """Copy the thumbnail into our site so the page does not call Google before play."""
    dest = OUT / "assets" / "video" / f"{vid}.jpg"
    if not dest.exists():
        try:
            import urllib.request
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(urllib.request.urlopen(urllib.request.Request(f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", headers={"User-Agent": "UllswaterEventsBot/1.0"}), timeout=20).read())
        except Exception as e:
            print(f"thumbnail {vid}: {e}"); return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    return f"/assets/video/{vid}.jpg"
def hms(t):
    h, r = divmod(int(t), 3600); m, s_ = divmod(r, 60)
    return f"{h}:{m:02d}:{s_:02d}" if h else f"{m}:{s_:02d}"
def dur_txt(t):
    h, m = divmod(round(t / 60), 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"
def iso_dur(t):
    h, r = divmod(int(t), 3600); m, s_ = divmod(r, 60)
    return f"PT{h}H{m}M{s_}S"
def watch(vid, t=0): return f"https://www.youtube.com/watch?v={vid}" + (f"&t={int(t)}s" if t else "")
def live_videos(w): return [v for v in w.get("videos", []) if yt_ok(v["youtube"])]

VIDEO_CSS = """<style>.vid{position:relative;aspect-ratio:16/9;background:#000;border-radius:10px;overflow:hidden;margin:20px 0 8px}
.vid a.poster,.vid iframe{position:absolute;inset:0;width:100%;height:100%;border:0;display:block}
.vid img{width:100%;height:100%;object-fit:cover;opacity:.85}.vid .play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:76px;height:54px;border-radius:14px;background:var(--gold);color:var(--navy);font-size:26px;display:flex;align-items:center;justify-content:center;box-shadow:0 4px 16px rgba(0,0,0,.35)}
.vid a.poster:hover .play,.vid a.poster:focus .play{background:#fff}.vid .note{position:absolute;left:0;right:0;bottom:0;background:linear-gradient(transparent,rgba(0,0,0,.75));color:#fff;font-size:13px;padding:22px 14px 10px}
.vcredit{font-size:13px;color:var(--muted);margin:0 0 6px}.vlabel{font-weight:700;color:var(--navy);margin:24px 0 0}
ol.chap{list-style:none;padding:0;margin:8px 0 0;border:1px solid var(--line);border-radius:8px}ol.chap li{border-top:1px solid var(--line)}ol.chap li:first-child{border-top:0}
ol.chap a{display:flex;gap:14px;padding:8px 14px;text-decoration:none;font-size:15px}ol.chap a:hover{background:var(--bg)}ol.chap time{font-variant-numeric:tabular-nums;font-weight:700;min-width:62px;color:#8a6a1c}
.chapnote{font-size:13px;color:var(--muted);margin:6px 0 0}</style>"""
VIDEO_JS = """<script>document.addEventListener('click',function(e){var a=e.target.closest('[data-yt]');if(!a)return;e.preventDefault();
var id=a.getAttribute('data-yt'),t=a.getAttribute('data-t')||0,box=document.getElementById('v-'+id);if(!box)return;
box.innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1&rel=0&start='+t+'" title="'+box.getAttribute('data-title')+'" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>';
if(a.closest('ol'))box.scrollIntoView({behavior:'smooth',block:'center'});});</script>"""

def video_block(w):
    vs = live_videos(w)
    if not vs:
        return '<div class="notice">The recording is no longer available on YouTube. The agenda and slides remain on the official page.</div>' if w.get("videos") else ""
    out = []
    for v in vs:
        vid, title = v["youtube"], E(w["title"] + (" · " + v["label"] if v.get("label") else ""))
        lab = f'<p class="vlabel">{E(v["label"])}</p>' if v.get("label") else ""
        out.append(f"""{lab}<div class="vid" id="v-{vid}" data-title="{title}"><a class="poster" href="{watch(vid)}" data-yt="{vid}" data-noext target="_blank" rel="noopener noreferrer" aria-label="Play the recording: {title} ({dur_txt(v['seconds'])})">
<img src="{yt_thumb(vid)}" alt="" width="480" height="360" loading="lazy"><span class="play" aria-hidden="true">▶</span><span class="note">Recording, {dur_txt(v['seconds'])}. The YouTube player loads only when you press play.</span></a></div>
<p class="vcredit">Video: {E(w['organiser'])}, published on the YouTube channel {E(v['channel'])}. <a href="{watch(vid)}">Watch on YouTube</a></p>""")
        if v.get("chapters"):
            li = "".join(f'<li><a href="{watch(vid, t)}" data-yt="{vid}" data-t="{t}" data-noext target="_blank" rel="noopener noreferrer"><time>{hms(t)}</time><span>{E(c)}</span></a></li>' for t, c in v["chapters"])
            src = "Chapters as published by the European Commission with the video." if v.get("chapters_source") == "official" else "Chapter index prepared by Ullswater Investments from the recording."
            out.append(f'<h3 style="color:var(--navy);margin:18px 0 0;font-size:17px">Jump to a section</h3><ol class="chap">{li}</ol><p class="chapnote">{src}</p>')
    return VIDEO_CSS + "".join(out) + VIDEO_JS

def video_ld(w, page_url):
    res = []
    for v in live_videos(w):
        vid = v["youtube"]
        x = {"@context": "https://schema.org", "@type": "VideoObject", "name": w["title"] + (" · " + v["label"] if v.get("label") else ""), "description": w["summary"],
             "thumbnailUrl": [f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"], "uploadDate": v["uploaded"], "duration": iso_dur(v["seconds"]),
             "embedUrl": f"https://www.youtube-nocookie.com/embed/{vid}", "url": page_url, "inLanguage": "en", "isAccessibleForFree": True,
             "publisher": {"@type": "Organization", "name": w["organiser"]}}
        ch = v.get("chapters") or []
        if ch:
            x["hasPart"] = [{"@type": "Clip", "name": c, "startOffset": t, "endOffset": (ch[i + 1][0] if i + 1 < len(ch) else v["seconds"]), "url": watch(vid, t)} for i, (t, c) in enumerate(ch)]
        res.append(x)
    return res

def webinar_ld(w):
    return {"@context": "https://schema.org", "@type": "Event", "name": w["title"], "description": w["summary"], "startDate": w["date"], "endDate": w["date"],
            "eventStatus": "https://schema.org/EventScheduled", "eventAttendanceMode": "https://schema.org/OnlineEventAttendanceMode",
            "location": {"@type": "VirtualLocation", "url": w["official_url"]}, "isAccessibleForFree": True, "inLanguage": "en",
            "organizer": {"@type": "Organization", "name": w["organiser"]}, "url": SITE["url"] + w["path"], "image": SITE["url"] + "/assets/og.png"}

def badge(e):
    st = STS(e.get("status", "scheduled"))
    return f'<span class="tag c">{E(st)}</span>' if st else ""

def card(e):
    return f"""<div class="ev"><div class="date"><b>{e['s'].day}{'–' + str(e['e'].day) if e['s'] != e['e'] and e['s'].month == e['e'].month else ''}</b><i>{MONTH(e['s'].month-1)[:3]} {e['s'].year}</i></div>
<div><div class="meta"><a class="tag{' b' if e['type'] == 'brokerage' else ''}" href="{'/webinars/' if e['type'] == 'webinar' and not ES() else P('/type/' + e['type'] + '/')}">{E(TY(e['type'])[1])}</a>{badge(e)}<span>{E(F(e, 'location'))}</span><span>{E(PG(e['programme']))}</span></div>
<h3><a href="{P(e['path'])}">{E(F(e, 'title'))}</a></h3><p>{E(F(e, 'summary'))}</p></div></div>"""

def by_month(evs):
    out, cur = [], None
    for e in evs:
        k = (e["s"].year, e["s"].month)
        if k != cur:
            if cur: out.append("</section>")
            out.append(f'<section class="month"><h2>{MONTH(k[1]-1).capitalize()} {k[0]}</h2>'); cur = k
        out.append(card(e))
    return "".join(out) + ("</section>" if cur else "")

def ics_esc(s): return str(s).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", " ")
def vevent(e):
    d1 = e["e"] + datetime.timedelta(days=1)
    return ["BEGIN:VEVENT", f"UID:{e['slug']}@{SITE['domain']}", f"DTSTAMP:{TODAY:%Y%m%d}T000000Z", f"DTSTART;VALUE=DATE:{e['s']:%Y%m%d}", f"DTEND;VALUE=DATE:{d1:%Y%m%d}",
            f"SUMMARY:{ics_esc(e['title'])}", f"LOCATION:{ics_esc(e['location'])}", f"DESCRIPTION:{ics_esc(e['summary'])}", f"URL:{SITE['url']}{e['path']}", "END:VEVENT"]
def ics(evs):
    return "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{SITE['org']}//{SITE['short']}//EN", f"X-WR-CALNAME:{SITE['short']}"] + [l for e in evs for l in vevent(e)] + ["END:VCALENDAR", ""])

def event_ld(e):
    mode = {"online": "OnlineEventAttendanceMode", "onsite": "OfflineEventAttendanceMode", "hybrid": "MixedEventAttendanceMode"}[e["mode"]]
    place = {"@type": "Place", "name": e["location"], "address": {"@type": "PostalAddress", "addressLocality": e["city"]}} if e.get("city") else None
    virt = {"@type": "VirtualLocation", "url": e["registration_url"]}
    loc = [x for x in (place if e["mode"] != "online" else None, virt if e["mode"] != "onsite" else None) if x]
    st = {"cancelled": "EventCancelled", "postponed": "EventPostponed"}.get(e.get("status"), "EventScheduled")
    return {"@context": "https://schema.org", "@type": "Event", "name": e["title"], "description": e["summary"], "startDate": e["start"], "endDate": e["end"],
            "eventStatus": f"https://schema.org/{st}", "eventAttendanceMode": f"https://schema.org/{mode}", "location": loc if len(loc) > 1 else loc[0],
            "organizer": {"@type": "Organization", "name": e["organiser"]}, "url": SITE["url"] + e["path"], "image": SITE["url"] + "/assets/og.png"}

def related(e, events):
    """Links to the call page(s), the programme's open calls and the other sessions of the same series."""
    li = [f'<li><a href="{call_url(c)}">{E(call_title(c))}</a>{T(": deadline, conditions and partners")}</li>' for c in e.get("calls", [])]
    li.append(f'<li><a href="{theme_url(e["programme"])}">{T("Open calls")}: {E(PG(e["programme"]))}</a></li>')
    if e.get("series"):
        li.append(f'<li><a href="{P("/series/" + e["series"] + "/")}">{T("All sessions of this series")}</a></li>')
    return f'<section class="src"><h2>{T("Related calls")}</h2><ul>{"".join(li)}</ul></section>'

def speakers_block(e):
    """Optional "speakers": [{"name", "role", "bio", "es": {"role", "bio"}}]."""
    sp = e.get("speakers") or []
    if not sp: return ""
    def g(x, k): return ((x.get("es") or {}).get(k) if ES() else None) or x.get(k, "")
    items = "".join(f'<li><strong>{E(x["name"])}</strong> · <span class="meta" style="display:inline">{E(g(x, "role"))}</span><br>{E(g(x, "bio"))}</li>' for x in sp)
    return f'<section class="why"><h2>{T("Moderators and speakers")}</h2><ul class="spk">{items}</ul></section>'

def links_block(e):
    """Optional "links": [{"label", "url", "label_es"}] to the official pages."""
    ls = e.get("links") or []
    if not ls: return ""
    items = "".join(f'<li><a href="{E(x["url"])}" rel="noopener" target="_blank">{E((x.get("label_es") if ES() else None) or x["label"])} ↗</a></li>' for x in ls)
    return f'<section class="src"><h2>{T("Official links")}</h2><ul>{items}</ul></section>'

def write(path, text):
    p = OUT / path.lstrip("/")
    if path.endswith("/"): p = p / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding="utf-8")

USED = set()

def lang_pages(events, up, past):
    """Reader-facing pages in the current LANG (English paths; Spanish under /es)."""
    if ES():
        cta = f'<div class="cta"><div><strong>¿Vas a un evento para formar un consorcio?</strong><p>Ullswater Investments ayuda a pymes, startups y centros tecnológicos a preparar propuestas de financiación europea.</p></div><a class="btn" href="{S("book_url")}">Habla con nosotros</a></div>'
    else:
        cta = f'<div class="cta"><div><strong>Going to an event to build a consortium?</strong><p>Ullswater Investments helps SMEs, start-ups and technology centres prepare EU funding proposals.</p></div><a class="btn" href="{SITE["book_url"]}">Talk to us</a></div>'
    site_ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": S("name"), "url": SITE["url"] + P("/"), "description": S("description"), "inLanguage": LANG, "publisher": org_ld(),
                "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE["url"] + P(e["path"]), "name": F(e, "title")} for i, e in enumerate(up)]}}]
    chips = "".join(f'<a href="{P("/programme/" + k + "/")}">{E(PG(k))}</a>' for k in PROGS if any(e["programme"] == k for e in up))
    n = {t: sum(e["type"] == t for e in up) for t in TYPES}
    if ES():
        stats = f'<ul class="stats"><li><strong>{len(up)}</strong>próximos eventos</li><li><strong>{n["info-day"]}</strong>jornadas informativas</li><li><strong>{n["brokerage"]}</strong>eventos de brokerage</li></ul>'
        hero = (f'<section class="hero"><div class="wrap"><p class="kicker">Eventos de financiación UE</p><h1>Eventos de financiación europea: jornadas informativas y brokerage</h1>'
                f'<p class="lead">Jornadas informativas oficiales y eventos de búsqueda de socios para formar consorcios y preparar propuestas para las convocatorias de 2027. Fechas y enlaces revisados el {nice(TODAY)}.</p>{stats}'
                f'<div class="actions"><a class="btn" href="/es/calendar/">Ver el Calendario Agenda UE</a><a class="btn ghost" href="/calendar.ics">Añadir todos a mi calendario</a><a class="btn ghost" href="{CALLS}/closing-soon/">Plazos de las convocatorias</a></div>')
        title = f"Eventos de financiación europea {TODAY.year}–{TODAY.year+1}: jornadas informativas y brokerage · {SITE['org']}"
    else:
        stats = f'<ul class="stats"><li><strong>{len(up)}</strong>upcoming events</li><li><strong>{n["info-day"]}</strong>info days</li><li><strong>{n["brokerage"]}</strong>brokerage events</li></ul>'
        hero = (f'<section class="hero"><div class="wrap"><p class="kicker">EU Funding Events</p><h1>EU funding events: info days and brokerage</h1>'
                f'<p class="lead">Official info days and partner-search events to build consortia and prepare proposals for the 2027 calls. Dates and links checked {nice(TODAY)}.</p>{stats}'
                f'<div class="actions"><a class="btn" href="/calendar/">Open the EU Agenda calendar</a><a class="btn ghost" href="/calendar.ics">Add all to my calendar</a><a class="btn ghost" href="{CALLS}/closing-soon/">Call deadlines</a></div>')
        title = f"EU funding events {TODAY.year}–{TODAY.year+1}: info days and brokerage · {SITE['org']}"
    write(P("/"), page(title, S("description"), "/", f'{hero}<nav class="chips" aria-label="{T("Programmes")}">{chips}</nav></div></section><div class="wrap">{by_month(up)}{cta}</div>', site_ld, cur="home"))
    for e in events:
        ended = e["e"] < TODAY
        noindex = ended and (TODAY - e["e"]).days > 90
        ended_note = f'<div class="notice">{T("This event has ended.")}</div>' if ended else ""
        only_en = '' if (not ES() or has_es(e)) else f'<p class="notice">{T("This event is only available in English for now.")}</p>'
        st = STS(e.get("status", "scheduled"))
        rows = [(T("Date"), span(e)), (T("Type"), TY(e["type"])[1]), (T("Format"), MD(e["mode"])), (T("Location"), F(e, "location")), (T("Organiser"), e["organiser"]), (T("Programme"), PG(e["programme"]))] + ([(T("Status"), st)] if st else [])
        dl = "".join(f"<dt>{E(a)}</dt><dd>{E(b)}</dd>" for a, b in rows)
        reg = "" if ended or e.get("status") in ("applications-closed", "cancelled") else f'<a class="btn" href="{E(e["registration_url"])}" rel="noopener">{T("Event page and registration")}</a>'
        ld = event_ld(e)
        if ES():
            ld = dict(ld, name=F(e, "title"), description=F(e, "summary"), url=SITE["url"] + P(e["path"]), inLanguage="es")
        write(P(e["path"]), page(f"{F(e, 'title')} · {span(e)}", F(e, "summary"), e["path"],
            f"""<article class="post"><div class="crumbs"><a href="{P('/')}">{T('Events')}</a> › <a href="{'/webinars/' if e['type'] == 'webinar' and not ES() else P('/type/' + e['type'] + '/')}">{E(TY(e['type'])[0])}</a></div>{only_en}<h1>{E(F(e, 'title'))}</h1><p class="dek">{E(F(e, 'summary'))}</p>{ended_note}
<section class="facts"><h2>{T('Key facts')}</h2><dl>{dl}</dl></section><div class="actions">{reg}<a class="btn ghost" href="{e['path']}event.ics">{T('Add to calendar')}</a><a class="btn ghost" href="{E(support_link((call_title(e['calls'][0]) if e.get('calls') else e['title']), SITE['url'] + P(e['path'])))}" target="_blank" rel="noopener">{T('Apply with our support')}</a></div>
<div class="body" style="margin-top:24px">{''.join(f'<p>{E(p)}</p>' for p in F(e, 'details'))}</div>{speakers_block(e)}{links_block(e)}
<section class="why"><h2>{T('Why it matters for applicants')}</h2><p>{E(F(e, 'why'))}</p></section>{related(e, events)}
<section class="src"><h2>{T('Source')}</h2><p><a href="{E(e['source_url'])}" rel="noopener">{E(e['source_name'])}</a> {T("— always confirm dates and registration on the organiser's page before you travel.")}</p></section>
<div class="tags">{''.join(f'<span>{E(t)}</span>' for t in F(e, 'tags', []))}</div>{cta}</article>""", [ld], cur=e["type"], noindex=noindex, og="article"))
    def listing(path, title, lead, evs, cur=None, noindex=False, calls_link=None):
        cl = f'<div class="actions"><a class="btn ghost" href="{calls_link}">{T("See the related open calls →")}</a></div>' if calls_link else ""
        empty = "<p style=padding:28px_0>No hay próximos eventos.</p>" if ES() else "<p style=padding:28px_0>No upcoming events listed.</p>"
        write(P(path), page(f"{title} · {S('short')}", lead, path, f'<section class="hero"><div class="wrap"><p class="kicker">{E(S("short"))}</p><h1>{E(title)}</h1><p class="lead">{E(lead)}</p>{cl}</div></section><div class="wrap">{by_month(evs) or empty.replace("_"," ")}{cta}</div>', cur=cur, noindex=noindex or not evs))
    for k in USED:
        listing(f"/type/{k}/", (f"Eventos de financiación UE: {TY(k)[0].lower()}" if ES() else f"EU funding events: {TYPES[k][0].lower()}"), TY(k)[2], [e for e in up if e["type"] == k], k)
    for k in {e["programme"] for e in events}:
        listing(f"/programme/{k}/", (f"Eventos de {PG(k)}" if ES() else f"{PROGS[k]} events"), (f"Próximos eventos de financiación europea de {PG(k)}." if ES() else f"Upcoming EU funding events for {PROGS[k]}."),
                [e for e in up if e["programme"] == k], calls_link=theme_url(k))
    for k in {e["series"] for e in events if e.get("series")}:
        sv = [e for e in events if e.get("series") == k]
        stitle = ((sv[0].get("es") or {}).get("series_title") if ES() else None) or sv[0].get("series_title", k)
        listing(f"/series/{k}/", stitle, ("Todas las sesiones de la serie, por orden de fecha." if ES() else "All sessions of the series, in date order."), [e for e in sv if e["e"] >= TODAY],
                calls_link=call_url(sv[0]["calls"][0]) if sv[0].get("calls") else None)
    if ES():
        listing("/past/", "Eventos de financiación europea ya celebrados", "Eventos ya celebrados, que se mantienen como referencia.", past, "past", noindex=not past)
        write(P("/about/"), page(f"Quiénes somos y política editorial · {S('short')}", "Cómo selecciona y comprueba Ullswater Investments los eventos de financiación europea que publica este sitio.", "/about/",
            f"""<div class="about"><h1>Sobre Eventos de financiación UE</h1><p>Eventos de financiación UE es una publicación de {E(SITE['org_legal'])}, firma de asesoramiento en financiación europea con sede en Madrid. Recoge eventos que ayudan a empresas, investigadores y consorcios a preparar propuestas de financiación europea.</p>
<h2>Cómo se comprueban los eventos</h2><ul><li>Cada evento enlaza a la página del organizador o a un Punto Nacional de Contacto o fuente de socios reconocida.</li><li>Las fechas, lugares y formatos se comprueban con esa fuente antes de publicar.</li><li>Nuestros comentarios sobre por qué importa un evento son análisis y no añaden datos nuevos.</li><li>Cada evento se publica en inglés y en español; la versión en español es una traducción fiel de la inglesa.</li><li>Confirma siempre los detalles con el organizador antes de inscribirte o viajar.</li></ul>
<p>Correcciones: <a href="mailto:{SITE['email']}">{SITE['email']}</a>.</p></div>"""))
    else:
        listing("/past/", "Past EU funding events", "Events already held, kept for reference.", past, "past", noindex=not past)
        write("/about/", page(f"About and editorial policy · {SITE['short']}", "How Ullswater Investments selects and checks the EU funding events listed on this site.", "/about/",
            f"""<div class="about"><h1>About EU Funding Events</h1><p>EU Funding Events is published by {E(SITE['org_legal'])}, a Madrid-based European funding advisory firm. It lists events that help companies, researchers and consortia prepare EU funding proposals.</p>
<h2>How events are checked</h2><ul><li>Every event links to the organiser's page or to a recognised National Contact Point or partner source.</li><li>Dates, locations and formats are checked against that source before publication.</li><li>Our comments on why an event matters are analysis and add no new facts.</li><li>Every event is published in English and Spanish; the Spanish version is a faithful translation of the English one.</li><li>Always confirm details with the organiser before registering or travelling.</li></ul>
<p>Corrections: <a href="mailto:{SITE['email']}">{SITE['email']}</a>.</p></div>"""))
    import agenda_page
    items, checked = agenda_page.load(SRC, up, (PROGS, PROGS_ES), TODAY)
    write(P("/calendar/"), page(("Calendario Agenda UE: fondos, normas y licitaciones · " if ES() else "EU Agenda calendar: funding, rules and tenders · ") + S("short"),
        ("Calendario europeo con consultas normativas, reuniones de las instituciones, jornadas, congresos y licitaciones, con enlace a la fuente." if ES() else "European calendar of consultations, institutional meetings, info days, conferences and public tenders, each linked to its source."), "/calendar/",
        agenda_page.body(items, checked, LANG, MON_ES if ES() else MON_EN, nice, lambda slug: P(f"/events/{slug}/"), cta), cur="calendar"))
    write(P("/agenda.ics"), agenda_page.ics(items, LANG, SITE, TODAY))
    if not ES(): write("/agenda.json", agenda_page.feed(items, checked, SITE))
    from email.utils import format_datetime
    now = format_datetime(datetime.datetime.now(datetime.timezone.utc))
    write(P("/feed.xml"), f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{E(S("name"))}</title><link>{SITE["url"]}{P("/")}</link><description>{E(S("description"))}</description><language>{LANG}</language><lastBuildDate>{now}</lastBuildDate>' +
          "".join(f'<item><title>{E(F(e, "title"))}</title><link>{SITE["url"]}{P(e["path"])}</link><guid>{SITE["url"]}{P(e["path"])}</guid><description>{E(span(e) + ". " + F(e, "summary"))}</description></item>' for e in up) + "</channel></rss>\n")

def build():
    global LANG
    events = load()
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir(); shutil.copytree(SRC / "assets", OUT / "assets")
    write("/.nojekyll", ""); write("/CNAME", SITE["domain"] + "\n"); write(f"/{KEY}.txt", KEY)
    USED.update(e["type"] for e in events)
    up = [e for e in events if e["e"] >= TODAY]; past = [e for e in reversed(events) if e["e"] < TODAY]
    for e in events:
        write(e["path"] + "event.ics", ics([e]))
    for LANG in ("en", "es"):
        lang_pages(events, up, past)
    LANG = "en"
    write("/calendar.ics", ics(up))
    # Webinars: upcoming live sessions (events of type webinar) + library of past sessions with official materials
    cta = f'<div class="cta"><div><strong>Preparing an EU funding proposal?</strong><p>Ullswater Investments helps SMEs, start-ups and technology centres prepare EU funding proposals.</p></div><a class="btn" href="{SITE["book_url"]}">Talk to us</a></div>'
    webinars = load_webinars(); WEB = {w["slug"]: w for w in webinars}
    live = [e for e in up if e["type"] == "webinar"]
    lib = "".join(f'<section class="month" id="{k}"><h2>{E(t)}</h2><p style="color:var(--muted);margin:-6px 0 14px">{E(d)}</p>' + "".join(wcard(w) for w in webinars if w["topic"] == k) + "</section>"
                  for k, (t, d) in TOPICS.items() if any(w["topic"] == k for w in webinars))
    jump = "".join(f'<a href="#{k}">{E(t)}</a>' for k, (t, d) in TOPICS.items() if any(w["topic"] == k for w in webinars))
    hub_ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "EU funding webinars", "url": SITE["url"] + "/webinars/", "publisher": org_ld(),
               "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE["url"] + x["path"], "name": x["title"]} for i, x in enumerate(live + webinars)]}}]
    write("/webinars/", page(f"EU funding webinars: live sessions and official materials · {SITE['short']}",
        "Upcoming EU funding webinars and a library of past European Commission webinars on Horizon Europe proposals, grant preparation and project management, with links to the official slides.", "/webinars/",
        f"""<section class="hero"><div class="wrap"><p class="kicker">EU Funding Events</p><h1>EU funding webinars</h1>
<p class="lead">Upcoming online sessions from the European Commission and other European bodies, and a library of past webinars you can watch here, with a summary, a chapter index and links to the official slides. Links checked {nice(TODAY)}.</p>
<ul class="stats"><li><strong>{len(live)}</strong>upcoming webinars</li><li><strong>{len(webinars)}</strong>in the library</li><li><strong>{sum(1 for w in webinars if live_videos(w))}</strong>with video</li></ul>
<nav class="chips" aria-label="Library topics"><a href="#live">Upcoming</a>{jump}</nav></div></section>
<div class="wrap"><section class="month" id="live"><h2>Upcoming webinars</h2>{"".join(card(e) for e in live) or "<p>No upcoming webinars listed right now. See the library below.</p>"}</section>
<h2 style="color:var(--navy);font-size:28px;margin:36px 0 0">Webinar library</h2><p style="color:var(--muted);margin:4px 0 0">Past sessions, grouped by project stage. Each page shows the official recording, summarises what was covered and links to the organiser's page with the agenda and slides. Start with the most recent edition of each session.</p>{lib}{cta}</div>""", hub_ld, cur="webinars", bilingual=False))
    for w in webinars:
        newer = WEB.get(w.get("superseded_by", ""))
        newer_note = f'<div class="notice">An updated edition is available: <a href="{newer["path"]}">{E(newer["title"])} ({nice(newer["d"])})</a>.</div>' if newer else ""
        rows = [("Date", nice(w["d"])), ("Time", w["time"]), ("Format", "Online webinar (already held)" + (", recording available" if live_videos(w) else "")), ("Organiser", w["organiser"]), ("Programme", PROGS[w["programme"]]), ("Topic", TOPICS[w["topic"]][0]), ("Available", w["materials"])]
        dl = "".join(f"<dt>{E(a)}</dt><dd>{E(b)}</dd>" for a, b in rows)
        same = [x for x in webinars if x["topic"] == w["topic"] and x is not w][:4]
        more = "".join(f'<li><a href="{x["path"]}">{E(x["title"])}</a> ({nice(x["d"])})</li>' for x in same)
        write(w["path"], page(f"{w['title']} · Webinar, {nice(w['d'])}", w["summary"], w["path"],
            f"""<article class="post"><div class="crumbs"><a href="/">Events</a> › <a href="/webinars/">Webinars</a> › <a href="/webinars/#{w['topic']}">{E(TOPICS[w['topic']][0])}</a></div><h1>{E(w['title'])}</h1><p class="dek">{E(w['summary'])}</p>{newer_note}
{video_block(w)}<section class="facts"><h2>Key facts</h2><dl>{dl}</dl></section><div class="actions"><a class="btn" href="{E(w['official_url'])}">Agenda and slides on the official page</a><a class="btn ghost" href="{E(support_link(w['title'], SITE['url'] + w['path']))}">Ask us about it</a></div>
<div class="body" style="margin-top:24px"><h2 style="font-size:20px;color:var(--navy)">What it covers</h2><ul>{''.join(f'<li>{E(c)}</li>' for c in w['covers'])}</ul></div>
<section class="why"><h2>Why it matters for applicants</h2><p>{E(w['why'])}</p></section>
<section class="src"><h2>Related</h2><ul><li><a href="{theme_url(w['programme'])}">Open calls: {E(PROGS[w['programme']])}</a></li><li><a href="/webinars/#live">Upcoming webinars</a></li>{more}</ul></section>
<section class="src"><h2>Source</h2><p><a href="{E(w['official_url'])}">Official event page</a> · listed by <a href="{E(w['source_url'])}">{E(w['source_name'])}</a>. Materials and recordings belong to the organiser: slides are linked and videos are shown with YouTube's official player, never copied.</p></section>
<div class="tags">{''.join(f'<span>{E(t)}</span>' for t in w['tags'])}</div>{cta}</article>""", [webinar_ld(w)] + video_ld(w, SITE["url"] + w["path"]), cur="webinars", og="article", bilingual=False))
    write("/_redirects", "".join(f"{e['old_path']} {e['path']} 301\n{e['old_path']}event.ics {e['path']}event.ics 301\n" for e in events))
    # Machine-readable feed (used by calls.ullswaterinvestments.com to show events per call)
    feed = [{k: e.get(k) for k in ("slug", "title", "start", "end", "type", "programme", "mode", "location", "organiser", "summary", "registration_url", "status")}
            | {"url": SITE["url"] + e["path"], "url_es": SITE["url"] + "/es" + e["path"], "theme": THEME.get(e["programme"]), "calls": e.get("calls", [])}
            | {k + "_es": (e.get("es") or {}).get(k) for k in ("title", "summary", "location") if (e.get("es") or {}).get(k)} for e in up]
    write("/events.json", json.dumps({"updated": str(TODAY), "events": feed}, ensure_ascii=False, indent=1, default=str))
    write("/404.html", page(f"Page not found · {SITE['short']}", "Page not found.", "/404.html", '<div class="about"><h1>Page not found</h1><p><a href="/">See upcoming EU funding events</a> · <a href="/es/">Ver los próximos eventos en español</a>.</p></div>', noindex=True, bilingual=False))
    urls = [("/", TODAY.isoformat()), ("/calendar/", TODAY.isoformat()), ("/about/", TODAY.isoformat())] + [(f"/type/{k}/", TODAY.isoformat()) for k in sorted(USED) if any(e["type"] == k for e in up)] + \
           [(f"/programme/{k}/", TODAY.isoformat()) for k in sorted({e["programme"] for e in up})] + [(f"/series/{k}/", TODAY.isoformat()) for k in sorted({e["series"] for e in up if e.get("series")})] + \
           [(e["path"], TODAY.isoformat()) for e in events if not (e["e"] < TODAY and (TODAY - e["e"]).days > 90)]
    alts = lambda u: (f'<xhtml:link rel="alternate" hreflang="en" href="{SITE["url"]}{u}"/><xhtml:link rel="alternate" hreflang="es" href="{SITE["url"]}/es{u}"/><xhtml:link rel="alternate" hreflang="x-default" href="{SITE["url"]}{u}"/>')
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">' + "".join(f"<url><loc>{SITE['url']}{pre}{u}</loc><lastmod>{d}</lastmod>{alts(u)}</url>" for u, d in urls for pre in ("", "/es")) + "".join(f"<url><loc>{SITE['url']}{u}</loc><lastmod>{TODAY.isoformat()}</lastmod></url>" for u in ["/webinars/"] + [w["path"] for w in webinars]) + "</urlset>\n")
    bots = ["*", "Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "GPTBot", "PerplexityBot", "ClaudeBot", "Claude-SearchBot", "Claude-User", "Google-Extended", "Applebot", "DuckDuckBot"]
    write("/robots.txt", f"# {SITE['name']}\n\n" + "".join(f"User-agent: {b}\nAllow: /\n\n" for b in bots) + f"Sitemap: {SITE['url']}/sitemap.xml\n")
    write("/llms.txt", "\n".join([f"# {SITE['name']}", "", f"> {SITE['description']}", "", f"Languages: English (this site) and Spanish ({SITE['url']}/es/).", "", "## Upcoming events", ""] + [f"- [{e['title']}]({SITE['url']}{e['path']}): {span(e)}, {e['location']}." for e in up] + ["", "## Webinar library", "", f"- [EU funding webinars]({SITE['url']}/webinars/): upcoming webinars and past European Commission webinars with official slides."] + [f"- [{w['title']}]({SITE['url']}{w['path']}): {nice(w['d'])}, {w['organiser']}." for w in webinars] + ["", "## Related", "", f"- [EU Funding News]({SITE['news_url']}/)", f"- [Open EU funding calls]({CALLS}/)", "", "## Full text", "", f"- [llms-full.txt]({SITE['url']}/llms-full.txt): every upcoming event with dates, place, organiser and summary", ""]))
    full = [f"# {SITE['name']}: full text of upcoming events", "", f"> {SITE['description']} Published by Ullswater Investments S.L., EU funding advisors in Madrid and Brussels ({SITE['org_url']}/).", ""]
    for e in up:
        full += [f"## {e['title']}", f"URL: {SITE['url']}{e['path']}", f"- When: {span(e)}", f"- Where: {e['location']}", f"- Organiser: {e['organiser']}"]
        if e.get("registration_url"):
            full.append(f"- Registration: {e['registration_url']}")
        if e.get("source_url"):
            full.append(f"- Official source: {e['source_url']}")
        full += ["", e.get("summary", "")] + [d for d in (e.get("details") or []) if isinstance(d, str)] + ([f"Why it matters: {e['why']}"] if e.get("why") else []) + [""]
    write("/llms-full.txt", "\n".join(full))
    import extlinks; extlinks.run(OUT)  # external links open in a new tab (shared rule, see src/extlinks.py)
    print(f"Built {len(events)} events, {len(webinars)} library webinars ({len(up)} upcoming) -> {OUT}")

if __name__ == "__main__":
    build()
