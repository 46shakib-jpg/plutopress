#!/usr/bin/env python3
"""Plutopress Jobs builder — stdlib only. Aggregates public job APIs, links to originals."""
import html, json, re, shutil, sys, urllib.request, urllib.parse
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DOMAIN="plutopress.news"
UA="Plutopress/1.0 (+https://plutopress.news) job aggregator"
CATEGORIES=["Hospitality","Healthcare","IT/Tech","Construction","Retail/Sales","Office/Admin","Driving/Delivery","Cleaning","Warehouse","Education","Finance","Engineering","Remote","Other"]
COLOURS={"Hospitality":"#c2185b","Healthcare":"#00838f","IT/Tech":"#0057b8","Construction":"#e07b00","Retail/Sales":"#8e24aa","Office/Admin":"#0f6b4f","Driving/Delivery":"#5b2d8e","Cleaning":"#00897b","Warehouse":"#6d4c41","Education":"#3949ab","Finance":"#2e7d32","Engineering":"#455a64","Remote":"#b30d1d","Other":"#616161"}
KEYWORDS={
"Hospitality":["hotel","restaurant","chef","waiter","waitress","kitchen","barista","hospitality","housekeeping","cook","bartender","receptionist","koch","kellner","gastronomie"],
"Healthcare":["nurse","doctor","health","medical","clinic","patient","pharmacy","therapist","caregiver","dental","hospital","pflege","arzt","kranken"],
"IT/Tech":["software","developer","engineer","devops","data ","programming","frontend","backend","full stack","full-stack","machine learning","cybersecurity","system administrator","network","cloud","python","javascript","informatik","fachinformatiker"],
"Construction":["construction","electrician","plumber","carpenter","builder","civil","site manager","welder","mason","bau","elektriker","installateur"],
"Retail/Sales":["retail","shop assistant","store manager","cashier","merchandis","sales assistant","verkauf","verkäufer","kasse"],
"Office/Admin":["office","admin","assistant","marketing","account manager","operations","human resources","customer support","sales","manager","coordinator","büro","sachbearbeiter","assistenz"],
"Driving/Delivery":["driver","driving","delivery","courier","truck","logistics","fahrer","liefer","transport"],
"Cleaning":["cleaner","cleaning","clean","janitor","janitorial","facility","housekeeper","housekeeping","reinigung","putz","hauswirtschaft"],
"Warehouse":["warehouse","forklift","picker","packer","stockroom","lager","kommissionier","stapler"],
"Education":["teacher","education","tutor","school","training","instructor","lehrer","erzieher","ausbildung","pädagog"],
"Finance":["finance","accounting","accountant","bookkeep","payroll","banking","insurance","buchhaltung","finanzen","steuer"],
"Engineering":["engineering","mechanical","electrical engineer","civil engineer","industrial","manufacturing","ingenieur","techniker","maschinenbau"],
}
def fetch_json(url):
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=20) as r: return json.loads(r.read().decode("utf-8","ignore"))
def clean(raw,limit=260):
    t=re.sub(r"<[^>]+>"," ",raw or ""); t=html.unescape(t); t=re.sub(r"\s+"," ",t).strip()
    return t[:limit].rsplit(" ",1)[0]+"…" if len(t)>limit else t
def esc(s): return html.escape(str(s or ""),quote=True)
def parse_date(v):
    if not v: return None
    if isinstance(v,(int,float)):
        try: return datetime.fromtimestamp(v,timezone.utc)
        except Exception: return None
    try:
        d=datetime.fromisoformat(str(v).replace("Z","+00:00")); return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception: return None
def classify(job):
    text=(job["title"]+" "+job["company"]+" "+" ".join(job.get("tags",[]))+" "+job["summary"][:200]).lower()
    cats=[c for c,words in KEYWORDS.items() if any(w in text for w in words)]
    if job.get("remote") or "remote" in (job["location"]+" "+text).lower(): cats.append("Remote")
    return cats or ["Other"]

COUNTRIES=[
 ("Malta","🇲🇹",["malta","valletta","sliema","st julian","birkirkara"]),
 ("Germany","🇩🇪",["germany","deutschland","berlin","hamburg","munich","münchen","köln","cologne","frankfurt","stuttgart","düsseldorf","dortmund","essen","leipzig","bremen","dresden","hannover","nürnberg","ingolstadt","gaimersheim"]),
 ("United Kingdom","🇬🇧",["united kingdom","uk only","london","england","scotland","wales","bristol","manchester","birmingham","leeds","glasgow","edinburgh"]),
 ("USA","🇺🇸",["usa","us only","united states","new york","california","texas","florida","chicago","seattle","austin","boston","denver","los angeles","san francisco"]),
 ("France","🇫🇷",["france","paris","lyon","marseille","toulouse","nantes","bordeaux","lille"]),
 ("Netherlands","🇳🇱",["netherlands","nederland","amsterdam","rotterdam","utrecht","eindhoven","noord-holland","den haag"]),
 ("Switzerland","🇨🇭",["switzerland","zürich","zurich","basel","geneva","bern","stans","nidwalden","lausanne"]),
 ("Canada","🇨🇦",["canada","toronto","vancouver","montreal","ottawa","calgary"]),
 ("Spain","🇪🇸",["spain","madrid","barcelona","valencia","seville"]),
 ("Italy","🇮🇹",["italy","italia","rome","milan","milano","naples","turin"]),
 ("Ireland","🇮🇪",["ireland","dublin","cork","galway"]),
 ("Poland","🇵🇱",["poland","warsaw","krakow","kraków","wroclaw","poznan"]),
 ("Portugal","🇵🇹",["portugal","lisbon","porto"]),
 ("Austria","🇦🇹",["austria","österreich","vienna","wien","graz","salzburg"]),
 ("Belgium","🇧🇪",["belgium","brussels","antwerp","ghent"]),
 ("Sweden","🇸🇪",["sweden","stockholm","gothenburg"]),
 ("Norway","🇳🇴",["norway","oslo","bergen"]),
 ("Denmark","🇩🇰",["denmark","copenhagen"]),
 ("Finland","🇫🇮",["finland","helsinki"]),
 ("Australia","🇦🇺",["australia","sydney","melbourne","brisbane","perth"]),
 ("India","🇮🇳",["india","bangalore","bengaluru","mumbai","delhi","hyderabad","pune"]),
 ("UAE","🇦🇪",["uae","united arab emirates","dubai","abu dhabi"]),
 ("Worldwide","🌐",["worldwide","anywhere","global","europe","emea","asia"]),
]
def country_of(job):
    loc=(job.get("location") or "").lower()
    for name,flag,keys in COUNTRIES:
        if any(k in loc for k in keys): return name,flag
    if "remote" in loc: return "Remote","🏠"
    if job.get("source")=="Arbeitnow": return "Germany","🇩🇪"
    if job.get("remote"): return "Remote","🏠"
    return "Worldwide","🌐"

def add(jobs,**kw):
    if kw.get("title") and kw.get("link","").startswith("http"):
        kw.setdefault("company","Company"); kw.setdefault("location","Remote"); kw.setdefault("type","Full-time")
        kw.setdefault("salary",""); kw.setdefault("logo",""); kw.setdefault("tags",[]); kw.setdefault("remote",False)
        kw["summary"]=clean(kw.get("summary","")); kw["published"]=parse_date(kw.get("published"))
        kw["categories"]=classify(kw); kw["country"],kw["flag"]=country_of(kw); jobs.append(kw)
def collect():
    jobs=[]; report=[]
    def run(name,fn):
        before=len(jobs)
        try: fn(); report.append((name,len(jobs)-before,None))
        except Exception as e: report.append((name,len(jobs)-before,f"{type(e).__name__}: {e}"))
    def remoteok():
        d=fetch_json("https://remoteok.com/api")
        for j in d[1:]:
            sal=f"${j['salary_min']:,}–${j.get('salary_max',0):,}" if j.get("salary_min") else ""
            add(jobs,title=j.get("position"),company=j.get("company"),link=j.get("url"),location=j.get("location") or "Remote",salary=sal,logo=j.get("company_logo") or j.get("logo"),tags=j.get("tags") or [],summary=j.get("description"),source="Remote OK",published=j.get("date"),remote=True)
    def arbeitnow():
        for page in range(1,16):
            d=fetch_json(f"https://www.arbeitnow.com/api/job-board-api?page={page}")
            if not d.get("data"): break
            for j in d["data"]:
                add(jobs,title=j.get("title"),company=j.get("company_name"),link=j.get("url"),location=j.get("location") or "Germany",type=", ".join(j.get("job_types") or []) or "Full-time",tags=j.get("tags") or [],summary=j.get("description"),source="Arbeitnow",published=j.get("created_at"),remote=bool(j.get("remote")))
    def jobicy():
        for ind in ["","engineering","healthcare","education","sales","marketing","finance","design","support","operations"]:
            url="https://jobicy.com/api/v2/remote-jobs?count=100"+(f"&industry={ind}" if ind else "")
            try: d=fetch_json(url)
            except Exception: continue
            for j in d.get("jobs",[]):
                add(jobs,title=j.get("jobTitle"),company=j.get("companyName"),link=j.get("url"),location=j.get("jobGeo") or "Remote",type=", ".join(j.get("jobType") or []),logo=j.get("companyLogo"),tags=j.get("jobIndustry") or [],summary=j.get("jobExcerpt") or j.get("jobDescription"),source="Jobicy",published=j.get("pubDate"),remote=True)
    def himalayas():
        cursor=None
        for _ in range(40):
            url="https://himalayas.app/jobs/api?limit=20"+(f"&cursor={cursor}" if cursor else "")
            d=fetch_json(url)
            for j in d.get("jobs",[]):
                sal=f"{j.get('currency') or ''} {j['minSalary']:,}–{j.get('maxSalary') or ''}" if j.get("minSalary") else ""
                add(jobs,title=j.get("title"),company=j.get("companyName"),link=j.get("applicationLink") or j.get("guid"),location=", ".join(j.get("locationRestrictions") or []) or "Remote",type=j.get("employmentType") or "Full-time",salary=sal,logo=j.get("companyLogo"),tags=(j.get("parentCategories") or [])+(j.get("categories") or []),summary=j.get("excerpt") or j.get("description"),source="Himalayas",published=j.get("pubDate"),remote=True)
            cursor=d.get("nextCursor")
            if not cursor: break
    def remotive():
        d=fetch_json("https://remotive.com/api/remote-jobs?limit=100")
        for j in d.get("jobs",[]):
            add(jobs,title=j.get("title"),company=j.get("company_name"),link=j.get("url"),location=j.get("candidate_required_location") or "Remote",type=(j.get("job_type") or "full_time").replace("_"," ").title(),salary=j.get("salary") or "",logo=j.get("company_logo"),tags=[j.get("category","")]+(j.get("tags") or []),summary=j.get("description"),source="Remotive",published=j.get("publication_date"),remote=True)
    def nomads():
        d=fetch_json("https://www.workingnomads.com/api/exposed_jobs/")
        for j in d:
            add(jobs,title=j.get("title"),company=j.get("company_name"),link=j.get("url"),location=j.get("location") or "Remote",tags=[j.get("category_name","")],summary=j.get("description"),source="Working Nomads",published=j.get("pub_date"),remote=True)
    def alfred():
        req=urllib.request.Request("https://alfred.com.mt/sitemap-jobs.xml",headers={"User-Agent":UA})
        xml=urllib.request.urlopen(req,timeout=20).read().decode("utf-8","ignore")
        for link,mod in re.findall(r"<loc>(https://alfred\.com\.mt/job/[^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>",xml):
            slug=urllib.parse.unquote(link.rstrip("/").split("/")[-1])
            title=re.sub(r"-\d+$","",slug).replace("-"," ").title()
            add(jobs,title=title,company="Malta employer via Alfred",link=link,location="Malta",summary="Malta job listed on Alfred. Open the original Alfred listing for company, details and application.",source="Alfred Malta",published=mod,remote=False)
    for name,fn in [("Remote OK",remoteok),("Arbeitnow",arbeitnow),("Jobicy",jobicy),("Himalayas",himalayas),("Remotive",remotive),("Working Nomads",nomads),("Alfred Malta",alfred)]:
        run(name,fn)
    seen=set(); unique=[]
    for j in jobs:
        k=j["link"].lower().strip()
        if k not in seen: seen.add(k); unique.append(j)
    unique.sort(key=lambda j:(j["country"]=="Malta",j["published"] or datetime.min.replace(tzinfo=timezone.utc)),reverse=True)
    return unique[:3500],report
def ago(dt,now):
    if not dt: return "Recently"
    s=max(0,int((now-dt).total_seconds()))
    if s<3600: return f"{max(1,s//60)}m ago"
    if s<86400: return f"{s//3600}h ago"
    return f"{s//86400}d ago"
def card(j,now):
    logo=f'<img src="{esc(j["logo"])}" alt="" loading="lazy" onerror="this.remove()">' if j["logo"].startswith("http") else '<span class="initial">'+esc(j["company"][:1].upper())+'</span>'
    sal=f'<span class="salary">{esc(j["salary"])}</span>' if j["salary"] else ""
    return f'''<article class="card" data-categories="{esc(','.join(j['categories']))}" data-country="{esc(j['country'].lower())}" data-search="{esc((j['title']+' '+j['company']+' '+j['location']+' '+j['country']).lower())}">
      <div class="card-top"><div class="logo">{logo}</div><span class="badge">{esc(j['categories'][0])}</span></div>
      <h3>{esc(j['title'])}</h3><p class="company">{esc(j['company'])}</p>
      <p class="meta">{esc(j['flag'])} {esc(j['country'])} · 📍 {esc(j['location'])} · {esc(j['type'])} · {ago(j['published'],now)}</p>{sal}
      <p class="summary">{esc(j['summary'])}</p>
      <div class="card-foot"><span>via {esc(j['source'])}</span><a href="{esc(j['link'])}" target="_blank" rel="noopener">Apply on original site →</a></div></article>'''

def render(jobs,now):
    by={c:[j for j in jobs if c in j["categories"]] for c in CATEGORIES}
    from collections import Counter
    cc=Counter((j["country"],j["flag"]) for j in jobs)
    # flag bar: All, Remote, Malta first, then by count
    ordered=[]
    for name,flag in [("All","🌍"),("Remote","🏠"),("Malta","🇲🇹")]:
        cnt=len(jobs) if name=="All" else cc.get((name,flag),0)
        ordered.append((name,flag,cnt))
    for (name,flag),cnt in cc.most_common():
        if name not in ("Remote","Malta"): ordered.append((name,flag,cnt))
    flags="".join(f'<button class="flag-btn{" active" if n=="All" else ""}" data-country="{esc(n.lower())}"><span class="flag">{f}</span>{esc(n)} <small>{cnt}</small></button>' for n,f,cnt in ordered)
    nav='<button class="nav-btn active" data-filter="All">All Jobs <small>'+str(len(jobs))+'</small></button>'+"".join(f'<button class="nav-btn" data-filter="{c}">{c} <small>{len(by[c])}</small></button>' for c in CATEGORIES)
    ticker=" &nbsp;•&nbsp; ".join(esc(j["flag"]+" "+j["title"]+" — "+j["company"]) for j in jobs[:12])
    cards="".join(card(j,now) for j in jobs)
    updated=now.strftime("%d %b %Y, %H:%M UTC")
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Plutopress Jobs — Find Jobs by Country, Apply on the Original Site</title>
<meta name="description" content="Plutopress Jobs collects fresh jobs of all kinds from trusted job websites. Search by job or country, apply on the original site.">
<style>
*{{box-sizing:border-box}}body{{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#fff;color:#17202a}}
header{{position:sticky;top:0;z-index:20;background:rgba(255,255,255,.92);backdrop-filter:blur(14px);border-bottom:1px solid #eee}}
.bar{{max-width:1180px;margin:auto;padding:14px 20px;display:flex;align-items:center;gap:14px;justify-content:space-between}}
.logo-main{{display:flex;align-items:center;gap:11px;font-family:Georgia,serif;font-size:1.65rem;font-weight:800}}
.globe{{width:42px;height:42px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#ff7a7a,#c40000 65%);color:#fff;display:grid;place-items:center;font-size:22px;box-shadow:0 8px 22px rgba(196,0,0,.28)}}
.logo-main b{{color:#c40000}}.tag{{font-size:.72rem;letter-spacing:.18em;text-transform:uppercase;color:#777}}
.hero{{max-width:1180px;margin:auto;padding:44px 20px 22px;text-align:center}}
.hero h1{{font-family:Georgia,serif;font-size:clamp(2.2rem,6vw,4.4rem);line-height:1.02;margin:0 0 14px}}
.hero h1 em{{color:#c40000;font-style:normal}}.hero p{{color:#5b6770;font-size:1.12rem;max-width:720px;margin:auto}}
.searches{{max-width:820px;margin:24px auto 8px;display:grid;grid-template-columns:1.3fr 1fr;gap:10px}}
.search{{display:flex;box-shadow:0 14px 36px rgba(0,0,0,.10);border:1px solid #eee;border-radius:999px;overflow:hidden;background:#fff}}
.search span{{padding:15px 0 15px 16px}}.search input{{flex:1;border:0;padding:15px 12px;font-size:1rem;outline:0;min-width:0}}
.stats{{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-top:16px}}.stats span{{background:#fff5f5;border:1px solid #ffd7d7;padding:8px 14px;border-radius:999px;font-weight:700}}
.ticker{{background:linear-gradient(90deg,#8f0000,#c40000,#8f0000);color:#fff;overflow:hidden;white-space:nowrap;padding:10px 0;font-weight:700}}
.ticker div{{display:inline-block;animation:tick 45s linear infinite}}@keyframes tick{{to{{transform:translateX(-50%)}}}}
.flags{{background:#fffaf5;border-bottom:1px solid #f0e2d0}}
.flags-in{{max-width:1180px;margin:auto;padding:10px 16px;display:flex;gap:8px;overflow-x:auto;-webkit-overflow-scrolling:touch}}
.flag-btn{{border:1px solid #ead9c2;background:#fff;border-radius:999px;padding:8px 13px;font-weight:800;cursor:pointer;white-space:nowrap;font-size:.92rem}}
.flag-btn .flag{{font-size:1.15rem;margin-right:5px}}.flag-btn.active{{background:#17202a;color:#fff;border-color:#17202a}}.flag-btn small{{opacity:.7}}
nav{{position:sticky;top:71px;z-index:15;background:rgba(255,255,255,.94);backdrop-filter:blur(12px);border-bottom:1px solid #eee}}
.nav-in{{max-width:1180px;margin:auto;padding:10px 16px;display:flex;gap:8px;overflow-x:auto;-webkit-overflow-scrolling:touch}}
.nav-btn{{border:1px solid #e5e5e5;background:#fff;border-radius:999px;padding:9px 15px;font-weight:800;cursor:pointer;white-space:nowrap}}
.nav-btn.active{{background:#c40000;color:#fff;border-color:#c40000}}.nav-btn small{{opacity:.75}}
main{{max-width:1180px;margin:auto;padding:18px 20px 50px}}
.sec-head{{display:flex;justify-content:space-between;align-items:end;border-bottom:3px solid #17202a;padding-bottom:8px;margin-bottom:18px}}
.sec-head h2{{font-family:Georgia,serif;font-size:2rem;margin:0}}.sec-head span{{color:#777;font-weight:700}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:18px}}
.card{{background:#fff;border:1px solid #ececec;border-radius:22px;padding:20px;box-shadow:0 10px 30px rgba(0,0,0,.06);display:flex;flex-direction:column;gap:8px;transition:.25s}}
.card:hover{{transform:translateY(-4px);box-shadow:0 20px 44px rgba(0,0,0,.11)}}
.card-top{{display:flex;justify-content:space-between;align-items:center}}.logo{{width:48px;height:48px;border-radius:14px;background:#fff5f5;display:grid;place-items:center;overflow:hidden;font-weight:900;color:#c40000;font-size:1.3rem}}
.logo img{{width:100%;height:100%;object-fit:contain}}.badge{{background:#17202a;color:#fff;padding:5px 10px;border-radius:999px;font-size:.72rem;font-weight:800}}
.card h3{{margin:4px 0 0;font-size:1.18rem;line-height:1.25}}.company{{margin:0;font-weight:800;color:#c40000}}.meta{{margin:0;color:#667;font-size:.9rem}}
.salary{{font-weight:900;color:#0f6b4f}}.summary{{color:#5b6770;line-height:1.5;display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}}
.card-foot{{margin-top:auto;display:flex;justify-content:space-between;gap:10px;align-items:center;border-top:1px solid #f0f0f0;padding-top:14px}}
.card-foot span{{color:#888;font-size:.82rem}}.card-foot a{{background:#c40000;color:#fff;text-decoration:none;font-weight:800;padding:10px 13px;border-radius:999px;font-size:.86rem}}
#more{{display:block;margin:26px auto;border:0;background:#17202a;color:#fff;padding:14px 28px;border-radius:999px;font-weight:800;cursor:pointer}}
footer{{background:#141a20;color:#d8dee4;padding:38px 20px;text-align:center}}footer b{{color:#fff}}
@media(max-width:640px){{.tag{{display:none}}.grid{{grid-template-columns:1fr}}.searches{{grid-template-columns:1fr}}nav{{top:70px}}}}
</style></head><body>
<header><div class="bar"><div class="logo-main"><span class="globe">◎</span><span>PLUTO<b>PRESS</b></span></div><div class="tag">Jobs · Updated hourly</div></div></header>
<section class="hero"><h1>Find your next <em>job</em>.</h1><p>All kinds of jobs, collected from trusted job websites. Search by job or country, then apply safely on the original website.</p>
<div class="searches">
<label class="search"><span>🔎</span><input id="q" placeholder="Search job or company…"></label>
<label class="search"><span>🌍</span><input id="cq" placeholder="Search country…"></label>
</div>
<div class="stats"><span>{len(jobs)} jobs</span><span>{len(CATEGORIES)} categories</span><span>Updated {updated}</span></div></section>
<div class="ticker"><div>{ticker} &nbsp;•&nbsp; {ticker}</div></div>
<div class="flags"><div class="flags-in">{flags}</div></div>
<nav><div class="nav-in">{nav}</div></nav>
<main><div class="sec-head"><h2 id="title">Latest Jobs</h2><span id="count"></span></div>
<div class="grid" id="grid">{cards}</div>
<p id="none" hidden style="text-align:center;color:#777;padding:30px">No jobs found. Try another job or country.</p>
<button id="more">Show more jobs</button></main>
<footer><p><b>PLUTOPRESS JOBS</b></p><p>Jobs are collected from Remote OK, Arbeitnow, Jobicy, Himalayas, Remotive, Working Nomads and Alfred Malta. Plutopress does not employ you — always apply on the original website linked on each job.</p><p>Updated hourly · {updated}</p></footer>
<script>
let cat='All',country='all',limit=60;
const cards=[...document.querySelectorAll('.card')],q=document.getElementById('q'),cq=document.getElementById('cq');
function apply(){{
 const v=q.value.trim().toLowerCase(),cv=cq.value.trim().toLowerCase();let shown=0,total=0;
 cards.forEach(c=>{{
  const okCat=cat==='All'||c.dataset.categories.split(',').includes(cat);
  const okCountry=(country==='all'||c.dataset.country===country)&&(!cv||c.dataset.country.includes(cv)||c.dataset.search.includes(cv));
  const okSearch=!v||c.dataset.search.includes(v);
  const ok=okCat&&okCountry&&okSearch; if(ok)total++;
  c.style.display=(ok&&shown<limit)?'flex':'none'; if(ok&&shown<limit)shown++;
 }});
 document.getElementById('count').textContent=total+' jobs';
 document.getElementById('title').textContent=(cat==='All'?'Latest Jobs':cat+' Jobs')+(country!=='all'?' · '+country.charAt(0).toUpperCase()+country.slice(1):'');
 document.getElementById('none').hidden=total>0;
 document.getElementById('more').style.display=total>limit?'block':'none';
}}
document.querySelectorAll('.nav-btn').forEach(b=>b.onclick=()=>{{cat=b.dataset.filter;limit=60;document.querySelectorAll('.nav-btn').forEach(x=>x.classList.toggle('active',x===b));apply();}});
document.querySelectorAll('.flag-btn').forEach(b=>b.onclick=()=>{{country=b.dataset.country;cq.value='';limit=60;document.querySelectorAll('.flag-btn').forEach(x=>x.classList.toggle('active',x===b));apply();}});
q.oninput=()=>{{limit=60;apply();}};cq.oninput=()=>{{limit=60;country='all';document.querySelectorAll('.flag-btn').forEach(x=>x.classList.toggle('active',x.dataset.country==='all'));apply();}};
document.getElementById('more').onclick=()=>{{limit+=60;apply();}};
apply();
</script></body></html>"""

def main():
    now=datetime.now(timezone.utc); jobs,report=collect()
    for name,count,err in report: print(f"{name}: {count} jobs"+(f" ERROR {err}" if err else ""))
    if not jobs: print("No jobs fetched",file=sys.stderr)
    page=render(jobs,now)
    (ROOT/"index.html").write_text(page,encoding="utf-8")
    dist=ROOT/"dist"; dist.mkdir(exist_ok=True); (dist/"index.html").write_text(page,encoding="utf-8")
    menus=ROOT/"menus"
    if menus.exists(): shutil.copytree(menus,dist/"menus",dirs_exist_ok=True)
    cname=ROOT/"CNAME"
    if cname.exists(): shutil.copyfile(cname,dist/"CNAME")
    else: (dist/"CNAME").write_text(DOMAIN+"\n")
    by={c:sum(1 for j in jobs if c in j["categories"]) for c in CATEGORIES}
    print(f"Built {len(jobs)} unique jobs; categories={by}; {len(page.encode()):,} bytes")
if __name__=="__main__": main()
