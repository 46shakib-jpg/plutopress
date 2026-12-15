#!/usr/bin/env python3
"""Plutopress Jobs builder — stdlib only.
Aggregates public job APIs, RSS/Atom feeds and robots-listed job sitemaps
(like Alfred Malta) per country. Only sitemap/feed/API endpoints are fetched
(1 request per source per hourly build); job pages are never scraped.
Every job links to the original website to apply."""
import html, json, re, shutil, sys, urllib.request, urllib.parse, concurrent.futures
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DOMAIN="plutopress.news"
UA="Plutopress/1.0 (+https://plutopress.news) job aggregator"
CAP=8000
CATEGORIES=["Hospitality","Healthcare","IT/Tech","Construction","Retail/Sales","Office/Admin","Driving/Delivery","Cleaning","Warehouse","Education","Finance","Engineering","Remote","Other"]
ICONS={"Hospitality":"🍽️","Healthcare":"🩺","IT/Tech":"💻","Construction":"🏗️","Retail/Sales":"🛍️","Office/Admin":"🗂️","Driving/Delivery":"🚚","Cleaning":"🧹","Warehouse":"📦","Education":"🎓","Finance":"💶","Engineering":"⚙️","Remote":"🏠","Other":"💼"}
KEYWORDS={
"Hospitality":["hotel","restaurant","chef","waiter","waitress","kitchen","barista","hospitality","housekeeping","cook","bartender","receptionist","koch","kellner","gastronomie","camarero","cocinero","cuisinier","serveur","cameriere","cuoco","horeca"],
"Healthcare":["nurse","doctor","health","medical","clinic","patient","pharmacy","therapist","caregiver","dental","hospital","pflege","arzt","kranken","infirmier","enfermero","infermiere","verpleeg","zorg"],
"IT/Tech":["software","developer","engineer","devops","data ","programming","frontend","backend","full stack","full-stack","machine learning","cybersecurity","system administrator","network","cloud","python","javascript","informatik","fachinformatiker","développeur","desarrollador","sviluppatore"],
"Construction":["construction","electrician","plumber","carpenter","builder","civil","site manager","welder","mason","bau","elektriker","installateur","maçon","electricien","albañil","elettricista","monteur","bouw"],
"Retail/Sales":["retail","shop assistant","store manager","cashier","merchandis","sales assistant","verkauf","verkäufer","kasse","vendeur","vendedor","venditore","winkel"],
"Office/Admin":["office","admin","assistant","marketing","account manager","operations","human resources","customer support","sales","manager","coordinator","büro","sachbearbeiter","assistenz","administratif","administrativo","amministrativo","administratief"],
"Driving/Delivery":["driver","driving","delivery","courier","truck","logistics","fahrer","liefer","transport","chauffeur","conductor","autista","bezorger"],
"Cleaning":["cleaner","cleaning","clean","janitor","janitorial","facility","housekeeper","housekeeping","reinigung","putz","hauswirtschaft","nettoyage","limpieza","pulizie","schoonmaak"],
"Warehouse":["warehouse","forklift","picker","packer","stockroom","lager","kommissionier","stapler","entrepôt","almacén","magazzino","magazijn"],
"Education":["teacher","education","tutor","school","training","instructor","lehrer","erzieher","ausbildung","pädagog","enseignant","profesor","insegnante","leraar"],
"Finance":["finance","accounting","accountant","bookkeep","payroll","banking","insurance","buchhaltung","finanzen","steuer","comptable","contable","contabile","boekhouder"],
"Engineering":["engineering","mechanical","electrical engineer","civil engineer","industrial","manufacturing","ingenieur","techniker","maschinenbau","ingénieur","ingeniero","ingegnere"],
}
COUNTRIES=[
 ("Malta","🇲🇹",["malta","valletta","sliema","st julian","birkirkara"]),
 ("Germany","🇩🇪",["germany","deutschland","berlin","hamburg","munich","münchen","köln","cologne","frankfurt","stuttgart","düsseldorf","dortmund","essen","leipzig","bremen","dresden","hannover","nürnberg"]),
 ("United Kingdom","🇬🇧",["united kingdom","uk only","london","england","scotland","wales","bristol","manchester","birmingham","leeds","glasgow","edinburgh"]),
 ("USA","🇺🇸",["usa","us only","united states","new york","california","texas","florida","chicago","seattle","austin","boston","denver","los angeles","san francisco"]),
 ("France","🇫🇷",["france","paris","lyon","marseille","toulouse","nantes","bordeaux","lille"]),
 ("Netherlands","🇳🇱",["netherlands","nederland","amsterdam","rotterdam","utrecht","eindhoven","noord-holland","den haag","zuid-holland"]),
 ("Switzerland","🇨🇭",["switzerland","zürich","zurich","basel","geneva","bern","lausanne"]),
 ("Canada","🇨🇦",["canada","toronto","vancouver","montreal","ottawa","calgary","winnipeg"]),
 ("Spain","🇪🇸",["spain","españa","madrid","barcelona","valencia","seville","sevilla","málaga","malaga"]),
 ("Italy","🇮🇹",["italy","italia","rome","roma","milan","milano","naples","napoli","turin","torino","firenze","padova"]),
 ("Ireland","🇮🇪",["ireland","dublin","cork","galway"]),
 ("Poland","🇵🇱",["poland","warsaw","krakow","kraków","wroclaw","poznan"]),
 ("Portugal","🇵🇹",["portugal","lisbon","porto"]),
 ("Austria","🇦🇹",["austria","österreich","vienna","wien","graz","salzburg"]),
 ("Belgium","🇧🇪",["belgium","brussels","antwerp","ghent"]),
 ("Sweden","🇸🇪",["sweden","stockholm","gothenburg"]),
 ("Norway","🇳🇴",["norway","oslo","bergen"]),
 ("Denmark","🇩🇰",["denmark","copenhagen"]),
 ("Finland","🇫🇮",["finland","helsinki"]),
 ("Australia","🇦🇺",["australia","sydney","melbourne","brisbane","perth","darra","marsden"]),
 ("India","🇮🇳",["india","bangalore","bengaluru","mumbai","delhi","hyderabad","pune","chennai","kolkata","lucknow","gurgaon"]),
 ("UAE","🇦🇪",["uae","united arab emirates","dubai","abu dhabi","sharjah","al ain"]),
 ("Bangladesh","🇧🇩",["bangladesh","dhaka","chattogram","chittagong","khulna","sylhet"]),
 ("Pakistan","🇵🇰",["pakistan","karachi","lahore","islamabad","faisalabad","rawalpindi"]),
 ("Philippines","🇵🇭",["philippines","manila","cebu","cabuyao","quezon","makati","davao"]),
 ("New Zealand","🇳🇿",["new zealand","auckland","wellington","christchurch"]),
 ("Qatar","🇶🇦",["qatar","doha"]),
 ("Saudi Arabia","🇸🇦",["saudi","riyadh","jeddah"]),
 ("Singapore","🇸🇬",["singapore"]),
 ("Japan","🇯🇵",["japan","tokyo","osaka","kyoto"]),
 ("South Korea","🇰🇷",["south korea","korea","seoul","busan"]),
 ("Worldwide","🌐",["worldwide","anywhere","global","europe","emea","asia"]),
]
def fetch_text(url,timeout=20,limit=6000000):
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/json,application/xml,text/xml,*/*"})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        return r.read(limit).decode("utf-8","ignore")
def fetch_json(url): return json.loads(fetch_text(url))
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
        t=str(kw["type"]).lower()
        kw["typekey"]="remote" if kw["remote"] or "remote" in t else ("part-time" if "part" in t else "full-time")
        if kw["typekey"]=="remote" and "remote" not in t: kw["type"]="Remote · "+str(kw["type"])
        kw["categories"]=classify(kw); kw["country"],kw["flag"]=country_of(kw); jobs.append(kw)

def slug_title(s):
    s=urllib.parse.unquote(s or "")
    s=re.sub(r"[-_]+"," ",s); s=re.sub(r"\s+"," ",s).strip()
    s=re.sub(r"\b(fh|mfnb|fmnb|m w d|w m d)\b","",s,flags=re.I).strip()
    return s.title() if s.islower() or s.isupper() else s[:1].upper()+s[1:]

# Per-country sitemap sources: (name, country, url, regex, cap, company_label)
# regex groups: title slug required; loc / company optional named groups.
SITEMAP_SOURCES=[
 # United Kingdom
 ("Jobbird UK","United Kingdom","https://www.jobbird.com/uk/sitemaps/jobs.xml?page=1",r"/uk/job/\d+-(?P<title>[^/]+)",500,"Employer via Jobbird"),
 ("Randstad UK","United Kingdom","https://www.randstad.co.uk/sitemaps/jobs/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_\d+/",400,"Randstad UK client"),
 # Germany
 ("Jobware","Germany","https://www.jobware.de/jobsearch/sitemap/sitemap-advertisements.xml",r"/job/(?P<title>.+)-\d{6,}$",500,"Employer via Jobware"),
 ("Jobbird DE","Germany","https://www.jobbird.com/de/sitemaps/jobs.xml?page=1",r"/de/stellenangebote/\d+-(?P<title>[^/]+)",300,"Employer via Jobbird"),
 # France
 ("Randstad France","France","https://www.randstad.fr/sitemaps/jobs/sitemap-jobdetails.xml",r"/emploi/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",400,"Randstad France client"),
 ("Randstad France 2","France","https://www.randstad.fr/sitemaps/jobs/sitemap-jobdetails-2.xml",r"/emploi/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",300,"Randstad France client"),
 # Italy
 ("Randstad Italy","Italy","https://www.randstad.it/sitemaps/jobs/it/sitemap-jobdetails.xml",r"/offerte-lavoro/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",400,"Randstad Italy client"),
 ("Umana Italy","Italy","https://www.umana.it/jobs-sitemap.xml",r"/offerte-di-lavoro/(?P<title>[^/]+)/\d+/",400,"Umana client"),
 # Spain
 ("Turijobs Spain","Spain","https://www.turijobs.com/es-es/sitemap/active-offers.xml",r"/oferta-trabajo/(?P<loc>[^/]+)/(?P<title>[^/]+)/\d+",500,"Employer via Turijobs"),
 ("Hosteleo Spain","Spain","https://hosteleo.com/sitemap.xml",r"/es/[^/]+/(?P<loc>[^/]+)/\d+/(?P<title>[^/]+)",120,"Employer via Hosteleo"),
 ("Randstad Spain","Spain","https://www.randstad.es/candidate-offers_sitemap_1.xml",r"/oferta/(?P<title>.+)-\d+/",300,"Randstad Spain client"),
 # Netherlands
 ("Jobbird NL","Netherlands","https://www.jobbird.com/nl/sitemaps/jobs.xml?page=1",r"/nl/vacature/\d+-(?P<title>[^/]+)",500,"Employer via Jobbird"),
 # Ireland
 ("Recruit Ireland","Ireland","https://www.recruitireland.com/sitemap.xml",r"/company/(?P<company>[^/]+)/job/(?P<title>.+)-\d+$",400,"Employer via Recruit Ireland"),
 # UAE
 ("DrJobs UAE","UAE","https://drjobs.ae/sitemap-jd-uae-1.xml",r"/jobs/(?P<title>.+)-[A-Z0-9]{12,}$",500,"Employer via DrJobs"),
 # Canada
 ("CharityVillage Canada","Canada","https://www.charityvillage.com/sitemap.xml?page=1",r"/job/(?P<title>.+)-\d+/?$",300,"Nonprofit via CharityVillage"),
 ("CharityVillage Canada 2","Canada","https://www.charityvillage.com/sitemap.xml?page=2",r"/job/(?P<title>.+)-\d+/?$",200,"Nonprofit via CharityVillage"),
 # Australia
 ("Randstad Australia","Australia","https://www.randstad.com.au/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",500,"Randstad Australia client"),
 # India
 # Bangladesh
 # Pakistan
 # USA
 ("Idealist USA","USA","https://www.idealist.org/sitemap-jobs-en-1.xml",r"/en/[^/]+-job/[0-9a-f]{32}-(?P<title>[^/]+)",500,"Nonprofit via Idealist"),
 ("Authentic Jobs USA","USA","https://authenticjobs.com/job-sitemap.xml",r"/job/\d+/(?P<title>[^/]+)/",100,"Employer via Authentic Jobs"),
 # Malta (existing)
 ("Alfred Malta","Malta","https://alfred.com.mt/sitemap-jobs.xml",r"/job/(?P<title>[^/]+)",2000,"Malta employer via Alfred"),
]
def sitemap_jobs(spec):
    name,country,url,pattern,cap,company_label=spec
    xml=fetch_text(url)
    entries=[]
    for block in re.findall(r"<url>(.*?)</url>",xml,re.S):
        m=re.search(r"<loc>([^<]+)</loc>",block)
        if not m: continue
        link=html.unescape(m.group(1).strip())
        mod=re.search(r"<lastmod>([^<]+)</lastmod>",block)
        entries.append((link,mod.group(1).strip() if mod else ""))
    if not entries:  # flat loc list fallback
        entries=[(html.unescape(l),"") for l in re.findall(r"<loc>([^<]+)</loc>",xml)]
    rx=re.compile(pattern); out=[]
    for link,mod in entries:
        m=rx.search(link)
        if not m: continue
        gd=m.groupdict()
        title=slug_title(re.sub(r"-\d+$","",gd.get("title") or ""))
        if len(title)<3: continue
        loc=slug_title(gd["loc"])+", "+country if gd.get("loc") else country
        company=slug_title(gd["company"]) if gd.get("company") else company_label
        out.append((mod,dict(title=title,company=company,link=link,location=loc,
            summary=f"{title} job in {loc}, listed on {name.split(' 2')[0]}. Open the original listing for company details, requirements and application.",
            source=name.split(" 2")[0],published=mod,remote=("remote" in title.lower()))))
    out.sort(key=lambda x:x[0],reverse=True)
    return name,[kw for _,kw in out[:cap]]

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
        for page in range(1,6):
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
        for _ in range(25):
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
    def kalibrr():
        for offset in (0,200):
            d=fetch_json(f"https://www.kalibrr.com/kjs/job_board/search?limit=200&offset={offset}")
            for j in d.get("jobs",[]):
                gl=j.get("google_location") or {}; ac=gl.get("address_components") or {}
                loc=", ".join(x for x in [ac.get("city"),ac.get("country") or "Philippines"] if x)
                sal=""
                if j.get("salary_shown") and j.get("base_salary"):
                    sal=f"{j.get('salary_currency') or 'PHP'} {j['base_salary']:,}"+(f"–{j['maximum_salary']:,}" if j.get("maximum_salary") else "")
                code=(j.get("company") or {}).get("code") or ""
                link=f"https://www.kalibrr.com/c/{code}/jobs/{j.get('id')}/{j.get('slug')}" if code else ""
                add(jobs,title=j.get("name"),company=j.get("company_name"),link=link,location=loc or "Philippines",
                    type=j.get("tenure") or "Full-time",salary=sal,summary=j.get("description") or j.get("qualifications"),
                    source="Kalibrr Philippines",published=j.get("activation_date"),remote=bool(j.get("is_work_from_home")))
    def jobbank():
        xml=fetch_text("https://www.jobbank.gc.ca/jobsearch/feed/jobSearchRSSfeed")
        for entry in re.findall(r"<entry>(.*?)</entry>",xml,re.S):
            title=re.search(r"<title[^>]*><!\[CDATA\[(.*?)\]\]>",entry,re.S)
            link=re.search(r'<link rel="alternate"[^>]*href="([^"]+)"',entry)
            upd=re.search(r"<updated>([^<]+)</updated>",entry)
            summ=re.search(r"<summary[^>]*><!\[CDATA\[(.*?)\]\]>",entry,re.S)
            stext=clean(summ.group(1),500) if summ else ""
            loc=re.search(r"Location:\s*(.+?)\s+Employer:",stext)
            emp=re.search(r"Employer:\s*(.+?)\s+Salary:",stext)
            sal=re.search(r"Salary:\s*(.+)$",stext)
            add(jobs,title=slug_title(title.group(1)) if title else "",company=(emp.group(1).title() if emp else "Employer via Job Bank"),
                link=link.group(1) if link else "",location=((loc.group(1)+", Canada") if loc else "Canada"),
                salary=(sal.group(1) if sal else ""),summary=stext,source="Job Bank Canada",
                published=upd.group(1) if upd else "",remote=False)
    for name,fn in [("Remote OK",remoteok),("Arbeitnow",arbeitnow),("Jobicy",jobicy),("Himalayas",himalayas),
                    ("Remotive",remotive),("Working Nomads",nomads),("Job Bank Canada",jobbank)]:
        run(name,fn)
    # Per-country sitemap sources in parallel (1 request each)
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futures={ex.submit(sitemap_jobs,spec):spec[0] for spec in SITEMAP_SOURCES}
        for fut in concurrent.futures.as_completed(futures):
            name=futures[fut]
            try:
                _,kws=fut.result()
                for kw in kws: add(jobs,**kw)
                report.append((name,len(kws),None))
            except Exception as e:
                report.append((name,0,f"{type(e).__name__}: {e}"))
    ALLOWED={"Malta","Germany","United Kingdom","USA","France","Netherlands","Switzerland","Canada","Spain","Italy","Ireland","Poland","Portugal","Austria","Belgium","Sweden","Norway","Denmark","Finland","Australia","UAE","New Zealand","Qatar","Saudi Arabia","Singapore","Japan","South Korea","Remote","Worldwide"}
    jobs=[j for j in jobs if j["country"] in ALLOWED]
    seen=set(); unique=[]
    for j in jobs:
        k=j["link"].lower().strip()
        if k not in seen: seen.add(k); unique.append(j)
    epoch=datetime.min.replace(tzinfo=timezone.utc)
    unique.sort(key=lambda j:j["published"] or epoch,reverse=True)
    # Malta first (all), then guarantee top jobs per country, then newest overall
    selected=[]; chosen=set()
    def take(j):
        if id(j) not in chosen and len(selected)<CAP:
            chosen.add(id(j)); selected.append(j)
    for j in unique:
        if j["country"]=="Malta": take(j)
    per_country=Counter()
    for j in unique:
        if per_country[j["country"]]<300:
            take(j); per_country[j["country"]]+=1
    for j in unique: take(j)
    selected.sort(key=lambda j:(j["country"]=="Malta",j["published"] or epoch),reverse=True)
    return selected,report

def ago(dt,now):
    if not dt: return "Recently"
    s=max(0,int((now-dt).total_seconds()))
    if s<3600: return f"{max(1,s//60)}m ago"
    if s<86400: return f"{s//3600}h ago"
    return f"{s//86400}d ago"
def card(j,now,featured=False):
    logo=f'<img src="{esc(j["logo"])}" alt="" loading="lazy" onerror="this.remove()">' if j["logo"].startswith("http") else '<span class="initial">'+esc(j["company"][:1].upper())+'</span>'
    sal=f'<span class="salary">💰 {esc(j["salary"])}</span>' if j["salary"] else ""
    ts=int(j["published"].timestamp()) if j["published"] else 0
    return f'''<article class="card{' feat' if featured else ''}" data-categories="{esc(','.join(j['categories']))}" data-country="{esc(j['country'].lower())}" data-type="{esc(j['typekey'])}" data-ts="{ts}" data-salary="{1 if j['salary'] else 0}" data-link="{esc(j['link'])}" data-title="{esc(j['title'])}" data-company="{esc(j['company'])}" data-location="{esc(j['flag']+' '+j['country']+' · '+j['location'])}" data-meta="{esc(j['type']+' · '+ago(j['published'],now)+' · via '+j['source'])}" data-salarytext="{esc(j['salary'])}" data-summary="{esc(j['summary'][:320])}" data-search="{esc((j['title']+' '+j['company']+' '+j['location']+' '+j['country']+' '+' '.join(j['categories'])).lower())}">
      <div class="card-top"><div class="logo">{logo}</div><span class="badge">{esc(ICONS.get(j['categories'][0],''))} {esc(j['categories'][0])}</span><button class="save" aria-label="Save job" title="Save job">♡</button></div>
      <h3>{esc(j['title'])}</h3><p class="company">{esc(j['company'])}</p>
      <p class="meta">{esc(j['flag'])} {esc(j['country'])} · 📍 {esc(j['location'])}</p>
      <p class="meta">🕐 {esc(j['type'])} · {ago(j['published'],now)}</p>{sal}
      <p class="summary">{esc(j['summary'][:170])}</p>
      <div class="card-foot"><span>via {esc(j['source'])}</span><span class="foot-btns"><button class="details">Details</button><a href="{esc(j['link'])}" target="_blank" rel="noopener">Apply →</a></span></div></article>'''

def render(jobs,now,report):
    by={c:[j for j in jobs if c in j["categories"]] for c in CATEGORIES}
    cc=Counter((j["country"],j["flag"]) for j in jobs)
    companies=len({j["company"].lower() for j in jobs})
    ordered=[("All","🌍",len(jobs))]
    for name,flag in [("Malta","🇲🇹"),("Remote","🏠")]:
        if cc.get((name,flag)): ordered.append((name,flag,cc[(name,flag)]))
    for (name,flag),cnt in cc.most_common():
        if name not in ("Remote","Malta"): ordered.append((name,flag,cnt))
    flags="".join(f'<button class="flag-btn{" active" if n=="All" else ""}" data-country="{esc(n.lower())}"><span class="flag">{f}</span>{esc(n)} <small>{cnt:,}</small></button>' for n,f,cnt in ordered)
    country_cards="".join(f'<button class="country-card" data-country="{esc(n.lower())}"><span class="bigflag">{f}</span><b>{esc(n)}</b><small>{cnt:,} jobs</small></button>' for n,f,cnt in ordered[1:])
    country_opts='<option value="all">🌍 All countries</option>'+"".join(f'<option value="{esc(n.lower())}">{f} {esc(n)} ({cnt:,})</option>' for n,f,cnt in ordered[1:])
    cat_opts='<option value="All">All categories</option>'+"".join(f'<option value="{c}">{ICONS[c]} {c} ({len(by[c]):,})</option>' for c in CATEGORIES)
    cat_cards="".join(f'<button class="cat-card" data-filter="{c}"><span class="cat-icon">{ICONS[c]}</span><b>{c}</b><small>{len(by[c]):,} jobs</small></button>' for c in CATEGORIES)
    nav='<button class="nav-btn active" data-filter="All">All Jobs <small>'+f"{len(jobs):,}"+'</small></button>'+"".join(f'<button class="nav-btn" data-filter="{c}">{ICONS[c]} {c} <small>{len(by[c]):,}</small></button>' for c in CATEGORIES)
    ticker=" &nbsp;•&nbsp; ".join(esc(j["flag"]+" "+j["title"]+" — "+j["company"]) for j in jobs[:12])
    featured=[j for j in jobs if j["country"]=="Malta"][:4]+[j for j in jobs if j["salary"] and j["country"]!="Malta"][:4]
    feat_cards="".join(card(j,now,True) for j in featured[:8])
    cards="".join(card(j,now) for j in jobs)
    updated=now.strftime("%d %b %Y, %H:%M UTC")
    sources=", ".join(sorted({j["source"] for j in jobs}))
    popular=["Nurse","Driver","Chef","Software Developer","Cleaner","Warehouse","Teacher","Remote","Hotel","Electrician"]
    pop="".join(f'<button class="pop" data-q="{p.lower()}">{p}</button>' for p in popular)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Plutopress Jobs — Jobs in Malta, Europe, UK, USA &amp; More</title>
<meta name="description" content="Plutopress Jobs collects fresh jobs of all kinds from trusted job websites in Malta, Europe, UK, USA, Canada, Australia and UAE. Search by job, country or category, apply on the original site.">
<style>
*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#fff;color:#17202a}}
header{{position:sticky;top:0;z-index:30;background:rgba(255,255,255,.94);backdrop-filter:blur(14px);border-bottom:1px solid #eee}}
.bar{{max-width:1180px;margin:auto;padding:12px 18px;display:flex;align-items:center;gap:14px;justify-content:space-between}}
.logo-main{{display:flex;align-items:center;gap:11px;font-family:Georgia,serif;font-size:1.55rem;font-weight:800;text-decoration:none;color:#17202a}}
.globe{{width:42px;height:42px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#ff7a7a,#c40000 65%);color:#fff;display:grid;place-items:center;font-size:22px;box-shadow:0 8px 22px rgba(196,0,0,.28)}}
.logo-main b{{color:#c40000}}.topnav{{display:flex;gap:6px;align-items:center}}.topnav a,.topnav button{{border:0;background:none;font:inherit;font-weight:800;color:#334;cursor:pointer;text-decoration:none;padding:9px 10px;border-radius:999px}}
.topnav a:hover,.topnav button:hover{{background:#fff5f5}}.post-btn{{background:#c40000!important;color:#fff!important;padding:10px 16px!important}}
.hero{{background:linear-gradient(180deg,#fff5f5,#fff 78%);max-width:1180px;margin:auto;padding:46px 20px 26px;text-align:center}}
.hero h1{{font-family:Georgia,serif;font-size:clamp(2.3rem,6vw,4.5rem);line-height:1.02;margin:0 0 14px;animation:rise .8s both}}
.hero h1 em{{color:#c40000;font-style:normal}}.hero p{{color:#5b6770;font-size:1.12rem;max-width:740px;margin:auto;animation:rise .8s .1s both}}
@keyframes rise{{from{{opacity:0;transform:translateY(18px)}}to{{opacity:1;transform:none}}}}
.hero-search{{max-width:940px;margin:26px auto 10px;display:grid;grid-template-columns:1.4fr 1fr 1fr auto;gap:8px;background:#fff;padding:8px;border:1px solid #f0dede;border-radius:22px;box-shadow:0 20px 50px rgba(196,0,0,.12);animation:rise .8s .2s both}}
.hero-search input,.hero-search select{{border:0;background:#fafafa;border-radius:14px;padding:15px 14px;font:inherit;font-size:1rem;min-width:0;outline:2px solid transparent}}
.hero-search input:focus,.hero-search select:focus{{outline-color:#ffb3b3;background:#fff}}
.hero-search button{{border:0;background:#c40000;color:#fff;font:inherit;font-weight:900;padding:15px 26px;border-radius:14px;cursor:pointer}}
.popular{{margin-top:14px;color:#778;font-weight:700}}.pop{{border:1px solid #f0dede;background:#fff;border-radius:999px;padding:7px 13px;margin:4px 2px;font:inherit;font-weight:800;cursor:pointer}}
.pop:hover{{background:#c40000;color:#fff}}
.stats{{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-top:20px}}
.stat{{background:#fff;border:1px solid #f3e2e2;padding:12px 20px;border-radius:18px;box-shadow:0 10px 26px rgba(0,0,0,.05)}}
.stat b{{display:block;font-size:1.45rem;color:#c40000}}.stat span{{color:#667;font-weight:700;font-size:.85rem}}
.ticker{{background:linear-gradient(90deg,#8f0000,#c40000,#8f0000);color:#fff;overflow:hidden;white-space:nowrap;padding:10px 0;font-weight:700}}
.ticker div{{display:inline-block;animation:tick 45s linear infinite}}@keyframes tick{{to{{transform:translateX(-50%)}}}}
section.block{{max-width:1180px;margin:auto;padding:34px 20px 8px}}
.sec-head{{display:flex;justify-content:space-between;align-items:end;border-bottom:3px solid #17202a;padding-bottom:8px;margin-bottom:18px;gap:12px}}
.sec-head h2{{font-family:Georgia,serif;font-size:clamp(1.6rem,4vw,2.2rem);margin:0}}.sec-head span{{color:#777;font-weight:700;text-align:right}}
.cat-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}}
.cat-card,.country-card{{border:1px solid #eee;background:#fff;border-radius:20px;padding:18px 12px;cursor:pointer;font:inherit;text-align:center;transition:.25s;box-shadow:0 8px 24px rgba(0,0,0,.04)}}
.cat-card:hover,.country-card:hover{{transform:translateY(-4px);border-color:#ffb3b3;box-shadow:0 16px 36px rgba(196,0,0,.12)}}
.cat-icon{{font-size:2rem;display:block;margin-bottom:8px}}.cat-card b,.country-card b{{display:block}}.cat-card small,.country-card small{{color:#888;font-weight:700}}
.country-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:12px}}
.bigflag{{font-size:2.2rem;display:block;margin-bottom:6px}}
.feat-row{{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(300px,340px);gap:16px;overflow-x:auto;padding:4px 2px 16px;-webkit-overflow-scrolling:touch}}
.flags{{background:#fffaf5;border-top:1px solid #f0e2d0;border-bottom:1px solid #f0e2d0;margin-top:26px}}
.flags-in{{max-width:1180px;margin:auto;padding:10px 16px;display:flex;gap:8px;overflow-x:auto;-webkit-overflow-scrolling:touch}}
.flag-btn{{border:1px solid #ead9c2;background:#fff;border-radius:999px;padding:8px 13px;font-weight:800;cursor:pointer;white-space:nowrap;font-size:.92rem;font-family:inherit}}
.flag-btn .flag{{font-size:1.15rem;margin-right:5px}}.flag-btn.active{{background:#17202a;color:#fff;border-color:#17202a}}.flag-btn small{{opacity:.7}}
nav.cats{{position:sticky;top:67px;z-index:20;background:rgba(255,255,255,.95);backdrop-filter:blur(12px);border-bottom:1px solid #eee}}
.nav-in{{max-width:1180px;margin:auto;padding:10px 16px;display:flex;gap:8px;overflow-x:auto;-webkit-overflow-scrolling:touch}}
.nav-btn{{border:1px solid #e5e5e5;background:#fff;border-radius:999px;padding:9px 15px;font-weight:800;cursor:pointer;white-space:nowrap;font-family:inherit}}
.nav-btn.active{{background:#c40000;color:#fff;border-color:#c40000}}.nav-btn small{{opacity:.75}}
.filters{{max-width:1180px;margin:auto;padding:16px 20px 0;display:flex;gap:8px;flex-wrap:wrap;align-items:center}}
.filters select{{border:1px solid #e5e5e5;background:#fff;border-radius:999px;padding:10px 14px;font:inherit;font-weight:800;cursor:pointer}}
.filters label{{font-weight:800;color:#556}}
main{{max-width:1180px;margin:auto;padding:18px 20px 50px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:18px}}
.card{{background:#fff;border:1px solid #ececec;border-radius:22px;padding:20px;box-shadow:0 10px 30px rgba(0,0,0,.06);display:flex;flex-direction:column;gap:8px;transition:.25s;opacity:0;transform:translateY(16px)}}
.card.in{{opacity:1;transform:none}}.card:hover{{transform:translateY(-4px);box-shadow:0 20px 44px rgba(0,0,0,.11)}}
.card-top{{display:flex;justify-content:space-between;align-items:center;gap:8px}}.logo{{width:48px;height:48px;border-radius:14px;background:#fff5f5;display:grid;place-items:center;overflow:hidden;font-weight:900;color:#c40000;font-size:1.3rem;flex:none}}
.logo img{{width:100%;height:100%;object-fit:contain}}.badge{{background:#17202a;color:#fff;padding:5px 10px;border-radius:999px;font-size:.72rem;font-weight:800}}
.save{{border:1px solid #f0dede;background:#fff;width:38px;height:38px;border-radius:50%;font-size:1.15rem;cursor:pointer;color:#c40000;flex:none}}
.save.saved{{background:#c40000;color:#fff}}
.card h3{{margin:4px 0 0;font-size:1.18rem;line-height:1.25}}.company{{margin:0;font-weight:800;color:#c40000}}.meta{{margin:0;color:#667;font-size:.9rem}}
.salary{{font-weight:900;color:#0f6b4f}}.summary{{color:#5b6770;line-height:1.5;display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden;margin:0}}
.card-foot{{margin-top:auto;display:flex;justify-content:space-between;gap:10px;align-items:center;border-top:1px solid #f0f0f0;padding-top:14px}}
.card-foot span{{color:#888;font-size:.82rem}}.foot-btns{{display:flex;gap:7px}}
.details{{border:1px solid #ddd;background:#fff;border-radius:999px;padding:10px 13px;font:inherit;font-weight:800;cursor:pointer}}
.card-foot a{{background:#c40000;color:#fff;text-decoration:none;font-weight:800;padding:10px 13px;border-radius:999px;font-size:.86rem}}
#more{{display:block;margin:26px auto;border:0;background:#17202a;color:#fff;padding:14px 28px;border-radius:999px;font-weight:800;cursor:pointer;font-family:inherit}}
.cta{{max-width:1180px;margin:10px auto 44px;padding:0 20px}}
.cta-in{{background:linear-gradient(135deg,#8f0000,#c40000);color:#fff;border-radius:28px;padding:38px 28px;text-align:center;box-shadow:0 24px 54px rgba(196,0,0,.28)}}
.cta h2{{font-family:Georgia,serif;font-size:2.1rem;margin:0 0 10px}}.cta a{{display:inline-block;background:#fff;color:#c40000;font-weight:900;text-decoration:none;padding:14px 28px;border-radius:999px;margin-top:14px}}
footer{{background:#141a20;color:#d8dee4;padding:42px 20px;text-align:center}}footer b{{color:#fff}}
footer a{{color:#ffb3b3;font-weight:800;text-decoration:none;margin:0 10px}}
.modal-back{{position:fixed;inset:0;background:rgba(10,15,20,.62);backdrop-filter:blur(5px);z-index:50;display:none;place-items:end center;padding:0}}
.modal-back.open{{display:grid}}
.modal{{background:#fff;width:min(680px,100%);max-height:88vh;overflow:auto;border-radius:26px 26px 0 0;padding:28px;animation:sheet .35s cubic-bezier(.22,1,.36,1)}}
@keyframes sheet{{from{{transform:translateY(60px);opacity:0}}to{{transform:none;opacity:1}}}}
.modal h2{{font-family:Georgia,serif;margin:6px 0}}.modal .close{{float:right;border:0;background:#f3f3f3;width:40px;height:40px;border-radius:50%;font-size:1.1rem;cursor:pointer}}
.modal .apply{{display:block;text-align:center;background:#c40000;color:#fff;font-weight:900;text-decoration:none;padding:16px;border-radius:999px;margin-top:20px}}
.modal .msave{{display:block;width:100%;margin-top:10px;border:1px solid #ddd;background:#fff;padding:14px;border-radius:999px;font:inherit;font-weight:800;cursor:pointer}}
@media(min-width:700px){{.modal-back{{place-items:center;padding:20px}}.modal{{border-radius:26px}}}}
@media(max-width:760px){{.topnav a:not(.post-btn){{display:none}}.hero-search{{grid-template-columns:1fr}}.grid{{grid-template-columns:1fr}}nav.cats{{top:66px}}.logo-main{{font-size:1.3rem}}}}
</style></head><body>
<header><div class="bar"><a class="logo-main" href="#"><span class="globe">◎</span><span>PLUTO<b>PRESS</b></span></a>
<div class="topnav"><a href="#categories">Categories</a><a href="#countries">Countries</a><a href="#jobs">Jobs</a><button id="savedBtn">♡ Saved <span id="savedCount"></span></button><a class="post-btn" href="mailto:hello@plutopress.news?subject=Post%20a%20job%20on%20Plutopress">Post a Job</a></div></div></header>
<section class="hero"><h1>Find your next <em>job</em>.</h1><p>All kinds of jobs in Malta, Europe, UK, USA, Canada, Australia &amp; UAE — collected from trusted job websites. Apply safely on the original website.</p>
<form class="hero-search" id="heroSearch">
<input id="q" placeholder="🔎 Job title or company…" aria-label="Job title or company">
<select id="countrySel" aria-label="Country">{country_opts}</select>
<select id="catSel" aria-label="Category">{cat_opts}</select>
<button type="submit">Search Jobs</button></form>
<div class="popular">Popular: {pop}</div>
<div class="stats">
<div class="stat"><b>{len(jobs):,}</b><span>Total jobs</span></div>
<div class="stat"><b>{len(cc)}</b><span>Countries</span></div>
<div class="stat"><b>{companies:,}</b><span>Companies</span></div>
<div class="stat"><b>{len(CATEGORIES)}</b><span>Categories</span></div>
</div></section>
<div class="ticker"><div>{ticker} &nbsp;•&nbsp; {ticker}</div></div>
<section class="block" id="featured"><div class="sec-head"><h2>⭐ Featured Jobs</h2><span>Malta &amp; top-paid picks</span></div>
<div class="feat-row">{feat_cards}</div></section>
<section class="block" id="categories"><div class="sec-head"><h2>Browse by Category</h2><span>All kinds of jobs</span></div>
<div class="cat-grid">{cat_cards}</div></section>
<section class="block" id="countries"><div class="sec-head"><h2>Browse by Country</h2><span>Tap a flag</span></div>
<div class="country-grid">{country_cards}</div></section>
<div class="flags"><div class="flags-in">{flags}</div></div>
<nav class="cats"><div class="nav-in">{nav}</div></nav>
<div class="filters">
<label>Filters:</label>
<select id="typeSel"><option value="all">All types</option><option value="remote">🏠 Remote</option><option value="full-time">Full-time</option><option value="part-time">Part-time</option></select>
<select id="dateSel"><option value="0">Any date</option><option value="1">Last 24 hours</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option></select>
<select id="salarySel"><option value="all">Salary: any</option><option value="yes">💰 With salary</option></select>
<select id="sortSel"><option value="new">Sort: Newest first</option><option value="old">Sort: Oldest first</option><option value="salary">Sort: Salary first</option></select>
</div>
<main id="jobs"><div class="sec-head"><h2 id="title">Latest Jobs</h2><span id="count"></span></div>
<div class="grid" id="grid">{cards}</div>
<p id="none" hidden style="text-align:center;color:#777;padding:30px">No jobs found. Try another job, country or category.</p>
<button id="more">Show more jobs</button></main>
<section class="cta"><div class="cta-in"><h2>Are you an employer?</h2><p>Post your job on Plutopress and reach job seekers in Malta, Europe and beyond.</p>
<a href="mailto:hello@plutopress.news?subject=Post%20a%20job%20on%20Plutopress&amp;body=Company%3A%0AJob%20title%3A%0ALocation%3A%0ALink%20to%20apply%3A">📩 Post a Job — Email Us</a></div></section>
<footer id="about"><p><b>PLUTOPRESS JOBS</b></p>
<p><a href="#about">About</a><a href="mailto:hello@plutopress.news">Contact</a><a href="#privacy">Privacy</a><a href="#jobs">Jobs</a></p>
<p id="about-text">About: Plutopress Jobs is a job aggregator. We collect fresh job listings from trusted job websites and show a summary here. Plutopress is not the employer — always apply on the original website linked on each job. Never pay anyone to apply for a job.</p>
<p id="privacy">Privacy: We do not collect your personal data on this page. Saved jobs are stored only in your own browser. When you tap Apply, you go to the original job website and their privacy policy applies.</p>
<p>Sources: {esc(sources)}.</p><p>Updated hourly · {updated}</p></footer>
<div class="modal-back" id="modalBack"><div class="modal" role="dialog" aria-modal="true">
<button class="close" id="modalClose">✕</button>
<p class="company" id="mCompany"></p><h2 id="mTitle"></h2>
<p class="meta" id="mLocation"></p><p class="meta" id="mMeta"></p>
<p class="salary" id="mSalary"></p><p id="mSummary" style="color:#445;line-height:1.6"></p>
<a class="apply" id="mApply" href="#" target="_blank" rel="noopener">Apply on original site →</a>
<button class="msave" id="mSave">♡ Save this job</button>
</div></div>
<script>
let cat='All',country='all',limit=60,savedOnly=false,currentLink='';
const grid=document.getElementById('grid');
const cards=[...grid.querySelectorAll('.card')];
const q=document.getElementById('q'),countrySel=document.getElementById('countrySel'),catSel=document.getElementById('catSel');
const typeSel=document.getElementById('typeSel'),dateSel=document.getElementById('dateSel'),salarySel=document.getElementById('salarySel'),sortSel=document.getElementById('sortSel');
let saved=[];try{{saved=JSON.parse(localStorage.getItem('plutopress-saved')||'[]')}}catch(e){{saved=[]}}
function persist(){{try{{localStorage.setItem('plutopress-saved',JSON.stringify(saved))}}catch(e){{}}paintSaved();}}
function paintSaved(){{
 document.querySelectorAll('.card').forEach(c=>{{
  const b=c.querySelector('.save'),on=saved.includes(c.dataset.link);
  b.classList.toggle('saved',on);b.textContent=on?'♥':'♡';
 }});
 document.getElementById('savedCount').textContent=saved.length?'('+saved.length+')':'';
 const ms=document.getElementById('mSave');
 ms.textContent=saved.includes(currentLink)?'♥ Saved':'♡ Save this job';
}}
function toggleSave(link){{saved=saved.includes(link)?saved.filter(x=>x!==link):[...saved,link];persist();if(savedOnly)apply();}}
const io=new IntersectionObserver(es=>es.forEach(e=>{{if(e.isIntersecting){{e.target.classList.add('in');io.unobserve(e.target)}}}}),{{threshold:.05}});
function apply(){{
 const v=q.value.trim().toLowerCase(),type=typeSel.value,days=+dateSel.value,nowS=Date.now()/1000;
 let list=cards.filter(c=>{{
  const okCat=cat==='All'||c.dataset.categories.split(',').includes(cat);
  const okCountry=country==='all'||c.dataset.country===country;
  const okSearch=!v||c.dataset.search.includes(v);
  const okType=type==='all'||c.dataset.type===type;
  const okDate=!days||(+c.dataset.ts>0&&nowS-+c.dataset.ts<=days*86400);
  const okSalary=salarySel.value==='all'||c.dataset.salary==='1';
  const okSaved=!savedOnly||saved.includes(c.dataset.link);
  return okCat&&okCountry&&okSearch&&okType&&okDate&&okSalary&&okSaved;
 }});
 if(sortSel.value==='new')list.sort((a,b)=>+b.dataset.ts-+a.dataset.ts);
 if(sortSel.value==='old')list.sort((a,b)=>+a.dataset.ts-+b.dataset.ts);
 if(sortSel.value==='salary')list.sort((a,b)=>(+b.dataset.salary-+a.dataset.salary)||(+b.dataset.ts-+a.dataset.ts));
 const show=new Set(list.slice(0,limit));
 cards.forEach(c=>c.style.display='none');
 list.slice(0,limit).forEach(c=>{{grid.appendChild(c);c.style.display='flex';io.observe(c);}});
 document.getElementById('count').textContent=list.length.toLocaleString()+' jobs';
 document.getElementById('title').textContent=savedOnly?'♡ Saved Jobs':((cat==='All'?'Latest Jobs':cat+' Jobs')+(country!=='all'?' · '+country.replace(/\\b\\w/g,ch=>ch.toUpperCase()):''));
 document.getElementById('none').hidden=list.length>0;
 document.getElementById('more').style.display=list.length>limit?'block':'none';
}}
function setCat(c){{cat=c;catSel.value=c;limit=60;document.querySelectorAll('.nav-btn').forEach(x=>x.classList.toggle('active',x.dataset.filter===c));apply();}}
function setCountry(c){{country=c;countrySel.value=c;limit=60;document.querySelectorAll('.flag-btn').forEach(x=>x.classList.toggle('active',x.dataset.country===c));apply();}}
function goJobs(){{document.getElementById('jobs').scrollIntoView({{behavior:'smooth'}});}}
document.querySelectorAll('.nav-btn').forEach(b=>b.onclick=()=>setCat(b.dataset.filter));
document.querySelectorAll('.cat-card').forEach(b=>b.onclick=()=>{{setCat(b.dataset.filter);goJobs();}});
document.querySelectorAll('.flag-btn').forEach(b=>b.onclick=()=>setCountry(b.dataset.country));
document.querySelectorAll('.country-card').forEach(b=>b.onclick=()=>{{setCountry(b.dataset.country);goJobs();}});
document.querySelectorAll('.pop').forEach(b=>b.onclick=()=>{{q.value=b.dataset.q;limit=60;apply();goJobs();}});
document.getElementById('heroSearch').onsubmit=e=>{{e.preventDefault();setCountry(countrySel.value);setCat(catSel.value);limit=60;apply();goJobs();}};
q.oninput=()=>{{limit=60;apply();}};
countrySel.onchange=()=>setCountry(countrySel.value);
catSel.onchange=()=>setCat(catSel.value);
[typeSel,dateSel,salarySel,sortSel].forEach(s=>s.onchange=()=>{{limit=60;apply();}});
document.getElementById('more').onclick=()=>{{limit+=60;apply();}};
document.getElementById('savedBtn').onclick=()=>{{savedOnly=!savedOnly;limit=60;apply();goJobs();}};
document.addEventListener('click',e=>{{
 const saveBtn=e.target.closest('.save');
 if(saveBtn){{toggleSave(saveBtn.closest('.card').dataset.link);return;}}
 const det=e.target.closest('.details');
 const cardEl=e.target.closest('.card');
 if(det&&cardEl)openModal(cardEl);
}});
function openModal(c){{
 currentLink=c.dataset.link;
 document.getElementById('mTitle').textContent=c.dataset.title;
 document.getElementById('mCompany').textContent=c.dataset.company;
 document.getElementById('mLocation').textContent='📍 '+c.dataset.location;
 document.getElementById('mMeta').textContent='🕐 '+c.dataset.meta;
 document.getElementById('mSalary').textContent=c.dataset.salarytext?'💰 '+c.dataset.salarytext:'';
 document.getElementById('mSummary').textContent=c.dataset.summary||'Open the original listing for full details and application.';
 document.getElementById('mApply').href=currentLink;
 document.getElementById('modalBack').classList.add('open');paintSaved();
}}
function closeModal(){{document.getElementById('modalBack').classList.remove('open');}}
document.getElementById('modalClose').onclick=closeModal;
document.getElementById('modalBack').onclick=e=>{{if(e.target.id==='modalBack')closeModal();}};
document.addEventListener('keydown',e=>{{if(e.key==='Escape')closeModal();}});
document.getElementById('mSave').onclick=()=>toggleSave(currentLink);
document.querySelectorAll('.feat').forEach(c=>io.observe(c));
paintSaved();apply();
</script></body></html>"""

def main():
    now=datetime.now(timezone.utc); jobs,report=collect()
    for name,count,err in sorted(report): print(f"{name}: {count} jobs"+(f" ERROR {err}" if err else ""))
    if not jobs: print("No jobs fetched",file=sys.stderr)
    page=render(jobs,now,report)
    (ROOT/"index.html").write_text(page,encoding="utf-8")
    dist=ROOT/"dist"; dist.mkdir(exist_ok=True); (dist/"index.html").write_text(page,encoding="utf-8")
    menus=ROOT/"menus"
    if menus.exists(): shutil.copytree(menus,dist/"menus",dirs_exist_ok=True)
    cname=ROOT/"CNAME"
    if cname.exists(): shutil.copyfile(cname,dist/"CNAME")
    else: (dist/"CNAME").write_text(DOMAIN+"\n")
    by={c:sum(1 for j in jobs if c in j["categories"]) for c in CATEGORIES}
    bycountry=dict(Counter(j["country"] for j in jobs).most_common())
    print(f"Built {len(jobs)} unique jobs; countries={bycountry}")
    print(f"categories={by}; {len(page.encode()):,} bytes")
if __name__=="__main__": main()
