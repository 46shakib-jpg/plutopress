#!/usr/bin/env python3
"""Plutopress Jobs builder — stdlib only.
Aggregates public job APIs, RSS/Atom feeds and robots-listed job sitemaps
(like Alfred Malta) per country. Only sitemap/feed/API endpoints are fetched
(1 request per source per hourly build); job pages are never scraped.
Every job links to the original website to apply."""
import html, json, re, shutil, sys, urllib.request, urllib.parse, concurrent.futures
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DOMAIN="plutopress.news"
UA="Plutopress/1.0 (+https://plutopress.news) job aggregator"
CAP=20000
CATEGORIES=["Hospitality","Healthcare","IT/Tech","Construction","Retail/Sales","Office/Admin","Driving/Delivery","Cleaning","Warehouse","Education","Finance","Engineering","Remote","Other"]
ICONS={"Hospitality":"🍽️","Healthcare":"🩺","IT/Tech":"💻","Construction":"🏗️","Retail/Sales":"🛍️","Office/Admin":"🗂️","Driving/Delivery":"🚚","Cleaning":"🧹","Warehouse":"📦","Education":"🎓","Finance":"💶","Engineering":"⚙️","Remote":"🏠","Other":"💼"}
KEYWORDS={
"Hospitality":["hotel","restaurant"," chef ","waiter","waitress","kitchen","barista","hospitality","housekeeping"," cook ","bartender","receptionist","koch","kellner","gastronomie","camarero","cocinero","cuisinier","serveur","cameriere","cuoco","horeca"],
"Healthcare":["nurse","doctor","health","medical","clinic","patient","pharmacy","therapist","caregiver","dental","hospital","pflege","arzt","kranken","infirmier","enfermero","infermiere","verpleeg","zorg"],
"IT/Tech":["software","developer","engineer","devops","data ","programming","frontend","backend","full stack","full-stack","machine learning","cybersecurity","system administrator","network","cloud","python","javascript","informatik","fachinformatiker","développeur","desarrollador","sviluppatore"],
"Construction":["construction","electrician","plumber","carpenter","builder","civil","site manager","welder","mason","bau","elektriker","installateur","maçon","electricien","albañil","elettricista","monteur","bouw"],
"Retail/Sales":["retail","shop assistant","store manager","cashier","merchandis","sales assistant","verkauf","verkäufer","kasse","vendeur","vendedor","venditore","winkel"],
"Office/Admin":["office","admin","assistant","marketing","account manager","operations","human resources","customer support","sales","manager","coordinator","büro","sachbearbeiter","assistenz","administratif","administrativo","amministrativo","administratief"],
"Driving/Delivery":["driver","driving","delivery","courier","truck","logistics","fahrer","liefer","transport","chauffeur","conductor","autista","bezorger"],
"Cleaning":["cleaner","cleaning","clean","janitor","janitorial","facility","housekeeper","housekeeping","reinigung","putz","hauswirtschaft","nettoyage","limpieza","pulizie","schoonmaak","schoonmaker","schoonmaakster","poetsvrouw","industrieel reiniger","nettoyeur","nettoyeuse","agent d'entretien"],
"Warehouse":["warehouse","forklift","picker","packer","stockroom","lager","kommissionier","stapler","entrepôt","almacén","magazzino","magazijn"],
"Education":["teacher","education","tutor","school","training","instructor","lehrer","erzieher","ausbildung","pädagog","enseignant","profesor","insegnante","leraar"],
"Finance":["finance","accounting","accountant","bookkeep","payroll","banking","insurance","buchhaltung","finanzen","steuer","comptable","contable","contabile","boekhouder"],
"Engineering":["engineering","mechanical","electrical engineer","civil engineer","industrial","manufacturing","ingenieur","techniker","maschinenbau","ingénieur","ingeniero","ingegnere"],
}

_EXTRA={
"Hospitality":["hotel","resort"," spa ","casino","tourism","tourist","travel"," guest ","front desk","concierge","sommelier","dishwasher","housekeep","room attendant","night auditor","banquet","catering","bakery","baker","pastry","pizzaiolo","gelato","ristorante","albergo","hotelero","hosteleria","hostelería","hôtellerie","restauration","hôtesse","gastgewerbe","hotellerie","zimmer","empfang","horeca","bediening","gastvrouw","receptioniste","turismo","viaggi"," reception ","cameriere","barman","bagnino","animatore","hulpkok","keukenhulp","keukenmedewerker","grootkeuken","chef kok","chef-kok","afwasser","afwas","kelner","serveerster","zaalmedewerker","zaalverantwoordelijke","gastheer","gastvrouw","kamermeisje","kamerjongen","ontbijtmedewerker","bakkerij","bakker","banketbakker","slagerij","traiteur","bedrijfsrestaurant","horeca medewerker","horecamedeweker","cuisinier","cuisinière","commis de cuisine","commis de salle","chef de cuisine","chef de partie","plongeur","serveur","serveuse","maître d'hôtel","maitre dhotel","femme de chambre","valet de chambre","gouvernante","réceptionniste","receptionniste","boulanger","boulangère","pâtissier","patissier","employé de restauration","employe de restauration","agent de restauration","hôtellerie","hotellerie"],
"Healthcare":["care","carer","nursing","midwife","surgeon","physician","dentist","pharmacist","physiotherap","psycholog","radiolog","laboratory","lab technician","paramedic","ambulance","veterinary","vet ","optician","audiologist","social worker","support worker","healthcare assistant","altenpflege","krankenpflege","pflegekraft","gesundheit","medizin","soins","santé","infirmière","aide-soignant","salud","enfermería","cuidador","sanità","assistenza","infermiera","badante","gezondheid","verpleegkundige","verzorgende","verpleegkundige","zorgkundige","zorgverlener","arbeidsarts","arts ","infirmier","infirmière","aide-soignant","aide ménagère","aide menagere","soignant"],
"IT/Tech":["developer","programmer","software","web ","app ","ios","android","devops","sysadmin","helpdesk","it support","technical support","data analyst","data scientist","machine learning","artificial intelligence"," ai ","cyber","qa ","tester","scrum","product owner","ux","ui designer","graphic designer","entwickler","informatiker","programmierer","développeur","informaticien","desarrollador","programador","sviluppatore","programmatore","ontwikkelaar","développeur","developpeur","informaticien"],
"Construction":["construction","building","bricklayer","roofer","painter","decorator","plasterer","tiler","scaffolder","crane","excavator","foreman","site ","handyman","maintenance technician","facility technician","bauarbeiter","handwerker","maler","dachdecker","maurer","zimmermann","chantier","bâtiment","peintre","obrero","construcción","pintor","muratore","edilizia","imbianchino","bouwvakker","timmerman","schilder","elektricien","lasser","metselaar","dakwerker","loodgieter","timmerman","maçon","macon","électricien","electricien","soudeur","plombier","menuisier","ouvrier du bâtiment"],
"Retail/Sales":["retail","sales","shop","store","cashier","merchandiser","promoter","telesales","business development","account executive","verkäuferin","einzelhandel","vertrieb","vendeuse","vente","comercial","ventas","dependiente","vendita","commesso","negocio","winkelmedewerker","verkoop","winkelmedewerker","verkoper","verkoopmedewerker","kassier","vendeur","vendeuse","caissier","caissière"],
"Office/Admin":["office","admin"," reception ","secretary","data entry","customer service","call centre","call center","operations","project manager","coordinator","assistant","clerk","receptionist","hr ","recruiter","recruitment","marketing","social media","content","copywriter","translator","interpreter","sachbearbeiter","bürokraft","sekretär","empfangskraft","accueil","secrétaire","administratif","oficina","secretaria","atención al cliente","ufficio","segretaria","impiegato","kantoor","secretaresse","klantenservice","administratief","bediende","dossierbeheerder","onthaalmedewerker","employé administratif","employe administratif","assistant administratif","secrétaire"],
"Driving/Delivery":["driver","driving","delivery","courier","chauffeur","truck","van ","bus driver","taxi","rider","logistics","fahrer","kraftfahrer","lieferfahrer","livreur","chauffeur-livreur","repartidor","conductor","autista","corriere","bezorger","chauffeur","chauffeur ce","chauffeur c","vrachtwagenchauffeur","bestelwagenchauffeur","livreur","conducteur"],
"Cleaning":["cleaner","cleaning","housekeeper","janitor","domestic","laundry","reinigungskraft","putzkraft","hausdame","femme de ménage","nettoyage","limpiador","limpieza","addetto pulizie","pulizie","schoonmaker","schoonmaak"],
"Warehouse":["warehouse","picker","packer","forklift","stock","inventory","dispatch","goods in","lagerarbeiter","lagermitarbeiter","kommissionierer","magasinier","préparateur","mozo de almacén","almacén","magazziniere","magazijnmedewerker","orderpicker","magazijnier","magazijnmedewerker","heftruckchauffeur","reachtruck","cariste","magasinier","préparateur de commandes","preparateur de commandes"],
"Education":["teacher","tutor","lecturer","professor","school","nursery","kindergarten","childcare","trainer","instructor","education","lehrer","erzieher","kinderpfleger","enseignant","professeur","animateur","profesor","maestro","educador","insegnante","educatore","leraar","docent","pedagogisch","leerkracht","onderwijzer","kinderbegeleider","enseignant","éducateur","educateur","puéricultrice"],
"Finance":["finance","accountant","accounting","bookkeeper","payroll","bank","insurance","auditor","tax ","buchhalter","steuerberater","finanz","comptable","finance","contable","finanzas","ragioniere","contabilità","boekhouder","financieel","boekhouder","accountant","financieel medewerker","comptable","gestionnaire de paie"],
"Engineering":["engineer","engineering","mechanic","technician","maintenance","electrical","mechanical","industrial","manufacturing","production","machine operator","cnc","welder","fitter","ingenieur","techniker","mechaniker","elektroniker","ingénieur","technicien","mécanicien","ingeniero","técnico","mecánico","ingegnere","tecnico","meccanico","monteur","technicus","technieker","onderhoudstechnieker","storingstechnieker","elektromecanicien","mechanieker","technicien de maintenance","électromécanicien","electromecanicien","mécanicien","mecanicien"],
}
for _k,_v in _EXTRA.items(): KEYWORDS.setdefault(_k,[]).extend(_v)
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
 ("Ireland","🇮🇪",["ireland","dublin","cork","galway","limerick","waterford","kilkenny","bray"]),
 ("Poland","🇵🇱",["poland","warsaw","krakow","kraków","wroclaw","poznan"]),
 ("Portugal","🇵🇹",["portugal","lisbon","porto"]),
 ("Austria","🇦🇹",["austria","österreich","vienna","wien","graz","salzburg"]),
 ("Belgium","🇧🇪",["belgium","belgië","belgique","brussels","bruxelles","brussel","antwerp","antwerpen","ghent","gent","bruges","brugge","liège","liege","charleroi","namur","hasselt","leuven","kortrijk","ostend","oostende"]),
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
 ("Croatia","🇭🇷",["croatia","hrvatska","zagreb","split","rijeka","osijek"]),
 ("Czechia","🇨🇿",["czechia","czech republic","česko","prague","praha","brno","ostrava","kolin","kolín"]),
 ("Estonia","🇪🇪",["estonia","eesti","tallinn","tartu"]),
 ("Greece","🇬🇷",["greece","athens","thessaloniki","kallithea","piraeus"]),
 ("Hungary","🇭🇺",["hungary","magyarország","budapest","szeged","debrecen","kecel"]),
 ("Iceland","🇮🇸",["iceland","ísland","reykjavik","reykjavík","akureyri"]),
 ("Latvia","🇱🇻",["latvia","latvija","riga","rīga","daugavpils"]),
 ("Liechtenstein","🇱🇮",["liechtenstein","vaduz","schaan","triesen","balzers","eschen"]),
 ("Lithuania","🇱🇹",["lithuania","lietuva","vilnius","kaunas","klaipeda","klaipėda"]),
 ("Luxembourg","🇱🇺",["luxembourg","luxembourg centre","esch-sur-alzette"]),
 ("Slovakia","🇸🇰",["slovakia","slovensko","bratislava","kosice","košice","zilina","žilina"]),
 ("Slovenia","🇸🇮",["slovenia","slovenija","ljubljana","maribor","celje"]),
 ("Worldwide","🌐",["worldwide","anywhere","global","europe","emea","asia"]),
]
SCHENGEN=["Austria","Belgium","Croatia","Czechia","Denmark","Estonia","Finland","France","Germany","Greece","Hungary","Iceland","Italy","Latvia","Liechtenstein","Lithuania","Luxembourg","Malta","Netherlands","Norway","Poland","Portugal","Slovakia","Slovenia","Spain","Sweden","Switzerland"]
# Fixed developed-country scope. Every country here always gets a page, so a
# country/category URL Google has seen never turns into a 404 when its job
# count drops to zero between refreshes (Search Console 404 report, Dec 2026).
ALLOWED_COUNTRIES={"Malta","Germany","United Kingdom","USA","France","Netherlands","Switzerland","Canada","Spain","Italy","Ireland","Poland","Portugal","Austria","Belgium","Sweden","Norway","Denmark","Finland","Australia","UAE","New Zealand","Qatar","Saudi Arabia","Singapore","Japan","South Korea","Croatia","Czechia","Estonia","Greece","Hungary","Iceland","Latvia","Liechtenstein","Lithuania","Luxembourg","Slovakia","Slovenia","Remote","Worldwide"}
def fetch_text(url,timeout=25,limit=14000000):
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
    text=" "+(job["title"]+" "+job["company"]+" "+" ".join(job.get("tags",[]))+" "+job["summary"][:200]).lower()+" "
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
def parse_salarynum(salary):
    s=re.sub(r"(\d),(\d)\s*([kK])\b",r"\1.\2\3",str(salary or "")); nums=[]
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*([kK])?\b",s):
        try: v=float(m.group(1).replace(",",""))
        except: continue
        if m.group(2): v*=1000
        nums.append(v)
    return max(nums) if nums else 0
def format_salary(salary):
    s=re.sub(r"(\d),(\d)\s*([kK])\b",r"\1.\2\3",str(salary or ""))
    def ksub(m):
        v=float(m.group(1).replace(",",""))*1000
        return f"{v:,.0f}"
    s=re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*[kK]\b",ksub,s)
    def nsub(m):
        v=float(m.group(0).replace(",",""))
        return f"{v:,.0f}" if v>=1000 else m.group(0)
    return re.sub(r"\d[\d,]*(?:\.\d+)?",nsub,s)
def add(jobs,**kw):
    if kw.get("title") and kw.get("link","").startswith("http"):
        kw.setdefault("company","Company"); kw.setdefault("location","Remote"); kw.setdefault("type","Full-time")
        kw.setdefault("salary",""); kw.setdefault("logo",""); kw.setdefault("tags",[]); kw.setdefault("remote",False)
        kw["summary"]=clean(kw.get("summary","")); kw["published"]=parse_date(kw.get("published"))
        t=str(kw["type"]).lower()
        kw["typekey"]="remote" if kw["remote"] or "remote" in t else ("part-time" if "part" in t else "full-time")
        if kw["typekey"]=="remote" and "remote" not in t: kw["type"]="Remote · "+str(kw["type"])
        kw["categories"]=classify(kw); kw["country"],kw["flag"]=country_of(kw)
        loc=str(kw.get("location") or ""); city=loc.split(",")[0].strip()
        kw["city"]=city if city and city.lower() not in (kw["country"].lower(),"remote","worldwide") and len(city)<40 else ""
        text=(str(kw.get("title",""))+" "+str(kw.get("summary",""))+" "+" ".join(kw.get("tags",[]))).lower()
        kw["visa"]=any(w in text for w in ["visa sponsorship","sponsor visa","work permit","visa support","relocation package","relocation support","sponsorship available"])
        langs=[]
        for lang,words in [("English",["english"]),("German",["german","deutsch"]),("French",["french","français"]),("Spanish",["spanish","español"]),("Italian",["italian","italiano"]),("Dutch",["dutch","nederlands"]),("Maltese",["maltese","malti"]),("Polish",["polish","polski"]),("Portuguese",["portuguese","português"])]:
            if any(w in text for w in words): langs.append(lang)
        kw["langs"]=langs
        kw["salarynum"]=parse_salarynum(kw.get("salary"))
        kw["salary"]=format_salary(kw.get("salary"))
        jobs.append(kw)

def slug_title(s):
    s=urllib.parse.unquote(s or "")
    s=re.sub(r"[-_]+"," ",s); s=re.sub(r"\s+"," ",s).strip()
    s=re.sub(r"\b(fh|mfnb|fmnb|m w d|w m d)\b","",s,flags=re.I).strip()
    return s.title() if s.islower() or s.isupper() else s[:1].upper()+s[1:]

# Per-country sitemap sources: (name, country, url, regex, cap, company_label)
# regex groups: title slug required; loc / company optional named groups.
SITEMAP_SOURCES=[
 ("Jobbird UK","United Kingdom","https://www.jobbird.com/uk/sitemaps/jobs.xml?page=1",r"/uk/job/\d+-(?P<title>[^/]+)",1200,"Employer via Jobbird"),
 ("Jobbird UK 2","United Kingdom","https://www.jobbird.com/uk/sitemaps/jobs.xml?page=2",r"/uk/job/\d+-(?P<title>[^/]+)",1200,"Employer via Jobbird"),
 ("Jobbird UK 3","United Kingdom","https://www.jobbird.com/uk/sitemaps/jobs.xml?page=3",r"/uk/job/\d+-(?P<title>[^/]+)",1200,"Employer via Jobbird"),
 ("Randstad UK","United Kingdom","https://www.randstad.co.uk/sitemaps/jobs/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_\d+/",1500,"Randstad UK client"),
 ("Jobware","Germany","https://www.jobware.de/jobsearch/sitemap/sitemap-advertisements.xml",r"/job/(?P<title>.+)-\d{6,}$",2000,"Employer via Jobware"),
 ("Jobbird DE","Germany","https://www.jobbird.com/de/sitemaps/jobs.xml?page=1",r"/de/stellenangebote/\d+-(?P<title>[^/]+)",1000,"Employer via Jobbird"),
 ("Jobbird DE 2","Germany","https://www.jobbird.com/de/sitemaps/jobs.xml?page=2",r"/de/stellenangebote/\d+-(?P<title>[^/]+)",1000,"Employer via Jobbird"),
 ("Jobbird DE 3","Germany","https://www.jobbird.com/de/sitemaps/jobs.xml?page=3",r"/de/stellenangebote/\d+-(?P<title>[^/]+)",1000,"Employer via Jobbird"),
 ("Randstad DE","Germany","https://www.randstad.de/sitemaps/jobs/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1500,"Randstad Germany client"),
 ("Randstad DE 2","Germany","https://www.randstad.de/sitemaps/jobs/sitemap-jobdetails-2.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1500,"Randstad Germany client"),
 ("Randstad DE 3","Germany","https://www.randstad.de/sitemaps/jobs/sitemap-jobdetails-3.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1000,"Randstad Germany client"),
 ("Randstad France","France","https://www.randstad.fr/sitemaps/jobs/sitemap-jobdetails.xml",r"/emploi/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1800,"Randstad France client"),
 ("Randstad France 2","France","https://www.randstad.fr/sitemaps/jobs/sitemap-jobdetails-2.xml",r"/emploi/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1800,"Randstad France client"),
 ("Randstad Italy","Italy","https://www.randstad.it/sitemaps/jobs/it/sitemap-jobdetails.xml",r"/offerte-lavoro/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1500,"Randstad Italy client"),
 ("Randstad Italy 2","Italy","https://www.randstad.it/sitemaps/jobs/it/sitemap-jobdetails-2.xml",r"/offerte-lavoro/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1500,"Randstad Italy client"),
 ("Umana Italy","Italy","https://www.umana.it/jobs-sitemap.xml",r"/offerte-di-lavoro/(?P<title>[^/]+)/\d+/",1000,"Umana client"),
 ("Umana Italy 2","Italy","https://www.umana.it/jobs-sitemap2.xml",r"/offerte-di-lavoro/(?P<title>[^/]+)/\d+/",1000,"Umana client"),
 ("Turijobs Spain","Spain","https://www.turijobs.com/es-es/sitemap/active-offers.xml",r"/oferta-trabajo/(?P<loc>[^/]+)/(?P<title>[^/]+)/\d+",2000,"Employer via Turijobs"),
 ("Hosteleo Spain","Spain","https://hosteleo.com/sitemap.xml",r"/es/[^/]+/(?P<loc>[^/]+)/\d+/(?P<title>[^/]+)",500,"Employer via Hosteleo"),
 ("Randstad Spain","Spain","https://www.randstad.es/candidate-offers_sitemap_1.xml",r"/oferta/(?P<title>.+)-\d+/",500,"Randstad Spain client"),
 ("Randstad Spain 2","Spain","https://www.randstad.es/candidate-offers_sitemap_2.xml",r"/oferta/(?P<title>.+)-\d+/",500,"Randstad Spain client"),
 ("Randstad Spain 3","Spain","https://www.randstad.es/candidate-offers_sitemap_3.xml",r"/oferta/(?P<title>.+)-\d+/",500,"Randstad Spain client"),
 ("Jobbird NL","Netherlands","https://www.jobbird.com/nl/sitemaps/jobs.xml?page=1",r"/nl/vacature/\d+-(?P<title>[^/]+)",1200,"Employer via Jobbird"),
 ("Jobbird NL 2","Netherlands","https://www.jobbird.com/nl/sitemaps/jobs.xml?page=2",r"/nl/vacature/\d+-(?P<title>[^/]+)",1200,"Employer via Jobbird"),
 ("Jobbird NL 3","Netherlands","https://www.jobbird.com/nl/sitemaps/jobs.xml?page=3",r"/nl/vacature/\d+-(?P<title>[^/]+)",1200,"Employer via Jobbird"),
 ("Recruit Ireland","Ireland","https://www.recruitireland.com/sitemap.xml",r"/company/(?P<company>[^/]+)/job/(?P<title>.+)-\d+$",1500,"Employer via Recruit Ireland"),
 ("DrJobs UAE","UAE","https://drjobs.ae/sitemap-jd-uae-1.xml",r"/jobs/(?P<title>.+)-[A-Z0-9]{12,}$",2500,"Employer via DrJobs"),
 ("DrJobs UAE 2","UAE","https://drjobs.ae/sitemap-jd-uae-2.xml",r"/jobs/(?P<title>.+)-[A-Z0-9]{12,}$",2500,"Employer via DrJobs"),
 ("CharityVillage Canada","Canada","https://www.charityvillage.com/sitemap.xml?page=1",r"/job/(?P<title>.+)-\d+/?$",1000,"Nonprofit via CharityVillage"),
 ("Randstad Australia","Australia","https://www.randstad.com.au/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",2500,"Randstad Australia client"),
 ("Randstad NZ","New Zealand","https://www.randstad.co.nz/sitemaps/jobs/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",200,"Randstad NZ client"),
 ("Idealist USA","USA","https://www.idealist.org/sitemap-jobs-en-1.xml",r"/en/[^/]+-job/[0-9a-f]{32}-(?P<title>[^/]+)",2500,"Nonprofit via Idealist"),
 ("Authentic Jobs USA","USA","https://authenticjobs.com/job-sitemap.xml",r"/job/\d+/(?P<title>[^/]+)/",300,"Employer via Authentic Jobs"),
 ("Randstad Austria","Austria","https://www.randstad.at/sitemaps/jobs/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_\d+/",1000,"Randstad Austria client"),
 ("Randstad Belgium","Belgium","https://www.randstad.be/sitemaps/jobs/nl/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",2600,"Randstad Belgium client"),
 ("Randstad Belgium FR","Belgium","https://www.randstad.be/sitemaps/jobs/fr/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1200,"Randstad Belgium client"),
 ("Randstad Belgium EN","Belgium","https://www.randstad.be/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",500,"Randstad Belgium client"),
 ("Randstad Switzerland","Switzerland","https://www.randstad.ch/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",500,"Randstad Switzerland client"),
 ("Randstad Czechia","Czechia","https://www.randstad.cz/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",500,"Randstad Czechia client"),
 ("Randstad Denmark","Denmark","https://www.randstad.dk/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_\d+/",500,"Randstad Denmark client"),
 ("Randstad Greece","Greece","https://www.randstad.gr/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_\d+/",800,"Randstad Greece client"),
 ("Randstad Hungary","Hungary","https://www.randstad.hu/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_\d+/",800,"Randstad Hungary client"),
 ("Randstad Luxembourg","Luxembourg","https://www.randstad.lu/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_\d+/",500,"Randstad Luxembourg client"),
 ("Randstad Norway","Norway","https://www.randstad.no/sitemaps/jobs/sitemap-jobdetails.xml",r"/ledige-stillinger/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_\d+/",500,"Randstad Norway client"),
 ("Randstad Poland","Poland","https://www.randstad.pl/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",500,"Randstad Poland client"),
 ("Randstad Portugal","Portugal","https://www.randstad.pt/sitemaps/jobs/sitemap-jobdetails.xml",r"/empregos/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",1200,"Randstad Portugal client"),
 ("Randstad Sweden","Sweden","https://www.randstad.se/sitemaps/jobs/en/sitemap-jobdetails.xml",r"/jobs/(?P<title>[^/_]+)_(?P<loc>[^/_]+)_[^/]+/",200,"Randstad Sweden client"),
 ("Alfred Iceland","Iceland","https://alfred.is/sitemap-jobs.xml",r"/starf/(?P<title>[^/]+)",800,"Employer via Alfred Iceland"),
 ("CV.ee Estonia","Estonia","https://www.cv.ee/jobs-sitemap.xml",r"/vacancy/\d+/(?P<company>[^/]+)/(?P<title>[^/]+)",1200,"Employer via CV.ee"),
 ("CV.lv Latvia","Latvia","https://www.cv.lv/jobs-sitemap.xml",r"/vacancy/\d+/(?P<company>[^/]+)/(?P<title>[^/]+)",1200,"Employer via CV.lv"),
 ("CV.lt Lithuania","Lithuania","https://www.cv.lt/sitemaps/sitemap_cvl_jobads_current.xml",r"cv\.lt/(?P<title>.+)-\d{6,}$",1200,"Employer via CV.lt"),
 ("Profesia Slovakia","Slovakia","https://www.profesia.sk/sitemap.xml",r"/praca/(?P<title>[^/]+)/O\d+",1500,"Employer via Profesia.sk"),
 ("Manpower Finland","Finland","https://www.manpower.fi/job/sitemap.xml",r"/en/job/(?P<title>.+)-\d+$",200,"Manpower Finland client"),
 ("Manpower Croatia","Croatia","https://www.manpower.hr/sitemap.xml",r"/job-posts/(?P<loc>[^/]+)/(?P<title>[^/]+)",300,"Manpower Croatia client"),
 ("Manpower Slovenia","Slovenia","https://www.manpower.si/sitemap.xml",r"/job-posts/(?P<loc>[^/]+)/(?P<title>[^/]+)",300,"Manpower Slovenia client"),
 ("Alfred Malta","Malta","https://alfred.com.mt/sitemap-jobs.xml",r"/job/(?P<title>[^/]+)",2500,"Malta employer via Alfred"),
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
            source=re.sub(r" \d+$","",name),published=mod,remote=("remote" in title.lower()))))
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
    def jobtech_sweden():
        for offset in range(0,1000,100):
            d=fetch_json(f"https://jobsearch.api.jobtechdev.se/search?limit=100&offset={offset}&sort=pubdate-desc")
            for j in d.get("hits",[]):
                wa=j.get("workplace_address") or {}
                loc=", ".join(x for x in [wa.get("city") or wa.get("municipality"),"Sweden"] if x)
                add(jobs,title=j.get("headline"),company=(j.get("employer") or {}).get("name") or "Employer via Arbetsförmedlingen",
                    link=j.get("webpage_url"),location=loc,type=(j.get("employment_type") or {}).get("label") or "Full-time",
                    summary=(j.get("description") or {}).get("text") or "",source="Arbetsförmedlingen Sweden",
                    published=j.get("publication_date"),remote=False)
    for name,fn in [("Remote OK",remoteok),("Arbeitnow",arbeitnow),("Jobicy",jobicy),("Himalayas",himalayas),
                    ("Remotive",remotive),("Working Nomads",nomads),("Job Bank Canada",jobbank),("Arbetsförmedlingen Sweden",jobtech_sweden)]:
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
    jobs=[j for j in jobs if j["country"] in ALLOWED_COUNTRIES]
    cutoff=datetime.now(timezone.utc)-timedelta(days=45)
    jobs=[j for j in jobs if not j["published"] or j["published"]>=cutoff]
    epoch=datetime.min.replace(tzinfo=timezone.utc)
    jobs.sort(key=lambda j:j["published"] or epoch,reverse=True)
    seen=set(); unique=[]
    for j in jobs:
        k=j["link"].lower().strip()
        generic=any(w in j["company"].lower() for w in ["via ","client","employer","company"])
        if not generic:
            fk=re.sub(r"[^a-z0-9]+"," ",(j["title"]+" "+j["company"]+" "+j.get("city","")+" "+j["country"]).lower()).strip()
            if fk in seen: continue
            seen.add(fk)
        if k not in seen: seen.add(k); unique.append(j)
    # Malta first (all), then guarantee top jobs per country, then newest overall
    selected=[]; chosen=set()
    def take(j):
        if id(j) not in chosen and len(selected)<CAP:
            chosen.add(id(j)); selected.append(j)
    for j in unique:
        if j["country"]=="Malta": take(j)
    # Rebalance: guarantee every country (incl. Ireland + all Schengen) a fair
    # share before big countries fill the cap; max 1800 per non-Malta country.
    by_country={}
    for j in unique: by_country.setdefault(j["country"],[]).append(j)
    for threshold in (250,500,900):
        for c in sorted(by_country,key=lambda c:(c!="Malta",c)):
            for j in by_country[c][:threshold]: take(j)
    _cnt=Counter(j["country"] for j in selected)
    for j in unique:
        if len(selected)>=CAP: break
        if id(j) in chosen: continue
        if _cnt[j["country"]]<1800 or j["country"]=="Malta":
            take(j); _cnt[j["country"]]+=1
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
      <p class="summary">{esc(j['summary'][:500])}</p>{'<button class="see-more" type="button" aria-expanded="false">See more</button>' if len(j['summary'])>110 else ''}
      <div class="card-foot"><span>via {esc(j['source'])}</span><span class="foot-btns"><button class="details">Details</button><a href="{esc(j['link'])}" target="_blank" rel="noopener">Apply →</a></span></div></article>'''

PORTALS={
"Malta":[("Alfred Jobs","https://alfred.com.mt","🏨 Hospitality + all"),("Jobsplus","https://jobsplus.gov.mt","🏛️ Official"),("Keepmeposted","https://keepmeposted.com.mt","💼 All jobs"),("MaltaPark Jobs","https://www.maltapark.com/jobs","💼 All jobs"),("EURES Malta","https://eures.europa.eu","🇪🇺 Europe"),("LinkedIn Malta","https://www.linkedin.com/jobs","💼 All jobs"),("Careerjet Malta","https://www.careerjet.com.mt","💼 All jobs")],
"Germany":[("Arbeitsagentur","https://www.arbeitsagentur.de/jobsuche","🏛️ Official"),("StepStone","https://www.stepstone.de","💼 All jobs"),("Indeed DE","https://de.indeed.com","💼 All jobs"),("Monster DE","https://www.monster.de","💼 All jobs"),("XING Jobs","https://www.xing.com/jobs","💼 All jobs"),("Jobware","https://www.jobware.de","💼 All jobs"),("Hotelcareer","https://www.hotelcareer.de","🏨 Hospitality"),("Medi-Karriere","https://www.medi-karriere.de","🩺 Healthcare"),("heise Jobs","https://jobs.heise.de","💻 IT")],
"United Kingdom":[("Reed","https://www.reed.co.uk","💼 All jobs"),("Totaljobs","https://www.totaljobs.com","💼 All jobs"),("Indeed UK","https://uk.indeed.com","💼 All jobs"),("CV-Library","https://www.cv-library.co.uk","💼 All jobs"),("Jobsite","https://www.jobsite.co.uk","💼 All jobs"),("NHS Jobs","https://www.jobs.nhs.uk","🩺 Healthcare"),("The Caterer","https://www.thecaterer.com","🏨 Hospitality"),("CWJobs","https://www.cwjobs.co.uk","💻 IT")],
"France":[("France Travail","https://www.francetravail.fr","🏛️ Official"),("Indeed FR","https://fr.indeed.com","💼 All jobs"),("HelloWork","https://www.hellowork.com","💼 All jobs"),("Apec","https://www.apec.fr","👔 Executives"),("Monster FR","https://www.monster.fr","💼 All jobs"),("Leboncoin Emploi","https://www.leboncoin.fr/emploi/offres","💼 All jobs"),("L'Hôtellerie Restauration","https://www.lhotellerie-restauration.fr","🏨 Hospitality")],
"Italy":[("Indeed IT","https://it.indeed.com","💼 All jobs"),("InfoJobs IT","https://www.infojobs.it","💼 All jobs"),("Randstad IT","https://www.randstad.it","💼 All jobs"),("Monster IT","https://www.monster.it","💼 All jobs"),("Subito Lavoro","https://www.subito.it/annunci-italia/vendita/offerte-lavoro/","💼 All jobs"),("Bakeca Lavoro","https://www.bakeca.it/annunci/offro-lavoro/","💼 All jobs"),("Job in Tourism","https://www.jobintourism.it","🏨 Hospitality")],
"Spain":[("InfoJobs","https://www.infojobs.net","💼 All jobs"),("Indeed ES","https://es.indeed.com","💼 All jobs"),("SEPE","https://www.sepe.es","🏛️ Official"),("Turijobs","https://www.turijobs.com","🏨 Hospitality"),("Hosteleo","https://hosteleo.com","🏨 Hospitality"),("Randstad ES","https://www.randstad.es","💼 All jobs"),("Tecnoempleo","https://www.tecnoempleo.com","💻 IT"),("Jobatus","https://www.jobatus.es","💼 All jobs")],
"Netherlands":[("Indeed NL","https://nl.indeed.com","💼 All jobs"),("Nationale Vacaturebank","https://www.nationalevacaturebank.nl","💼 All jobs"),("Werk.nl","https://www.werk.nl","🏛️ Official"),("Monsterboard","https://www.monsterboard.nl","💼 All jobs"),("Intermediair","https://www.intermediair.nl","👔 Professional"),("Jobbird NL","https://www.jobbird.com/nl","💼 All jobs"),("Zorgwerk","https://www.zorgwerk.nl","🩺 Healthcare")],
"Ireland":[("IrishJobs","https://www.irishjobs.ie","💼 All jobs"),("Jobs.ie","https://www.jobs.ie","💼 All jobs"),("Indeed IE","https://ie.indeed.com","💼 All jobs"),("Recruit Ireland","https://www.recruitireland.com","💼 All jobs"),("PublicJobs","https://www.publicjobs.ie","🏛️ Official"),("HealthcareJobs.ie","https://www.healthcarejobs.ie","🩺 Healthcare")],
"UAE":[("Bayt UAE","https://www.bayt.com/en/uae/jobs/","💼 All jobs"),("Naukrigulf","https://www.naukrigulf.com","💼 All jobs"),("Indeed AE","https://ae.indeed.com","💼 All jobs"),("GulfTalent","https://www.gulftalent.com","💼 All jobs"),("Dubizzle Jobs","https://dubai.dubizzle.com/jobs/","💼 All jobs"),("CatererGlobal","https://www.catererglobal.com","🏨 Hospitality")],
"Canada":[("Job Bank","https://www.jobbank.gc.ca","🏛️ Official"),("Indeed CA","https://ca.indeed.com","💼 All jobs"),("Workopolis","https://www.workopolis.com","💼 All jobs"),("Eluta","https://www.eluta.ca","💼 All jobs"),("Jobboom","https://www.jobboom.com","💼 All jobs"),("CharityVillage","https://charityvillage.com","❤️ Non-profit")],
"Australia":[("SEEK","https://www.seek.com.au","💼 All jobs"),("Indeed AU","https://au.indeed.com","💼 All jobs"),("Jora","https://au.jora.com","💼 All jobs"),("CareerOne","https://www.careerone.com.au","💼 All jobs"),("APS Jobs","https://www.apsjobs.gov.au","🏛️ Official"),("EthicalJobs","https://www.ethicaljobs.com.au","❤️ Non-profit")],
"USA":[("Indeed","https://www.indeed.com","💼 All jobs"),("LinkedIn Jobs","https://www.linkedin.com/jobs","💼 All jobs"),("USAJobs","https://www.usajobs.gov","🏛️ Official"),("ZipRecruiter","https://www.ziprecruiter.com","💼 All jobs"),("Glassdoor","https://www.glassdoor.com/Job/index.htm","💼 All jobs"),("Dice","https://www.dice.com","💻 IT"),("Idealist","https://www.idealist.org","❤️ Non-profit")],
"Switzerland":[("jobs.ch","https://www.jobs.ch","💼 All jobs"),("Indeed CH","https://ch.indeed.com","💼 All jobs"),("JobScout24","https://www.jobscout24.ch","💼 All jobs"),("jobup.ch","https://www.jobup.ch","💼 All jobs")],
"Austria":[("AMS","https://www.ams.at","🏛️ Official"),("karriere.at","https://www.karriere.at","💼 All jobs"),("StepStone AT","https://www.stepstone.at","💼 All jobs"),("Indeed AT","https://at.indeed.com","💼 All jobs")],
"Belgium":[("VDAB","https://www.vdab.be","🏛️ Official Flanders"),("Actiris","https://www.actiris.brussels","🏛️ Official Brussels"),("Le Forem","https://www.leforem.be","🏛️ Official Wallonia"),("Indeed BE","https://be.indeed.com","💼 All jobs"),("StepStone BE","https://www.stepstone.be","💼 All jobs"),("Jobat","https://www.jobat.be","💼 All jobs"),("Randstad BE","https://www.randstad.be","💼 All jobs")],
"Sweden":[("Arbetsförmedlingen","https://arbetsformedlingen.se/platsbanken","🏛️ Official"),("Indeed SE","https://se.indeed.com","💼 All jobs"),("Monster SE","https://www.monster.se","💼 All jobs"),("Jobbsafari","https://www.jobbsafari.se","💼 All jobs")],
"Norway":[("NAV","https://www.nav.no","🏛️ Official"),("Finn Jobb","https://www.finn.no/job","💼 All jobs"),("Indeed NO","https://no.indeed.com","💼 All jobs")],
"Denmark":[("Jobnet","https://jobnet.dk","🏛️ Official"),("Indeed DK","https://dk.indeed.com","💼 All jobs"),("Jobindex","https://www.jobindex.dk","💼 All jobs")],
"Finland":[("Työmarkkinatori","https://tyomarkkinatori.fi","🏛️ Official"),("Duunitori","https://duunitori.fi","💼 All jobs"),("Indeed FI","https://fi.indeed.com","💼 All jobs")],
"Poland":[("Pracuj.pl","https://www.pracuj.pl","💼 All jobs"),("Indeed PL","https://pl.indeed.com","💼 All jobs"),("OLX Praca","https://www.olx.pl/praca/","💼 All jobs"),("Rocket Jobs","https://rocketjobs.pl","💻 IT")],
"Portugal":[("Net-Empregos","https://www.net-empregos.com","💼 All jobs"),("Indeed PT","https://pt.indeed.com","💼 All jobs"),("Sapo Emprego","https://emprego.sapo.pt","💼 All jobs"),("Turijobs PT","https://www.turijobs.pt","🏨 Hospitality")],
"New Zealand":[("SEEK NZ","https://www.seek.co.nz","💼 All jobs"),("Trade Me Jobs","https://www.trademe.co.nz/a/jobs","💼 All jobs"),("Indeed NZ","https://nz.indeed.com","💼 All jobs")],
"Qatar":[("Bayt Qatar","https://www.bayt.com/en/qatar/jobs/","💼 All jobs"),("Naukrigulf","https://www.naukrigulf.com","💼 All jobs"),("GulfTalent Qatar","https://www.gulftalent.com/qatar/jobs","💼 All jobs")],
"Saudi Arabia":[("Bayt Saudi","https://www.bayt.com/en/saudi-arabia/jobs/","💼 All jobs"),("Naukrigulf","https://www.naukrigulf.com","💼 All jobs"),("GulfTalent Saudi","https://www.gulftalent.com/saudi-arabia/jobs","💼 All jobs")],
"Singapore":[("MyCareersFuture","https://www.mycareersfuture.gov.sg","🏛️ Official"),("JobStreet SG","https://sg.jobstreet.com","💼 All jobs"),("Indeed SG","https://sg.indeed.com","💼 All jobs"),("JobsDB SG","https://sg.jobsdb.com","💼 All jobs")],
"Japan":[("Indeed JP","https://jp.indeed.com","💼 All jobs"),("GaijinPot Jobs","https://jobs.gaijinpot.com","🌍 English jobs"),("Daijob","https://www.daijob.com","🌍 Bilingual"),("Rikunabi","https://next.rikunabi.com","💼 All jobs")],
"South Korea":[("Saramin","https://www.saramin.co.kr","💼 All jobs"),("JobKorea","https://www.jobkorea.co.kr","💼 All jobs"),("Indeed KR","https://kr.indeed.com","💼 All jobs")],
"Croatia":[("MojPosao","https://www.moj-posao.net","💼 All jobs"),("Posao.hr","https://www.posao.hr","💼 All jobs"),("Indeed HR","https://hr.indeed.com","💼 All jobs"),("Manpower HR","https://www.manpower.hr","💼 All jobs"),("HZZ","https://www.hzz.hr","🏛️ Official")],
"Czechia":[("Jobs.cz","https://www.jobs.cz","💼 All jobs"),("Prace.cz","https://www.prace.cz","💼 All jobs"),("Indeed CZ","https://cz.indeed.com","💼 All jobs"),("Randstad CZ","https://www.randstad.cz","💼 All jobs"),("Úřad práce","https://www.uradprace.cz","🏛️ Official")],
"Estonia":[("CV.ee","https://www.cv.ee","💼 All jobs"),("CV Keskus","https://www.cvkeskus.ee","💼 All jobs"),("Indeed EE","https://ee.indeed.com","💼 All jobs"),("Töötukassa","https://www.tootukassa.ee","🏛️ Official")],
"Greece":[("Kariera.gr","https://www.kariera.gr","💼 All jobs"),("Indeed GR","https://gr.indeed.com","💼 All jobs"),("Randstad GR","https://www.randstad.gr","💼 All jobs"),("DYPA","https://www.dypa.gov.gr","🏛️ Official")],
"Hungary":[("Profession.hu","https://www.profession.hu","💼 All jobs"),("Indeed HU","https://hu.indeed.com","💼 All jobs"),("Randstad HU","https://www.randstad.hu","💼 All jobs"),("CV Online HU","https://www.cvonline.hu","💼 All jobs")],
"Iceland":[("Alfred Iceland","https://alfred.is","💼 All jobs"),("Vinnumálastofnun","https://www.vinnumalastofnun.is","🏛️ Official"),("Indeed IS","https://is.indeed.com","💼 All jobs"),("Tvinna","https://www.tvinna.is","💼 All jobs")],
"Latvia":[("CV.lv","https://www.cv.lv","💼 All jobs"),("Indeed LV","https://lv.indeed.com","💼 All jobs"),("NVA","https://www.nva.gov.lv","🏛️ Official"),("SS.lv Darbs","https://www.ss.lv/lv/work/","💼 All jobs")],
"Liechtenstein":[("Stellen.li","https://www.stellen.li","💼 All jobs"),("Jobs.ch Liechtenstein","https://www.jobs.ch/en/vacancies/?location=liechtenstein","💼 All jobs"),("AMS Liechtenstein","https://www.ams.li","🏛️ Official"),("EURES","https://eures.europa.eu","🇪🇺 Europe")],
"Lithuania":[("CVbankas","https://www.cvbankas.lt","💼 All jobs"),("CV.lt","https://www.cv.lt","💼 All jobs"),("Indeed LT","https://lt.indeed.com","💼 All jobs"),("Užimtumo tarnyba","https://uzt.lt","🏛️ Official")],
"Luxembourg":[("Jobs.lu","https://www.jobs.lu","💼 All jobs"),("Moovijob","https://www.moovijob.com","💼 All jobs"),("Indeed LU","https://lu.indeed.com","💼 All jobs"),("ADEM","https://adem.public.lu","🏛️ Official"),("Randstad LU","https://www.randstad.lu","💼 All jobs")],
"Slovakia":[("Profesia.sk","https://www.profesia.sk","💼 All jobs"),("Indeed SK","https://sk.indeed.com","💼 All jobs"),("Manpower SK","https://www.manpower.sk","💼 All jobs"),("UPSVR","https://www.upsvr.gov.sk","🏛️ Official")],
"Slovenia":[("MojeDelo","https://www.mojedelo.com","💼 All jobs"),("Zaposlitev.net","https://www.zaposlitev.net","💼 All jobs"),("Indeed SI","https://si.indeed.com","💼 All jobs"),("Manpower SI","https://www.manpower.si","💼 All jobs"),("ZRSZ","https://www.ess.gov.si","🏛️ Official")],
"Remote":[("Remote OK","https://remoteok.com","🏠 Remote"),("We Work Remotely","https://weworkremotely.com","🏠 Remote"),("Remotive","https://remotive.com","🏠 Remote"),("Himalayas","https://himalayas.app","🏠 Remote"),("Jobicy","https://jobicy.com","🏠 Remote"),("Working Nomads","https://www.workingnomads.com","🏠 Remote"),("FlexJobs","https://www.flexjobs.com","🏠 Remote")],
}

def slugify(s):
    s=re.sub(r"[^a-z0-9]+","-",str(s).lower().replace("/","-")).strip("-")
    return s or "jobs"
def job_json(j):
    return dict(title=j["title"],company=j["company"],link=j["link"],location=j["location"],city=j.get("city",""),country=j["country"],flag=j["flag"],type=j["type"],typekey=j["typekey"],salary=j["salary"],salarynum=j.get("salarynum",0),visa=bool(j.get("visa")),langs=j.get("langs",[]),source=j["source"],ts=int(j["published"].timestamp()) if j["published"] else 0,cats=j["categories"],summary=j["summary"][:220],logo=j["logo"] if j["logo"].startswith("http") else "")

COOKIE_NOTICE = """<style>#cookieNotice{position:fixed;left:50%;bottom:14px;transform:translate(-50%,140%);z-index:40;max-width:min(620px,calc(100vw - 24px));background:#fff;color:#17202a;border:1px solid #f0dede;border-radius:999px;box-shadow:0 18px 44px rgba(20,27,35,.22);padding:10px 12px 10px 18px;display:flex;gap:12px;align-items:center;font:600 14px/1.4 Inter,system-ui,sans-serif;transition:transform .5s cubic-bezier(.22,1,.36,1)}#cookieNotice.show{transform:translate(-50%,0)}#cookieNotice a{color:#c40000;font-weight:800}#cookieNotice button{background:#c40000;color:#fff;border:0;border-radius:999px;padding:9px 18px;font:inherit;font-weight:800;cursor:pointer;flex:none}@media(max-width:560px){#cookieNotice{border-radius:20px;font-size:13px}}@media(prefers-reduced-motion:reduce){#cookieNotice{transition:none}}</style><div id="cookieNotice" role="region" aria-label="Cookie notice"><span>🍪 No tracking cookies. Saved jobs stay in your browser only. <a href="/privacy/">Privacy</a></span><button type="button" id="cookieOk">OK</button></div><script>(function(){try{if(localStorage.getItem('pluto-cookie-ok'))return;}catch(e){}var n=document.getElementById('cookieNotice');setTimeout(function(){n.classList.add('show')},700);document.getElementById('cookieOk').onclick=function(){try{localStorage.setItem('pluto-cookie-ok','1')}catch(e){}n.classList.remove('show');setTimeout(function(){n.remove()},550);};})();</script>"""

def page_shell(title,desc,path,body,noindex=False):
    url=f"https://{DOMAIN}{path}"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">{"<meta name=\"robots\" content=\"noindex,follow\">" if noindex else ""}<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{url}"><meta property="og:image" content="https://images.unsplash.com/photo-1521791136064-7986c2920216?w=1200&h=630&q=85&auto=format&fit=crop"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="https://images.unsplash.com/photo-1521791136064-7986c2920216?w=1200&h=630&q=85&auto=format&fit=crop">
<!-- Bing placeholder: after the Bing Webmaster Tools account is created, add the msvalidate.01 meta tag with the code Bing gives, here in the head -->
<!-- checklist-2026-12-15 -->
<!-- analytics placeholder: add GoatCounter script here after account is created; no visitor name/password/photo -->
<link rel="icon" href="/icon.svg"><link rel="manifest" href="/manifest.webmanifest">
<style>body{{margin:0;font-family:Inter,system-ui,sans-serif;color:#17202a;background:#fff}}header,main,footer{{max-width:1100px;margin:auto;padding:20px}}a{{color:#c40000;font-weight:800;text-decoration:none}}h1{{font-family:Georgia,serif;font-size:clamp(2rem,5vw,3.4rem);margin:.3em 0}}h2{{font-family:Georgia,serif}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}}.card{{border:1px solid #eee;border-radius:20px;padding:18px;box-shadow:0 10px 30px rgba(0,0,0,.06);display:flex;flex-direction:column;gap:8px}}.card h3{{margin:0}}.company{{color:#c40000;font-weight:900;margin:0}}.meta{{color:#667;margin:0}}.summary{{color:#556;line-height:1.45;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin:0}}.summary.expanded{{-webkit-line-clamp:unset;overflow:visible}}.see-more{{align-self:flex-start;border:0;background:none;color:#c40000;font:inherit;font-weight:900;cursor:pointer;padding:0}}.card-foot{{margin-top:8px;display:flex;justify-content:space-between;align-items:center}}.card-foot a{{background:#c40000;color:#fff;padding:10px 14px;border-radius:999px}}.logo,.save,.details,.badge{{display:none}}.salary{{color:#0f6b4f;font-weight:900}}.chips a{{display:inline-block;border:1px solid #f0dede;border-radius:999px;padding:8px 13px;margin:4px}}input,select,textarea{{width:100%;padding:13px;border:1px solid #ddd;border-radius:14px;font:inherit;margin:6px 0 14px}}label{{font-weight:900}}button{{background:#c40000;color:#fff;border:0;border-radius:999px;padding:14px 24px;font:inherit;font-weight:900;cursor:pointer}}footer{{color:#667;border-top:1px solid #eee;margin-top:40px}}@media(max-width:700px){{.grid{{grid-template-columns:1fr}}}}
body{{color:#141b23;-webkit-font-smoothing:antialiased}}header{{border-bottom:1px solid #e8e2dc;padding-bottom:16px}}header a{{margin-right:14px}}
h1{{letter-spacing:-.03em;line-height:1.05}}main{{line-height:1.65}}.card{{border-color:#e8e2dc;border-radius:18px;box-shadow:0 10px 30px rgba(20,27,35,.06)}}
.card h3{{letter-spacing:-.015em}}.chips a{{background:#fffaf6;border-color:#eadfd8;color:#8f0000}}
footer{{background:#10161d;color:#d8dee4;border-radius:20px;padding:24px;margin-bottom:28px}}footer a{{color:#ffb3b3}}
@media(max-width:700px){{header,main,footer{{padding:16px}}h1{{font-size:2.2rem}}}}
</style></head>
<body><header><a href="/">◎ PLUTO<b>PRESS</b> JOBS</a> &nbsp; <a href="/jobs/">Countries</a> &nbsp; <a href="/alerts/">Job Alerts</a> &nbsp; <a href="/employers/">Post a Job</a></header><main>{body}</main>
<footer><p><a href="/about/">About</a> · <a href="/contact/">Contact</a> · <a href="/privacy/">Privacy</a> · <a href="/terms/">Terms</a> · <a href="/report/">Report a job / scam warning</a></p><p>Plutopress is a job aggregator, not the employer. Always apply on the original website. Never pay anyone to apply for a job.</p></footer>
<script>document.addEventListener('click',e=>{{const b=e.target.closest('.see-more');if(!b)return;const p=b.previousElementSibling;const on=p.classList.toggle('expanded');b.textContent=on?'See less':'See more';b.setAttribute('aria-expanded',on);}});if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{{}});</script>{COOKIE_NOTICE}</body></html>"""
def seo_pages(jobs,now):
    # Returns (pages, sitemap_rels). A page is built for every allowed country
    # and every category in it, so no /jobs/<country>/<category>/ URL ever
    # 404s; thin pages (<3 jobs) are noindex and kept out of the sitemap.
    pages={}; sitemap_rels={"jobs/index.html"}
    cc=Counter(j["country"] for j in jobs)
    for _c in ALLOWED_COUNTRIES: cc.setdefault(_c,0)
    countries=sorted(ALLOWED_COUNTRIES,key=lambda c:(c!="Malta",-cc[c],c))
    idx="<h1>Jobs by Country</h1><p>Fresh jobs in developed countries, collected from trusted job websites. Apply on the original site.</p><div class='chips'>"
    idx+="".join(f'<a href="/jobs/{slugify(c)}/">{esc(c)} ({cc[c]:,})</a>' for c in countries)+"</div>"
    pages["jobs/index.html"]=page_shell("Jobs by Country | Plutopress Jobs","Browse fresh jobs by country in Malta, Europe, UK, USA, Canada, Australia and UAE.","/jobs/",idx)
    for c in countries:
        cj=[j for j in jobs if j["country"]==c]
        cats=[cat for cat in CATEGORIES if any(cat in j["categories"] for j in cj)]
        body=f"<h1>Jobs in {esc(c)}</h1><p>{len(cj):,} fresh jobs in {esc(c)} — all kinds of jobs, updated twice daily. Tap Apply to go to the original job website.</p>"
        body+="<div class='chips'>"+"".join(f'<a href="/jobs/{slugify(c)}/{slugify(cat)}/">{esc(cat)} jobs</a>' for cat in cats)+"</div>"
        if c in PORTALS:
            body+=f"<h2>{esc(c)} job portals</h2><div class='chips'>"+"".join(f'<a href="{u}" target="_blank" rel="noopener">{esc(t)} ↗</a>' for t,u,tag in PORTALS[c])+"</div>"
        body+="<h2>Latest jobs</h2><div class='grid'>"+"".join(card(j,now) for j in cj[:60])+"</div>"
        body+=f'<p><a href="/?country={urllib.parse.quote(c.lower())}#jobs">See all {len(cj):,} jobs in {esc(c)} with filters →</a></p>'
        rel=f"jobs/{slugify(c)}/index.html"
        pages[rel]=page_shell(f"Jobs in {c} — {len(cj):,} vacancies | Plutopress",f"Find {len(cj):,} fresh jobs in {c}: hospitality, healthcare, IT, construction, driving and more. Apply on the original website.",f"/jobs/{slugify(c)}/",body,noindex=not cj)
        if cj: sitemap_rels.add(rel)
        for cat in CATEGORIES:
            kj=[j for j in cj if cat in j["categories"]]
            if kj:
                b=f"<h1>{esc(cat)} Jobs in {esc(c)}</h1><p>{len(kj):,} {esc(cat.lower())} jobs in {esc(c)}, updated twice daily. Apply safely on the original website.</p>"
                b+="<div class='grid'>"+"".join(card(j,now) for j in kj[:60])+"</div>"
            else:
                b=f"<h1>{esc(cat)} Jobs in {esc(c)}</h1><p>No {esc(cat.lower())} jobs in {esc(c)} right now. New jobs are added twice daily — check again soon, or browse all jobs in {esc(c)} below.</p>"
                if c in PORTALS:
                    b+=f"<h2>{esc(c)} job portals</h2><div class='chips'>"+"".join(f'<a href="{u}" target="_blank" rel="noopener">{esc(t)} ↗</a>' for t,u,tag in PORTALS[c])+"</div>"
            b+=f'<p><a href="/?country={urllib.parse.quote(c.lower())}&category={urllib.parse.quote(cat)}#jobs">Filter all {esc(cat)} jobs in {esc(c)} →</a> · <a href="/jobs/{slugify(c)}/">All jobs in {esc(c)}</a></p>'
            rel=f"jobs/{slugify(c)}/{slugify(cat)}/index.html"
            pages[rel]=page_shell(f"{cat} Jobs in {c} — {len(kj):,} vacancies | Plutopress",f"Browse {len(kj):,} {cat.lower()} jobs in {c}. Fresh listings from trusted job websites, apply on the original site.",f"/jobs/{slugify(c)}/{slugify(cat)}/",b,noindex=len(kj)<3)
            if len(kj)>=3: sitemap_rels.add(rel)
    return pages,sitemap_rels
def trust_pages(jobs,now):
    total=f"{len(jobs):,}"
    alert_form="""<h1>🔔 Free Job Alerts</h1><p>Tell us the job you want. This form opens your email app with everything filled in — press Send and we add you manually. No account, no password. You can stop any time by replying STOP.</p>
<form id="alertForm"><input name="website" type="text" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px;width:1px;height:1px;opacity:0"><label>Your email</label><input name="email" type="email" required maxlength="120" autocomplete="email" inputmode="email" placeholder="you@email.com">
<label>Job keyword</label><input name="keyword" required maxlength="80" placeholder="Chef, Nurse, Driver…">
<label>Country</label><input name="country" placeholder="Malta, Germany, UK…">
<label>Category</label><input name="category" placeholder="Hospitality, Healthcare…">
<label>How often?</label><select name="frequency"><option>Daily</option><option>Twice a week</option><option>Weekly</option></select>
<button type="submit">📩 Send Job Alert Request</button></form>
<script>document.getElementById('alertForm').onsubmit=e=>{e.preventDefault();const f=new FormData(e.target);if(f.get('website'))return;const body=[...f.entries()].filter(([k])=>k!=='website').map(([k,v])=>k+': '+String(v).trim()).join('\\n');location.href='mailto:hello@plutopress.news?subject='+encodeURIComponent(('Job alert: '+f.get('keyword')+' in '+f.get('country')).replace(/[\r\n]+/g,' '))+'&body='+encodeURIComponent(body);};</script>"""
    employer_form="""<h1>📩 Post a Job on Plutopress</h1><p>Employers: fill this in, it opens your email app ready to send. We check every job before publishing. Never charge job seekers.</p>
<form id="empForm"><input name="website" type="text" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px;width:1px;height:1px;opacity:0"><label>Company name</label><input name="company" required maxlength="120" autocomplete="organization"><label>Job title</label><input name="title" required maxlength="140">
<label>Country &amp; city</label><input name="location" required placeholder="Valletta, Malta"><label>Job type</label><select name="type"><option>Full-time</option><option>Part-time</option><option>Remote</option><option>Contract</option></select>
<label>Salary (optional)</label><input name="salary" placeholder="€1,800/month"><label>Link to apply</label><input name="link" type="url" placeholder="https://…">
<label>Job description</label><textarea name="description" rows="6" required minlength="30" maxlength="4000"></textarea><label>Your contact email</label><input name="email" type="email" required maxlength="120" autocomplete="email" inputmode="email">
<button type="submit">📩 Send Job by Email</button></form>
<script>document.getElementById('empForm').onsubmit=e=>{e.preventDefault();const f=new FormData(e.target);if(f.get('website'))return;const body=[...f.entries()].filter(([k])=>k!=='website').map(([k,v])=>k+': '+String(v).trim()).join('\\n');location.href='mailto:hello@plutopress.news?subject='+encodeURIComponent(('Post a job: '+f.get('title')+' — '+f.get('company')).replace(/[\r\n]+/g,' '))+'&body='+encodeURIComponent(body);};</script>"""
    return {
 "about/index.html":page_shell("About Plutopress Jobs","Plutopress collects fresh jobs from trusted job websites in developed countries.","/about/",f"<h1>About Plutopress Jobs</h1><p>Plutopress Jobs collects {total} fresh job listings from trusted job websites, official job services and company boards in Malta, Europe, the UK, USA, Canada, Australia, UAE and other developed countries.</p><p>We show a short summary here and send you to the original website to apply. Plutopress is not the employer and never charges job seekers.</p><p>Jobs refresh twice daily, at 07:00 and 19:00 Malta time.</p>"),
 "contact/index.html":page_shell("Contact Plutopress Jobs","Contact Plutopress Jobs by email.","/contact/",'<h1>Contact</h1><p>Email: <a href="mailto:hello@plutopress.news">hello@plutopress.news</a></p><p>Employers: <a href="/employers/">post a job</a>. Job seekers: <a href="/alerts/">free job alerts</a>.</p>'),
 "privacy/index.html":page_shell("Privacy Policy | Plutopress Jobs","How Plutopress Jobs handles your data.","/privacy/","<h1>Privacy Policy</h1><p>Plutopress Jobs does not require an account. Saved jobs and alert preferences are stored only in your own browser (localStorage).</p><p>If you email us for job alerts or to post a job, we use your email only for that purpose. You can ask us to delete it any time.</p><p>When you tap Apply, you leave Plutopress and the original job website's privacy policy applies. Job listings link to third-party websites we do not control.</p><p>Questions: <a href='mailto:hello@plutopress.news'>hello@plutopress.news</a></p>"),
 "terms/index.html":page_shell("Terms | Plutopress Jobs","Terms of use for Plutopress Jobs.","/terms/","<h1>Terms of Use</h1><p>Plutopress is a job aggregator. Listings come from third-party job websites; we do not guarantee a job is still open, and the employer makes all hiring decisions.</p><p>Always apply on the original website. Never pay anyone to apply for a job, and never send money, bank details or copies of ID to an unverified 'employer'.</p><p>Employers must post real jobs with honest pay and location. We may remove listings that break these rules.</p>"),
 "report/index.html":page_shell("Report a Job / Scam Warning | Plutopress","Report a suspicious job listing.","/report/",'<h1>🚨 Report a Job / Scam Warning</h1><p><b>Real employers never ask you to pay to apply.</b> Warning signs: payment for training/visa/uniform before starting, salary too good to be true, contact only on WhatsApp/Telegram, asking for bank login or gift cards.</p><p>Report a suspicious listing: <a href="mailto:hello@plutopress.news?subject=Report%20a%20job">hello@plutopress.news</a> — include the job title and link.</p>'),
 "alerts/index.html":page_shell("Free Job Alerts | Plutopress Jobs","Get new jobs by email: chef, nurse, driver and more in Malta and developed countries.","/alerts/",alert_form),
 "employers/index.html":page_shell("Post a Job | Plutopress Jobs","Post your vacancy on Plutopress Jobs and reach job seekers in Malta, Europe and beyond.","/employers/",employer_form),
    }

def render(jobs,now,report):
    by={c:[j for j in jobs if c in j["categories"]] for c in CATEGORIES}
    cc=Counter((j["country"],j["flag"]) for j in jobs)
    companies=len({j["company"].lower() for j in jobs})
    # All countries equal: alphabetical, no country first or special.
    _all={name:(flag,cnt) for (name,flag),cnt in cc.items()}
    for _n,_f,_k in COUNTRIES:
        if (_n in SCHENGEN or _n=="Ireland") and _n not in _all: _all[_n]=(_f,0)
    ordered=[("All","🌍",len(jobs))]+[(n,_all[n][0],_all[n][1]) for n in sorted(_all)]
    flags="".join(f'<button class="flag-btn{" active" if n=="All" else ""}" data-country="{esc(n.lower())}"><span class="flag">{f}</span>{esc(n)} <small>{cnt:,}</small></button>' for n,f,cnt in ordered)
    country_cards="".join(f'<button class="country-card" data-country="{esc(n.lower())}"><span class="bigflag">{f}</span><b>{esc(n)}</b><small>{cnt:,} jobs</small></button>' for n,f,cnt in ordered[1:])
    flagmap={n:f for n,f,_ in COUNTRIES}; flagmap["Remote"]="🏠"
    countmap={n:cnt for (n,f),cnt in cc.items()}
    portal_order=sorted(PORTALS.items(),key=lambda kv:kv[0])
    def portal_btn(t,u,tag):
        initial=esc(t[0].upper())
        return f'<a class="portal-btn" href="{u}" target="_blank" rel="noopener"><span class="portal-logo">{initial}</span><span class="portal-name">{esc(t)}</span><small>{esc(tag)}</small><span class="portal-arrow">↗</span></a>'
    portal_cards="".join(
        f'<div class="portal-card"><div class="portal-head"><span class="bigflag">{flagmap.get(name,"🌍")}</span><div><b>{esc(name)}</b><small>{countmap.get(name,0):,} jobs on Plutopress · {len(links)} portals</small></div></div><div class="portal-btns">'
        +"".join(portal_btn(t,u,tag) for t,u,tag in links)+"</div></div>"
        for name,links in portal_order)
    top_portals=[("🇦🇺 Australia","SEEK","https://www.seek.com.au"),("🇨🇦 Canada","Job Bank","https://www.jobbank.gc.ca"),("🇫🇷 France","France Travail","https://www.francetravail.fr"),("🇩🇪 Germany","StepStone","https://www.stepstone.de"),("🇮🇹 Italy","Indeed IT","https://it.indeed.com"),("🇲🇹 Malta","Alfred Jobs","https://alfred.com.mt"),("🇳🇱 Netherlands","Nationale Vacaturebank","https://www.nationalevacaturebank.nl"),("🏠 Remote","Remote OK","https://remoteok.com"),("🇪🇸 Spain","InfoJobs","https://www.infojobs.net"),("🇦🇪 UAE","Bayt","https://www.bayt.com/en/uae/jobs/"),("🇬🇧 UK","Reed","https://www.reed.co.uk"),("🇺🇸 USA","Indeed","https://www.indeed.com")]
    top_portal_strip="".join(f'<a class="top-portal" href="{u}" target="_blank" rel="noopener"><span>{c}</span><b>{esc(t)} ↗</b></a>' for c,t,u in top_portals)
    footer_portals="".join(f'<div class="footer-portal"><b>{flagmap.get(name,"🌍")} {esc(name)}</b>'+"".join(f'<a href="{u}" target="_blank" rel="noopener">{esc(t)}</a>' for t,u,tag in links[:5])+"</div>" for name,links in portal_order[:12])
    country_opts='<option value="all">🌍 All countries</option>'+"".join(f'<option value="{esc(n.lower())}">{f} {esc(n)} ({cnt:,})</option>' for n,f,cnt in ordered[1:])
    cat_opts='<option value="All">All categories</option>'+"".join(f'<option value="{c}">{ICONS[c]} {c} ({len(by[c]):,})</option>' for c in CATEGORIES)
    cat_cards="".join(f'<button class="cat-card" data-filter="{c}"><span class="cat-icon">{ICONS[c]}</span><b>{c}</b><small>{len(by[c]):,} jobs</small></button>' for c in CATEGORIES)
    nav='<button class="nav-btn active" data-filter="All">All Jobs <small>'+f"{len(jobs):,}"+'</small></button>'+"".join(f'<button class="nav-btn" data-filter="{c}">{ICONS[c]} {c} <small>{len(by[c]):,}</small></button>' for c in CATEGORIES)
    ticker=" &nbsp;•&nbsp; ".join(esc(j["flag"]+" "+j["title"]+" — "+j["company"]) for j in jobs[:12])
    _dev_cur=("USD","EUR","GBP","CAD","AUD","NZD","CHF","JPY","SGD","AED","QAR","SAR","KRW","PLN","SEK","NOK","DKK","$","€","£")
    _bad_loc=("nigeria","pakistan","india","bangladesh","philippines","kenya","ghana","egypt","indonesia","vietnam","brazil","mexico","colombia","argentina","south africa","sri lanka","nepal","latin america","africa","south america","central america")
    feat_pool=[j for j in jobs if 100000<=j.get("salarynum",0)<=5000000 and "weekly" not in str(j["salary"]).lower() and "per week" not in str(j["salary"]).lower() and any(c in str(j["salary"]).upper() for c in _dev_cur) and not any(c in str(j["location"]).lower() for c in _bad_loc)]
    feat_pool.sort(key=lambda j:(j["published"] or datetime.min.replace(tzinfo=timezone.utc)),reverse=True)
    featured=[]; _seen=set(); _per={}
    for _cap in (3,12):
        for j in feat_pool:
            k=(j["title"].lower(),j["company"].lower())
            if k in _seen or _per.get(j["country"],0)>=_cap: continue
            _seen.add(k); _per[j["country"]]=_per.get(j["country"],0)+1; featured.append(j)
            if len(featured)>=12: break
        if len(featured)>=12: break
    feat_cards="".join(card(j,now,True) for j in featured)
    cards="<p style=\"text-align:center;color:#6e6e6e;padding:30px\">Loading jobs…</p>"
    updated=now.strftime("%d %b %Y, %H:%M UTC")
    sources=", ".join(sorted({j["source"] for j in jobs}))
    real_companies=[c for c in Counter(j["company"] for j in jobs).most_common(200) if not any(w in c[0].lower() for w in ["via ","client","employer","company"])][:12]
    company_cards="".join(f'<button class="cat-card company-card" data-q="{esc(c.lower())}"><span class="cat-icon">🏢</span><b>{esc(c)}</b><small>{n:,} jobs</small></button>' for c,n in real_companies)
    salary_count=sum(1 for j in jobs if j["salary"]); visa_count=sum(1 for j in jobs if j.get("visa"))
    seo_links="".join(f'<a class="pop" style="text-decoration:none;display:inline-block" href="/jobs/{slugify(n)}/">{f} Jobs in {esc(n)}</a>' for n,f,cnt in ordered[1:13])
    popular=["Nurse","Driver","Chef","Software Developer","Cleaner","Warehouse","Teacher","Remote","Hotel","Electrician"]
    pop="".join(f'<button class="pop" data-q="{p.lower()}">{p}</button>' for p in popular)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Plutopress Jobs — Jobs in All Countries</title>
<meta name="description" content="Plutopress Jobs collects fresh jobs of all kinds from trusted job websites across Europe, UK, USA, Canada, Australia, UAE and more. Search by job, country or category, apply on the original site.">
<meta name="google-site-verification" content="azxVlAcE1YLsauAmTrZ9kQ83brLTqV8YNse1S4FwAG8" />
<link rel="canonical" href="https://plutopress.news/"><meta property="og:title" content="Plutopress Jobs — Jobs in All Countries"><meta property="og:description" content="Fresh jobs across Europe, UK, USA, Canada, Australia, UAE and more. Apply on the original website."><meta property="og:type" content="website"><meta property="og:url" content="https://plutopress.news/"><meta property="og:image" content="https://images.unsplash.com/photo-1521791136064-7986c2920216?w=1200&h=630&q=85&auto=format&fit=crop"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="https://images.unsplash.com/photo-1521791136064-7986c2920216?w=1200&h=630&q=85&auto=format&fit=crop">
<!-- Bing placeholder: after the Bing Webmaster Tools account is created, add the msvalidate.01 meta tag with the code Bing gives, here in the head -->
<!-- checklist-2026-12-15 -->
<!-- analytics placeholder: add GoatCounter script here after account is created; no visitor name/password/photo -->
<link rel="icon" href="/icon.svg"><link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#c40000">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"WebSite","name":"Plutopress Jobs","url":"https://plutopress.news/","potentialAction":{{"@type":"SearchAction","target":"https://plutopress.news/?q={{search_term_string}}","query-input":"required name=search_term_string"}}}}</script>
<style>
*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#fff;color:#17202a}}
header{{background:#fff;border-bottom:1px solid #eee}}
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
.sec-head h2{{font-family:Georgia,serif;font-size:clamp(1.6rem,4vw,2.2rem);margin:0}}.sec-head span{{color:#6e6e6e;font-weight:700;text-align:right}}
.cat-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}}
.cat-card,.country-card{{border:1px solid #eee;background:#fff;border-radius:20px;padding:18px 12px;cursor:pointer;font:inherit;text-align:center;transition:.25s;box-shadow:0 8px 24px rgba(0,0,0,.04)}}
.cat-card:hover,.country-card:hover{{transform:translateY(-4px);border-color:#ffb3b3;box-shadow:0 16px 36px rgba(196,0,0,.12)}}
.cat-icon{{font-size:2rem;display:block;margin-bottom:8px}}.cat-card b,.country-card b{{display:block}}.cat-card small,.country-card small{{color:#6e6e6e;font-weight:700}}
.country-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:12px}}
.bigflag{{font-size:2.2rem;display:block;margin-bottom:6px}}
.feat-row{{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(260px,300px);gap:14px;overflow-x:auto;padding:4px 2px 14px;-webkit-overflow-scrolling:touch;align-items:start;scroll-snap-type:x mandatory}}.feat-row .card{{scroll-snap-align:start}}
.flags{{background:#fffaf5;border-top:1px solid #f0e2d0;border-bottom:1px solid #f0e2d0;margin-top:26px}}
.flags-in{{max-width:1180px;margin:auto;padding:10px 16px;display:flex;gap:8px;overflow-x:auto;-webkit-overflow-scrolling:touch}}
.flag-btn{{border:1px solid #ead9c2;background:#fff;border-radius:999px;padding:8px 13px;font-weight:800;cursor:pointer;white-space:nowrap;font-size:.92rem;font-family:inherit}}
.flag-btn .flag{{font-size:1.15rem;margin-right:5px}}.flag-btn.active{{background:#17202a;color:#fff;border-color:#17202a}}.flag-btn small{{opacity:.7}}
nav.cats{{background:#fff;border-bottom:1px solid #eee}}
.nav-in{{max-width:1180px;margin:auto;padding:8px 14px;display:flex;gap:7px;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none}}.nav-in::-webkit-scrollbar{{display:none}}
.nav-btn{{border:1px solid #e5e5e5;background:#fff;border-radius:999px;padding:7px 13px;font-weight:800;font-size:.9rem;cursor:pointer;white-space:nowrap;font-family:inherit}}
.nav-btn.active{{background:#c40000;color:#fff;border-color:#c40000}}.nav-btn small{{opacity:.75}}
.filters{{max-width:1180px;margin:auto;padding:16px 20px 0;display:flex;gap:8px;flex-wrap:wrap;align-items:center}}
.filters select{{border:1px solid #e5e5e5;background:#fff;border-radius:999px;padding:10px 14px;font:inherit;font-weight:800;cursor:pointer}}
.filters label{{font-weight:800;color:#556}}
main{{max-width:1180px;margin:auto;padding:18px 20px 50px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;align-items:start}}
.card{{background:#fff;border:1px solid #ececec;border-radius:20px;padding:16px;box-shadow:0 10px 30px rgba(0,0,0,.06);display:flex;flex-direction:column;gap:6px;transition:.25s;opacity:0;transform:translateY(16px);height:auto}}
.card.in{{opacity:1;transform:none}}.card:hover{{transform:translateY(-4px);box-shadow:0 20px 44px rgba(0,0,0,.11)}}
.card-top{{display:flex;justify-content:space-between;align-items:center;gap:8px}}.logo{{width:48px;height:48px;border-radius:14px;background:#fff5f5;display:grid;place-items:center;overflow:hidden;font-weight:900;color:#c40000;font-size:1.3rem;flex:none}}
.logo img{{width:100%;height:100%;object-fit:contain}}.badge{{background:#17202a;color:#fff;padding:5px 10px;border-radius:999px;font-size:.72rem;font-weight:800}}
.save{{border:1px solid #f0dede;background:#fff;width:38px;height:38px;border-radius:50%;font-size:1.15rem;cursor:pointer;color:#c40000;flex:none}}
.save.saved{{background:#c40000;color:#fff}}
.card h3{{margin:2px 0 0;font-size:1.08rem;line-height:1.25;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}}.company{{margin:0;font-weight:800;color:#c40000}}.meta{{margin:0;color:#667;font-size:.9rem}}
.salary{{font-weight:900;color:#0f6b4f;margin:0}}.summary{{color:#5b6770;line-height:1.45;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin:0}}.summary.expanded{{-webkit-line-clamp:unset;overflow:visible}}.see-more{{align-self:flex-start;border:0;background:none;color:#c40000;font:inherit;font-weight:900;cursor:pointer;padding:0}}
.card-foot{{margin-top:auto;display:flex;justify-content:space-between;gap:10px;align-items:center;border-top:1px solid #f0f0f0;padding-top:14px}}
.card-foot span{{color:#6e6e6e;font-size:.82rem}}.foot-btns{{display:flex;gap:7px}}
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

.portal-strip-wrap{{max-width:1180px;margin:auto;padding:22px 20px 2px}}
.portal-strip-head{{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px}}
.portal-strip-head h2{{font-family:Georgia,serif;margin:0;font-size:clamp(1.4rem,3.5vw,2rem)}}
.portal-strip-head a{{color:#c40000;font-weight:900;text-decoration:none;white-space:nowrap}}
.portal-strip{{display:flex;gap:12px;overflow-x:auto;padding:4px 2px 16px;-webkit-overflow-scrolling:touch;scroll-snap-type:x mandatory}}
.top-portal{{scroll-snap-align:start;flex:0 0 auto;min-width:190px;background:linear-gradient(145deg,#17202a,#263645);color:#fff;text-decoration:none;border-radius:20px;padding:18px;box-shadow:0 16px 36px rgba(23,32,42,.22);transition:.25s}}
.top-portal:hover{{transform:translateY(-5px) scale(1.02);box-shadow:0 24px 48px rgba(196,0,0,.28)}}
.top-portal span{{display:block;color:#ffc7c7;font-weight:800;margin-bottom:8px}}.top-portal b{{font-size:1.12rem}}
.portal-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:16px}}
.portal-card{{border:1px solid #f0dede;background:linear-gradient(180deg,#fff,#fffafa);border-radius:24px;padding:20px;box-shadow:0 12px 32px rgba(0,0,0,.06);transition:.25s}}
.portal-card:hover{{transform:translateY(-4px);border-color:#ffb3b3;box-shadow:0 22px 48px rgba(196,0,0,.14)}}
.portal-head{{display:flex;align-items:center;gap:14px;margin-bottom:14px}}.portal-head .bigflag{{margin:0;font-size:2.6rem}}
.portal-head b{{font-size:1.25rem;display:block}}.portal-head small{{color:#778;font-weight:800}}
.portal-btns{{display:grid;grid-template-columns:1fr 1fr;gap:8px}}
.portal-btn{{display:flex;align-items:center;gap:8px;background:#fff;border:1px solid #eee;border-radius:14px;padding:10px;text-decoration:none;color:#17202a;transition:.2s;min-width:0}}
.portal-btn:hover{{background:#c40000;color:#fff;transform:translateY(-2px);border-color:#c40000}}
.portal-logo{{width:32px;height:32px;flex:none;border-radius:10px;background:#fff0f0;color:#c40000;display:grid;place-items:center;font-weight:900}}
.portal-btn:hover .portal-logo{{background:#fff}}
.portal-name{{font-weight:900;font-size:.88rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.portal-btn small{{display:none}}.portal-arrow{{margin-left:auto;font-weight:900;color:#c40000}}.portal-btn:hover .portal-arrow{{color:#fff}}
.portal-links{{display:none;flex-wrap:wrap;gap:9px;align-items:center;background:linear-gradient(135deg,#fff5f5,#fffaf0);border:1px solid #f0dede;border-radius:20px;padding:16px;margin:0 0 18px;box-shadow:0 12px 30px rgba(196,0,0,.08)}}
.portal-links.show{{display:flex}}.portal-links .pl-title{{font-weight:900;font-size:1.05rem;margin-right:4px}}
.portal-links a{{background:#17202a;color:#fff;text-decoration:none;font-weight:900;padding:10px 14px;border-radius:999px;transition:.2s}}
.portal-links a:hover{{background:#c40000;transform:translateY(-2px)}}
.footer-portals{{max-width:1080px;margin:26px auto 8px;display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:18px;text-align:left}}
.footer-portal b{{color:#fff;display:block;margin-bottom:8px}}.footer-portal a{{display:block;margin:5px 0;color:#ffb3b3}}
@media(max-width:760px){{.portal-grid{{display:flex;overflow-x:auto;padding:4px 2px 18px;-webkit-overflow-scrolling:touch;scroll-snap-type:x mandatory}}.portal-card{{flex:0 0 86%;scroll-snap-align:start}}.portal-btns{{grid-template-columns:1fr 1fr}}}}
@media(max-width:760px){{.topnav a:not(.post-btn){{display:none}}.hero-search{{grid-template-columns:1fr}}.grid{{grid-template-columns:1fr}}
.bar{{padding:7px 12px;gap:8px}}.globe{{width:34px;height:34px;font-size:18px}}.logo-main{{font-size:1.12rem;gap:8px}}
.topnav{{gap:2px}}.topnav button{{padding:7px 8px;font-size:.92rem;white-space:nowrap}}.post-btn{{padding:8px 13px!important;white-space:nowrap;font-size:.92rem}}
.filter-bar{{display:flex;align-items:center;gap:10px;max-width:1180px;margin:auto;padding:10px 16px 2px}}
#filterToggle{{border:1px solid #f0dede;background:#fff5f5;color:#17202a;border-radius:999px;padding:9px 16px;font:inherit;font-weight:900;cursor:pointer}}
#filterToggle[aria-expanded="true"]{{background:#c40000;color:#fff;border-color:#c40000}}
#activeFilterText{{color:#778;font-weight:700;font-size:.88rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.filters{{display:none;padding:12px 16px 6px}}
.filters.open{{display:grid;grid-template-columns:1fr 1fr;gap:8px;max-height:55vh;overflow-y:auto;-webkit-overflow-scrolling:touch}}
.filters label{{grid-column:1/-1}}
.filters select,.filters input{{width:100%;min-width:0;padding:10px 12px;font-size:.92rem}}
#cityInput{{width:100%!important}}
#filterDone{{display:block;grid-column:1/-1;border:0;background:#17202a;color:#fff;border-radius:999px;padding:12px;font:inherit;font-weight:900;cursor:pointer}}
main{{padding-top:10px}}#jobs{{scroll-margin-top:8px}}.feat-row{{grid-auto-columns:min(84vw,320px)}}section.block{{padding:24px 16px 4px}}.sec-head h2{{font-size:1.45rem}}}}

:focus-visible{{outline:3px solid #c40000;outline-offset:2px}}
.skip{{position:absolute;left:-999px}}.skip:focus{{left:12px;top:12px;background:#fff;padding:10px;z-index:99}}
.filter-bar{{display:none}}
.filters{{padding-bottom:4px}}
#filterDone{{display:none}}
.filters input{{border:1px solid #e5e5e5;border-radius:999px;padding:10px 14px;font:inherit;font-weight:700}}
.similar{{margin-top:18px;border-top:1px solid #eee;padding-top:12px}}.similar button{{display:block;width:100%;text-align:left;border:1px solid #f0dede;background:#fffafa;border-radius:14px;padding:11px 13px;margin:7px 0;font:inherit;font-weight:800;cursor:pointer}}
.alert-cta{{background:linear-gradient(135deg,#17202a,#263645);color:#fff;border-radius:28px;padding:34px 26px;text-align:center}}
.alert-cta a{{display:inline-block;background:#c40000;color:#fff;font-weight:900;text-decoration:none;padding:14px 26px;border-radius:999px;margin:6px}}
#toTop{{position:fixed;right:16px;bottom:18px;z-index:40;width:46px;height:46px;border:0;border-radius:50%;background:#c40000;color:#fff;font-size:1.25rem;font-weight:900;cursor:pointer;box-shadow:0 12px 28px rgba(196,0,0,.35);opacity:0;pointer-events:none;transform:translateY(12px);transition:.25s}}
#toTop.show{{opacity:1;pointer-events:auto;transform:none}}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important;transition:none!important;scroll-behavior:auto!important}}.ticker div{{animation:none!important}}}}

/* Professional polish */
:root{{--ink:#141b23;--muted:#5d6a76;--line:#e8e2dc;--red:#c40000;--red-dark:#980000;--cream:#fffaf6;--shadow:0 14px 36px rgba(20,27,35,.08)}}
body{{color:var(--ink);-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}}
header{{border-bottom:1px solid var(--line);box-shadow:0 1px 0 rgba(255,255,255,.9)}}
.bar{{padding:14px 20px}}
.logo-main{{letter-spacing:-.02em}}.logo-main small{{display:block;font-family:Inter,system-ui,sans-serif;font-size:.62rem;letter-spacing:.22em;color:var(--muted);font-weight:900}}
.topnav a,.topnav button{{font-size:.94rem;letter-spacing:.01em}}
.post-btn{{box-shadow:0 10px 24px rgba(196,0,0,.24)}}
.hero{{padding:58px 20px 34px;background:radial-gradient(720px 300px at 50% -60px,rgba(196,0,0,.10),transparent 70%),linear-gradient(180deg,#fff7f2,#fff 82%)}}
.eyebrow{{display:inline-flex;gap:8px;align-items:center;border:1px solid #f2d8d8;background:#fff;color:var(--red-dark);border-radius:999px;padding:7px 13px;font-size:.78rem;font-weight:900;letter-spacing:.14em;text-transform:uppercase;box-shadow:0 8px 22px rgba(196,0,0,.08);margin-bottom:18px}}
.hero h1{{letter-spacing:-.035em;font-weight:800}}
.hero p{{line-height:1.65}}
.hero-search{{border-color:#eadfd8;box-shadow:0 24px 60px rgba(20,27,35,.13);border-radius:24px}}
.hero-search button{{background:linear-gradient(180deg,#d90000,#b00000);box-shadow:0 12px 26px rgba(196,0,0,.28)}}
.trust-strip{{max-width:980px;margin:22px auto 0;display:grid;grid-template-columns:repeat(4,1fr);gap:10px}}
.trust-item{{background:rgba(255,255,255,.88);border:1px solid var(--line);border-radius:16px;padding:12px 10px;font-size:.86rem;font-weight:800;color:#33404c}}
.trust-item span{{display:block;font-size:1.05rem;margin-bottom:3px}}
.stats{{margin-top:16px}}.stat{{border-color:var(--line);box-shadow:var(--shadow);min-width:132px}}
.stat b{{letter-spacing:-.03em}}
.ticker{{font-size:.9rem;letter-spacing:.01em}}
section.block{{padding-top:42px}}
.sec-head{{border-bottom:1px solid var(--line);padding-bottom:14px;margin-bottom:22px;position:relative}}
.sec-head:after{{content:"";position:absolute;left:0;bottom:-1px;width:74px;height:3px;background:var(--red);border-radius:99px}}
.sec-head h2{{letter-spacing:-.025em}}
.sec-head span{{font-size:.92rem}}
.cat-card,.country-card,.portal-card{{border-color:var(--line);box-shadow:0 10px 28px rgba(20,27,35,.055)}}
.cat-card,.country-card{{padding:20px 12px;border-radius:18px}}
.card{{border-color:var(--line);border-radius:18px;padding:18px;box-shadow:0 10px 30px rgba(20,27,35,.06)}}
.card:hover{{border-color:#e5c9c9;box-shadow:0 22px 48px rgba(20,27,35,.11)}}
.card h3{{letter-spacing:-.015em;font-size:1.1rem}}
.company{{font-size:.96rem}}
.meta{{line-height:1.45}}
.badge{{letter-spacing:.02em}}
.salary{{display:inline-flex;align-self:flex-start;background:#eaf7f0;border:1px solid #cfe9da;border-radius:999px;padding:4px 10px;font-size:.88rem}}
.card-foot a{{background:linear-gradient(180deg,#d90000,#b00000);padding:11px 16px;box-shadow:0 8px 20px rgba(196,0,0,.22)}}
.details{{padding:11px 15px}}
.flag-btn,.nav-btn{{box-shadow:0 4px 14px rgba(20,27,35,.04)}}
.filters select,.filters input{{border-color:var(--line);background:#fff}}
.cta-in,.alert-cta{{border-radius:24px;box-shadow:0 24px 54px rgba(20,27,35,.16)}}
footer{{background:#10161d;padding:52px 20px 38px;line-height:1.65}}
footer p{{max-width:920px;margin:10px auto}}
.footer-trust{{max-width:920px;margin:20px auto;display:grid;grid-template-columns:repeat(3,1fr);gap:12px;text-align:left}}
.footer-trust div{{border:1px solid rgba(255,255,255,.13);border-radius:16px;padding:16px;background:rgba(255,255,255,.04)}}
.footer-trust b{{display:block;margin-bottom:5px}}
@media(max-width:760px){{
 .hero{{padding:38px 16px 26px}}.hero h1{{font-size:2.65rem}}.hero p{{font-size:1rem}}
 .trust-strip{{grid-template-columns:1fr 1fr}}.stat{{min-width:calc(50% - 8px);flex:1}}
 section.block{{padding:30px 16px 4px}}.card{{padding:16px;border-radius:16px}}
 .cat-grid{{grid-template-columns:repeat(2,1fr)}}.country-grid{{grid-template-columns:repeat(2,1fr)}}
 .footer-trust{{grid-template-columns:1fr}}
 .bar{{padding:9px 12px}}.logo-main small{{display:none}}
}}

/* 2026-12-28 redesign: bigger space, no headlines, all countries equal, smooth professional */
.sr-only{{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}}
body{{background:#fff;color:#111}}
header{{border-bottom:1px solid #f0f0f0;box-shadow:none}}
.bar{{max-width:1120px;padding:16px 24px}}
.logo-main{{font-family:Inter,system-ui,sans-serif;font-size:1.05rem;font-weight:900;letter-spacing:.01em}}
.globe{{width:32px;height:32px;font-size:16px;background:#c40000;box-shadow:none}}
.topnav a,.topnav button{{font-weight:700;color:#333;border-radius:999px;padding:9px 13px;transition:background .3s ease,color .3s ease}}
.post-btn{{box-shadow:none}}
.hero{{background:#fff;max-width:1120px;padding:104px 24px 72px;text-align:center;animation:rise .7s cubic-bezier(.22,1,.36,1) both}}
.hero-search{{max-width:880px;margin:0 auto;padding:10px;gap:10px;border:1px solid #eee;border-radius:26px;box-shadow:0 24px 60px rgba(0,0,0,.08)}}
.hero-search input,.hero-search select{{background:#fafafa;border-radius:18px;padding:19px 18px;font-size:1.02rem;transition:background .3s ease,box-shadow .3s ease}}
.hero-search input:focus,.hero-search select:focus{{outline:none;background:#fff;box-shadow:inset 0 0 0 2px #111}}
.hero-search button{{background:#c40000;border-radius:18px;padding:19px 34px;font-weight:800;transition:transform .25s ease,background .25s ease}}
.hero-search button:hover{{background:#a80000;transform:translateY(-1px)}}
.hero-search button:active{{transform:scale(.98)}}
.popular{{margin-top:26px;color:#999;font-size:.92rem}}
.pop{{border:1px solid #eee;color:#444;padding:8px 15px;transition:all .3s ease}}
.pop:hover{{background:#111;border-color:#111;color:#fff}}
.quiet-line{{margin:34px auto 0;color:#999;font-weight:600;font-size:.95rem}}
section.block,.portal-strip-wrap{{max-width:1120px;padding:64px 24px 8px}}
.sec-head{{border-bottom:1px solid #f0f0f0;padding-bottom:16px;margin-bottom:28px}}
.sec-head:after{{display:none}}
.sec-head h2,.portal-strip-head h2{{font-family:Inter,system-ui,sans-serif;font-size:.82rem;font-weight:900;letter-spacing:.18em;text-transform:uppercase;color:#111}}
.sec-head span{{color:#999;font-size:.9rem;font-weight:600}}
.cat-grid{{gap:16px}}.country-grid{{gap:16px}}
.cat-card,.country-card{{background:#fff;border:1px solid #f2f2f2;border-radius:22px;padding:30px 14px;box-shadow:0 6px 24px rgba(0,0,0,.03);transition:transform .35s cubic-bezier(.22,1,.36,1),box-shadow .35s ease}}
.cat-card:hover,.country-card:hover{{transform:translateY(-3px);border-color:#eee;box-shadow:0 18px 40px rgba(0,0,0,.07)}}
.cat-icon{{font-size:1.7rem}}.bigflag{{font-size:2rem}}
.flags{{background:#fff;border-top:1px solid #f0f0f0;border-bottom:1px solid #f0f0f0;margin-top:64px}}
.flags-in{{max-width:1120px;padding:16px 24px;gap:10px;scroll-behavior:smooth;scrollbar-width:none}}
.flags-in::-webkit-scrollbar{{display:none}}
.flag-btn{{border:1px solid #eee;background:#fff;padding:10px 16px;font-weight:700;box-shadow:none;transition:all .3s ease}}
.flag-btn:hover{{border-color:#111}}
.flag-btn.active{{background:#111;border-color:#111}}
nav.cats{{border-bottom:1px solid #f0f0f0}}
.nav-in{{max-width:1120px;padding:14px 24px;scroll-behavior:smooth}}
.nav-btn{{border:1px solid #eee;font-weight:700;padding:9px 15px;box-shadow:none;transition:all .3s ease}}
.nav-btn.active{{background:#c40000;border-color:#c40000}}
.filters{{max-width:1120px;padding:22px 24px 0}}
.filters select,.filters input{{border:1px solid #eee;font-weight:600}}
main{{max-width:1120px;padding:28px 24px 72px}}
.grid{{gap:22px}}
.card{{background:#fff;border:1px solid #f2f2f2;border-radius:22px;padding:26px;gap:9px;box-shadow:0 6px 24px rgba(0,0,0,.03);transition:opacity .5s ease,transform .35s cubic-bezier(.22,1,.36,1),box-shadow .35s ease}}
.card:hover{{transform:translateY(-3px);border-color:#eee;box-shadow:0 20px 44px rgba(0,0,0,.08)}}
.card:active{{transform:scale(.995)}}
.logo{{background:#fafafa;border-radius:16px}}
.badge{{background:#f5f5f5;color:#555}}
.save{{border:1px solid #eee;color:#c40000;transition:all .25s ease}}
.company{{color:#111;font-weight:700}}
.meta{{color:#888}}
.salary{{background:none;border:0;padding:0;color:#c40000;font-size:1.05rem;font-weight:900}}
.summary{{color:#666}}
.card-foot{{border-top:1px solid #f5f5f5;padding-top:18px}}
.details{{border:1px solid #eee;font-weight:700;transition:all .25s ease}}
.card-foot a{{background:#c40000;box-shadow:none;font-weight:800;transition:background .25s ease,transform .25s ease}}
.card-foot a:hover{{background:#a80000}}
.feat-row{{gap:18px;padding-bottom:20px;scroll-behavior:smooth}}
.portal-strip{{gap:16px;padding-bottom:20px;scroll-behavior:smooth}}
.top-portal{{background:#fff;color:#111;border:1px solid #f2f2f2;box-shadow:0 6px 24px rgba(0,0,0,.03);border-radius:22px;padding:24px;transition:transform .35s cubic-bezier(.22,1,.36,1),box-shadow .35s ease}}
.top-portal:hover{{transform:translateY(-3px);box-shadow:0 18px 40px rgba(0,0,0,.07)}}
.top-portal span{{color:#999}}
.portal-grid{{gap:18px}}
.portal-card{{background:#fff;border:1px solid #f2f2f2;border-radius:22px;padding:26px;box-shadow:0 6px 24px rgba(0,0,0,.03);transition:transform .35s cubic-bezier(.22,1,.36,1),box-shadow .35s ease}}
.portal-card:hover{{transform:translateY(-3px);border-color:#eee;box-shadow:0 18px 40px rgba(0,0,0,.07)}}
.portal-btn{{border:1px solid #f2f2f2;border-radius:16px;transition:all .25s ease}}
.portal-btn:hover{{background:#111;border-color:#111}}
.portal-logo{{background:#fafafa;color:#c40000}}
.cta{{max-width:1120px;margin:24px auto 64px;padding:0 24px}}
.cta-in,.alert-cta{{background:#111;border-radius:28px;padding:52px 32px;box-shadow:none}}
.cta h2,.alert-cta h2{{font-family:Inter,system-ui,sans-serif;font-size:1.5rem;letter-spacing:-.01em}}
.alert-cta a{{background:#c40000}}
footer{{background:#111;padding:64px 24px 44px}}
footer a{{color:#ccc}}
#more{{background:#111;padding:16px 34px;transition:transform .25s ease,background .25s ease}}
#more:hover{{background:#c40000;transform:translateY(-1px)}}
.modal h2{{font-family:Inter,system-ui,sans-serif;letter-spacing:-.01em}}
@media(max-width:760px){{
.bar{{padding:12px 16px}}.logo-main{{font-size:.98rem}}.globe{{width:30px;height:30px}}
.hero{{padding:56px 16px 44px}}
.hero-search{{grid-template-columns:1fr;padding:12px;border-radius:24px}}
.hero-search input,.hero-search select,.hero-search button{{padding:17px}}
.quiet-line{{line-height:1.7}}
section.block,.portal-strip-wrap{{padding:44px 16px 4px}}
.cat-card,.country-card{{padding:24px 10px}}
.flags-in,.nav-in{{padding:14px 16px}}
main{{padding:20px 16px 56px}}
.card{{padding:22px}}
.cta{{padding:0 16px}}.cta-in,.alert-cta{{padding:40px 22px}}
}}
</style></head><body>
<a class="skip" href="#jobs">Skip to jobs</a>
<header><div class="bar"><a class="logo-main" href="#"><span class="globe">◎</span><span>PLUTO<b>PRESS</b><small>JOBS · ALL COUNTRIES</small></span></a>
<div class="topnav"><a href="#categories">Categories</a><a href="#countries">Countries</a><a href="#portals">Portals</a><a href="#jobs">Jobs</a><button id="savedBtn">♡ Saved <span id="savedCount"></span></button><a href="/alerts/">🔔 Alerts</a><a class="post-btn" href="/employers/">Post a Job</a></div></div></header>
<section class="hero"><h1 class="sr-only">Jobs in all countries</h1>
<form class="hero-search" id="heroSearch">
<input id="q" placeholder="🔎 Job title or company…" aria-label="Job title or company">
<select id="countrySel" aria-label="Country">{country_opts}</select>
<select id="catSel" aria-label="Category">{cat_opts}</select>
<button type="submit">Search Jobs</button></form>
<div class="popular">Popular: {pop}</div>
<p class="quiet-line">{len(jobs):,} jobs &nbsp;·&nbsp; {len(cc)} countries &nbsp;·&nbsp; {companies:,} companies &nbsp;·&nbsp; updated twice daily</p></section>
<section class="portal-strip-wrap" id="top-portals"><div class="portal-strip-head"><h2>Top job portals</h2><a href="#portals">All portals ↓</a></div><div class="portal-strip">{top_portal_strip}</div></section>
<section class="block" id="featured"><div class="sec-head"><h2>Featured 100K+ jobs</h2><span>{len(feat_pool):,} jobs · 100,000+ salary · worldwide</span></div>
<div class="feat-row">{feat_cards}</div></section>
<section class="block" id="categories"><div class="sec-head"><h2>Categories</h2><span>All kinds of jobs</span></div>
<div class="cat-grid">{cat_cards}</div></section>
<section class="block" id="countries"><div class="sec-head"><h2>Countries</h2><span>Tap a flag</span></div>
<div class="country-grid">{country_cards}</div></section>
<section class="block" id="portals"><div class="sec-head"><h2>Job portals by country</h2><span>Official + major + hospitality / healthcare / IT</span></div>
<div class="portal-grid">{portal_cards}</div></section>
<section class="block" id="companies"><div class="sec-head"><h2>Companies hiring</h2><span>{salary_count:,} jobs show salary · {visa_count:,} mention visa/relocation</span></div>
<div class="cat-grid">{company_cards}</div>
<p style="margin-top:16px"><button class="pop" id="salaryBtn">💰 Jobs with salary ({salary_count:,})</button><button class="pop" id="visaBtn">🛂 Visa / relocation jobs ({visa_count:,})</button></p></section>
<section class="block"><div class="sec-head"><h2>Jobs by country</h2><span>For Google &amp; sharing</span></div><p>{seo_links}</p></section>
<section class="cta"><div class="alert-cta"><h2>Job alerts</h2><p>Free job alerts by email — chef, nurse, driver, hotel and more, in your country.</p><a href="/alerts/">Get Free Job Alerts</a><a href="/employers/" style="background:#fff;color:#17202a">Employer? Post a Job</a></div></section>
<div class="flags"><div class="flags-in">{flags}</div></div>
<nav class="cats"><div class="nav-in">{nav}</div></nav>
<div class="filter-bar"><button id="filterToggle" aria-expanded="false" aria-controls="filtersPanel">⚙️ Filters <span id="filterCount"></span></button><span id="activeFilterText">Tap to filter jobs</span></div>
<div class="filters" id="filtersPanel">
<label>Filters:</label>
<select id="typeSel"><option value="all">All types</option><option value="remote">🏠 Remote</option><option value="full-time">Full-time</option><option value="part-time">Part-time</option></select>
<select id="dateSel"><option value="0">Any date</option><option value="1">Last 24 hours</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option></select>
<select id="salarySel"><option value="all">Salary: any</option><option value="yes">💰 With salary</option></select>
<select id="sortSel"><option value="new">Sort: Newest first</option><option value="old">Sort: Oldest first</option><option value="salary">Sort: Salary first</option></select>
<input id="cityInput" placeholder="🏙️ City…" aria-label="City" style="width:130px">
<select id="visaSel" aria-label="Visa sponsorship"><option value="all">Visa: any</option><option value="yes">🛂 Visa / relocation mentioned</option></select>
<select id="langSel" aria-label="Language"><option value="all">Language: any</option><option>English</option><option>German</option><option>French</option><option>Spanish</option><option>Italian</option><option>Dutch</option><option>Maltese</option><option>Polish</option><option>Portuguese</option></select>
<select id="salaryMin" aria-label="Minimum salary amount"><option value="0">Salary amount: any</option><option value="1500">1,500+</option><option value="2500">2,500+</option><option value="4000">4,000+</option><option value="60000">60,000+ / year</option></select>
<button id="filterDone" type="button">✓ Show jobs</button>
</div>
<main id="jobs"><div class="sec-head"><h2 id="title">Latest jobs</h2><span id="count"></span></div>
<div class="portal-links" id="portalLinks"></div><div class="grid" id="grid">{cards}</div>
<p id="none" hidden style="text-align:center;color:#6e6e6e;padding:30px">No jobs found. Try another job, country or category.</p>
<button id="more">Show more jobs</button></main>
<section class="cta"><div class="cta-in"><h2>For employers</h2><p>Post your job on Plutopress and reach job seekers in every country we cover.</p>
<a href="/employers/">📩 Post a Job</a></div></section>
<footer id="about"><p><b>PLUTOPRESS JOBS</b></p>
<p><a href="/about/">About</a><a href="/contact/">Contact</a><a href="/privacy/">Privacy</a><a href="/terms/">Terms</a><a href="/report/">Report a job</a><a href="/alerts/">Job Alerts</a><a href="/jobs/">Countries</a></p>
<p id="about-text">About: Plutopress Jobs is a job aggregator. We collect fresh job listings from trusted job websites and show a summary here. Plutopress is not the employer — always apply on the original website linked on each job. Never pay anyone to apply for a job.</p>
<p id="privacy">Privacy: We do not collect your personal data on this page. Saved jobs are stored only in your own browser. When you tap Apply, you go to the original job website and their privacy policy applies.</p>
<div class="footer-trust">
<div><b>How Plutopress works</b>We collect fresh listings from trusted job websites and link you to the original employer or portal to apply.</div>
<div><b>Stay safe</b>Real employers never ask you to pay to apply. Report suspicious jobs and never send bank details.</div>
<div><b>For employers</b>Post a real vacancy with honest pay and location, and reach job seekers across developed countries.</div>
</div>
<div class="footer-portals">{footer_portals}</div><p>Sources: {esc(sources)}.</p><p>Updated twice daily 07:00 &amp; 19:00 Malta time · {updated}</p></footer>
<button id="toTop" aria-label="Back to top" title="Back to top">↑</button>
<div class="modal-back" id="modalBack"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="mTitle">
<button class="close" id="modalClose">✕</button>
<p class="company" id="mCompany"></p><h2 id="mTitle"></h2>
<p class="meta" id="mLocation"></p><p class="meta" id="mMeta"></p>
<p class="salary" id="mSalary"></p><p id="mSummary" style="color:#445;line-height:1.6"></p>
<a class="apply" id="mApply" href="#" target="_blank" rel="noopener">Apply on original site →</a>
<button class="msave" id="mSave">♡ Save this job</button><div class="similar" id="mSimilar"></div>
</div></div>
<script>
let cat='All',country='all',limit=60,savedOnly=false,currentLink='',JOBS=[],loadedCountries=new Set(),MANIFEST=null;
const PORTALS={json.dumps(PORTALS)};
const ICONS={json.dumps(ICONS)};
const grid=document.getElementById('grid');
const q=document.getElementById('q'),countrySel=document.getElementById('countrySel'),catSel=document.getElementById('catSel');
const typeSel=document.getElementById('typeSel'),dateSel=document.getElementById('dateSel'),salarySel=document.getElementById('salarySel'),sortSel=document.getElementById('sortSel');
const cityInput=document.getElementById('cityInput'),visaSel=document.getElementById('visaSel'),langSel=document.getElementById('langSel'),salaryMin=document.getElementById('salaryMin');
let saved=[];try{{saved=JSON.parse(localStorage.getItem('plutopress-saved')||'[]')}}catch(e){{saved=[]}}
const safeUrl=u=>{{try{{const x=new URL(u);return x.protocol==='https:'?x.href:'#'}}catch(e){{return '#'}}}};
const escH=s=>String(s||'').replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
function fmtSalary(s){{return String(s||'').replace(/(\d[\d,]*(?:\.\d+)?)\s*[kK]\b/g,(m,n)=>Math.round(parseFloat(n.replace(/,/g,''))*1000).toLocaleString('en-US')).replace(/\d[\d,]*(?:\.\d+)?/g,m=>{{const v=parseFloat(m.replace(/,/g,''));return v>=1000?Math.round(v).toLocaleString('en-US'):m;}});}}
function ago(ts){{if(!ts)return'Recently';const s=Math.max(0,Date.now()/1000-ts);if(s<3600)return Math.max(1,Math.floor(s/60))+'m ago';if(s<86400)return Math.floor(s/3600)+'h ago';return Math.floor(s/86400)+'d ago';}}
function persist(){{try{{localStorage.setItem('plutopress-saved',JSON.stringify(saved))}}catch(e){{}}paintSaved();}}
function paintSaved(){{document.querySelectorAll('#grid .card').forEach(c=>{{const b=c.querySelector('.save'),on=saved.includes(c.dataset.link);if(b){{b.classList.toggle('saved',on);b.textContent=on?'♥':'♡';b.setAttribute('aria-label',on?'Saved job':'Save job');}}}});
 document.getElementById('savedCount').textContent=saved.length?'('+saved.length+')':'';
 document.getElementById('mSave').textContent=saved.includes(currentLink)?'♥ Saved':'♡ Save this job';}}
function toggleSave(link){{saved=saved.includes(link)?saved.filter(x=>x!==link):[...saved,link];persist();if(savedOnly)apply();}}
const io=new IntersectionObserver(es=>es.forEach(e=>{{if(e.isIntersecting){{e.target.classList.add('in');io.unobserve(e.target)}}}}),{{threshold:.05}});
function cardHTML(j){{
 const logo=j.logo&&j.logo.startsWith('http')?`<img src="${{escH(j.logo)}}" alt="" loading="lazy" onerror="this.remove()">`:`<span class="initial">${{escH((j.company||'C')[0].toUpperCase())}}</span>`;
 return `<article class="card" data-link="${{escH(j.link)}}">
 <div class="card-top"><div class="logo">${{logo}}</div><span class="badge">${{escH(ICONS[j.cats[0]]||'💼')}} ${{escH(j.cats[0])}}</span><button class="save" aria-label="Save job">♡</button></div>
 <h3>${{escH(j.title)}}</h3><p class="company">${{escH(j.company)}}</p>
 <p class="meta">${{escH(j.flag)}} ${{escH(j.country)}} · 📍 ${{escH(j.location)}}${{j.visa?' · 🛂 Visa/relocation':''}}</p>
 <p class="meta">🕐 ${{escH(j.type)}} · ${{ago(j.ts)}}</p>
 ${{j.salary?`<p class="salary">💰 ${{escH(fmtSalary(j.salary))}}</p>`:''}}
 <p class="summary">${{escH(j.summary)}}</p>${{j.summary&&j.summary.length>110?'<button class="see-more" type="button" aria-expanded="false">See more</button>':''}}
 <div class="card-foot"><span>via ${{escH(j.source)}}</span><span class="foot-btns"><button class="details">Details</button><a href="${{escH(safeUrl(j.link))}}" target="_blank" rel="noopener noreferrer">Apply →</a></span></div></article>`;
}}
function paintPortals(){{
 const box=document.getElementById('portalLinks');
 const key=Object.keys(PORTALS).find(k=>k.toLowerCase()===country);
 if(!key){{box.innerHTML='';box.classList.remove('show');return;}}
 box.classList.add('show');
 box.innerHTML=`<span class="pl-title">🔗 ${{escH(key)}} job portals:</span>`+PORTALS[key].map(([t,u])=>`<a href="${{u}}" target="_blank" rel="noopener">${{escH(t)}} ↗</a>`).join('');
}}
function syncURL(){{
 const p=new URLSearchParams();
 if(q.value.trim())p.set('q',q.value.trim());
 if(country!=='all')p.set('country',country);
 if(cat!=='All')p.set('category',cat);
 if(typeSel.value!=='all')p.set('type',typeSel.value);
 if(dateSel.value!=='0')p.set('date',dateSel.value);
 if(salarySel.value!=='all')p.set('salary','yes');
 if(cityInput.value.trim())p.set('city',cityInput.value.trim());
 if(visaSel.value!=='all')p.set('visa','yes');
 if(langSel.value!=='all')p.set('lang',langSel.value);
 if(salaryMin.value!=='0')p.set('salarymin',salaryMin.value);
 if(sortSel.value!=='new')p.set('sort',sortSel.value);
 history.replaceState(null,'',location.pathname+(p.toString()?'?'+p.toString():'')+location.hash);
}}
function apply(){{
 const v=q.value.trim().toLowerCase(),type=typeSel.value,days=+dateSel.value,nowS=Date.now()/1000,city=cityInput.value.trim().toLowerCase();
 let list=JOBS.filter(j=>{{
  return (cat==='All'||j.cats.includes(cat))&&(country==='all'||j.country.toLowerCase()===country)
  &&(!v||j.search.includes(v))&&(type==='all'||j.typekey===type)
  &&(!days||(j.ts>0&&nowS-j.ts<=days*86400))&&(salarySel.value==='all'||j.salary)
  &&(!city||(j.city||'').toLowerCase().includes(city)||j.location.toLowerCase().includes(city))
  &&(visaSel.value==='all'||j.visa)&&(langSel.value==='all'||(j.langs||[]).includes(langSel.value))
  &&(!+salaryMin.value||(j.salarynum||0)>=+salaryMin.value)
  &&(!savedOnly||saved.includes(j.link));
 }});
 if(sortSel.value==='new')list.sort((a,b)=>b.ts-a.ts);
 if(sortSel.value==='old')list.sort((a,b)=>a.ts-b.ts);
 if(sortSel.value==='salary')list.sort((a,b)=>((b.salarynum||0)-(a.salarynum||0))||(b.ts-a.ts));
 grid.innerHTML=list.slice(0,limit).map(cardHTML).join('')||'';
 grid.querySelectorAll('.card').forEach(c=>io.observe(c));
 const total=MANIFEST?MANIFEST.total:JOBS.length;
 document.getElementById('count').textContent=list.length.toLocaleString()+' jobs'+(JOBS.length<total?' (loading more countries…)':'');
 document.getElementById('title').textContent=savedOnly?'♡ Saved Jobs':((cat==='All'?'Latest Jobs':cat+' Jobs')+(country!=='all'?' · '+country.replace(/\\b\\w/g,ch=>ch.toUpperCase()):''));
 document.getElementById('none').hidden=list.length>0;
 document.getElementById('more').style.display=list.length>limit?'block':'none';
 paintPortals();paintSaved();syncURL();paintFilterCount();
}}
function paintFilterCount(){{
 const n=[typeSel.value!=='all',dateSel.value!=='0',salarySel.value!=='all',sortSel.value!=='new',!!cityInput.value.trim(),visaSel.value!=='all',langSel.value!=='all',salaryMin.value!=='0'].filter(Boolean).length;
 const fc=document.getElementById('filterCount');if(fc)fc.textContent=n?'('+n+' on)':'';
 const at=document.getElementById('activeFilterText');if(at)at.textContent=n?n+' filter'+(n>1?'s':'')+' on':'Tap to filter jobs';
}}
const filterToggle=document.getElementById('filterToggle'),filtersPanel=document.getElementById('filtersPanel');
if(filterToggle)filterToggle.onclick=()=>{{const open=filtersPanel.classList.toggle('open');filterToggle.setAttribute('aria-expanded',open);}};
const filterDone=document.getElementById('filterDone');
if(filterDone)filterDone.onclick=()=>{{filtersPanel.classList.remove('open');filterToggle.setAttribute('aria-expanded','false');goJobs();}};
function setCat(c){{cat=c;catSel.value=c;limit=60;document.querySelectorAll('.nav-btn').forEach(x=>x.classList.toggle('active',x.dataset.filter===c));apply();}}
function setCountry(c){{country=c;countrySel.value=c;limit=60;document.querySelectorAll('.flag-btn').forEach(x=>x.classList.toggle('active',x.dataset.country===c));ensureCountry(c);apply();}}
function goJobs(){{document.getElementById('jobs').scrollIntoView({{behavior:'smooth'}});}}
document.querySelectorAll('.nav-btn').forEach(b=>b.onclick=()=>setCat(b.dataset.filter));
document.querySelectorAll('.cat-card:not(.company-card)').forEach(b=>b.onclick=()=>{{setCat(b.dataset.filter);goJobs();}});
document.querySelectorAll('.company-card').forEach(b=>b.onclick=()=>{{q.value=b.dataset.q;limit=60;apply();goJobs();}});
document.querySelectorAll('.flag-btn').forEach(b=>b.onclick=()=>setCountry(b.dataset.country));
document.querySelectorAll('.country-card').forEach(b=>b.onclick=()=>{{setCountry(b.dataset.country);goJobs();}});
document.querySelectorAll('.pop[data-q]').forEach(b=>b.onclick=()=>{{q.value=b.dataset.q;limit=60;apply();goJobs();}});
const sb=document.getElementById('salaryBtn');if(sb)sb.onclick=()=>{{salarySel.value='yes';limit=60;apply();goJobs();}};
const vb=document.getElementById('visaBtn');if(vb)vb.onclick=()=>{{visaSel.value='yes';limit=60;apply();goJobs();}};
document.getElementById('heroSearch').onsubmit=e=>{{e.preventDefault();country=countrySel.value;cat=catSel.value;limit=60;ensureCountry(country);apply();goJobs();}};
q.oninput=()=>{{limit=60;apply();}};
cityInput.oninput=()=>{{limit=60;apply();}};
countrySel.onchange=()=>setCountry(countrySel.value);
catSel.onchange=()=>setCat(catSel.value);
[typeSel,dateSel,salarySel,sortSel,visaSel,langSel,salaryMin].forEach(s=>s.onchange=()=>{{limit=60;apply();}});
document.getElementById('more').onclick=()=>{{limit+=60;apply();}};
document.getElementById('savedBtn').onclick=()=>{{savedOnly=!savedOnly;limit=60;apply();goJobs();}};
document.addEventListener('click',e=>{{
 const sim=e.target.closest('[data-similar]');if(sim){{const j=JOBS.find(x=>x.link===sim.dataset.similar);if(j)openModal(j,null);return;}}
 const sm=e.target.closest('.see-more');if(sm){{const p=sm.previousElementSibling;const on=p.classList.toggle('expanded');sm.textContent=on?'See less':'See more';sm.setAttribute('aria-expanded',on);return;}}
 const cardEl=e.target.closest('.card');if(!cardEl)return;
 if(e.target.closest('.save')){{toggleSave(cardEl.dataset.link);return;}}
 if(e.target.closest('.details')){{const j=JOBS.find(x=>x.link===cardEl.dataset.link)||{{}};openModal(j,cardEl);}}
}});
let lastFocus=null;
function openModal(j,c){{
 currentLink=j.link||(c&&c.dataset.link)||'';
 document.getElementById('mTitle').textContent=j.title||(c&&c.dataset.title)||'';
 document.getElementById('mCompany').textContent=j.company||(c&&c.dataset.company)||'';
 document.getElementById('mLocation').textContent='📍 '+((j.flag||'')+' '+(j.country||'')+' · '+(j.location||(c&&c.dataset.location)||''));
 document.getElementById('mMeta').textContent='🕐 '+((j.type||'')+' · '+ago(j.ts)+' · via '+(j.source||''));
 document.getElementById('mSalary').textContent=j.salary?'💰 '+fmtSalary(j.salary):'';
 document.getElementById('mSummary').textContent=j.summary||(c&&c.dataset.summary)||'Open the original listing for full details and application.';
 document.getElementById('mApply').href=safeUrl(currentLink);
 const sim=JOBS.filter(x=>x.link!==currentLink&&x.cats&&j.cats&&x.cats.some(k=>j.cats.includes(k))&&(x.country===j.country)).slice(0,5);
 document.getElementById('mSimilar').innerHTML=sim.length?'<h3>Similar jobs</h3>'+sim.map(x=>`<button data-similar="${{escH(x.link)}}">${{escH(x.flag)}} ${{escH(x.title)}} — ${{escH(x.company)}}</button>`).join(''):'';
 lastFocus=document.activeElement;
 document.getElementById('modalBack').classList.add('open');paintSaved();
 document.getElementById('modalClose').focus();
}}
function closeModal(){{document.getElementById('modalBack').classList.remove('open');if(lastFocus)lastFocus.focus();}}
document.getElementById('modalClose').onclick=closeModal;
document.getElementById('modalBack').onclick=e=>{{if(e.target.id==='modalBack')closeModal();}};
document.addEventListener('keydown',e=>{{
 if(e.key==='Escape')closeModal();
 if(e.key==='Tab'&&document.getElementById('modalBack').classList.contains('open')){{
  const f=[...document.querySelectorAll('.modal button,.modal a')].filter(x=>x.offsetParent!==null);
  if(!f.length)return;const first=f[0],last=f[f.length-1];
  if(e.shiftKey&&document.activeElement===first){{e.preventDefault();last.focus();}}
  else if(!e.shiftKey&&document.activeElement===last){{e.preventDefault();first.focus();}}
 }}
}});
document.getElementById('mSave').onclick=()=>toggleSave(currentLink);
document.querySelectorAll('.feat').forEach(c=>io.observe(c));
// Read shareable URL params
(function(){{const p=new URLSearchParams(location.search);
 if(p.get('q'))q.value=p.get('q');
 if(p.get('country'))country=p.get('country').toLowerCase();
 if(p.get('category'))cat=p.get('category');
 if(p.get('type'))typeSel.value=p.get('type');
 if(p.get('date'))dateSel.value=p.get('date');
 if(p.get('salary'))salarySel.value='yes';
 if(p.get('city'))cityInput.value=p.get('city');
 if(p.get('visa'))visaSel.value='yes';
 if(p.get('lang'))langSel.value=p.get('lang');
 if(p.get('salarymin'))salaryMin.value=p.get('salarymin');
 if(p.get('sort'))sortSel.value=p.get('sort');
 countrySel.value=country;catSel.value=cat;
 document.querySelectorAll('.flag-btn').forEach(x=>x.classList.toggle('active',x.dataset.country===country));
 document.querySelectorAll('.nav-btn').forEach(x=>x.classList.toggle('active',x.dataset.filter===cat));
}})();
function addJobs(list){{list.forEach(j=>{{j.search=(j.title+' '+j.company+' '+j.location+' '+(j.city||'')+' '+j.country+' '+j.cats.join(' ')).toLowerCase();}});JOBS=JOBS.concat(list);}}
async function loadCountry(file){{if(loadedCountries.has(file))return;loadedCountries.add(file);
 try{{const r=await fetch(file);const d=await r.json();addJobs(d.jobs);apply();}}catch(e){{}}}}
function ensureCountry(c){{if(!MANIFEST)return;const e=MANIFEST.countries.find(x=>x.name.toLowerCase()===c);if(e)loadCountry(e.file);}}
async function boot(){{
 try{{
  const r=await fetch('data/index.json');MANIFEST=await r.json();
  const first=MANIFEST.countries.find(x=>x.name.toLowerCase()===country)||MANIFEST.countries[0];
  if(first)await loadCountry(first.file);
  // background-load the rest after the selected/largest country
  for(const e of MANIFEST.countries){{if(!loadedCountries.has(e.file))await loadCountry(e.file);}}
 }}catch(e){{
  try{{const r=await fetch('jobs.json');const d=await r.json();addJobs(d.jobs);apply();}}
  catch(e2){{grid.innerHTML='<p style="text-align:center;color:#6e6e6e;padding:30px">Jobs loading failed. Refresh page.</p>';}}
 }}
}}
boot();
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{{}});
paintSaved();
const toTop=document.getElementById('toTop');
addEventListener('scroll',()=>toTop.classList.toggle('show',scrollY>700),{{passive:true}});
toTop.onclick=()=>scrollTo({{top:0,behavior:'smooth'}});
</script>{COOKIE_NOTICE}</body></html>"""

def main():
    now=datetime.now(timezone.utc); jobs,report=collect()
    for name,count,err in sorted(report): print(f"{name}: {count} jobs"+(f" ERROR {err}" if err else ""))
    if not jobs: print("No jobs fetched",file=sys.stderr)
    page=render(jobs,now,report)
    (ROOT/"index.html").write_text(page,encoding="utf-8")
    dist=ROOT/"dist"
    if dist.exists(): shutil.rmtree(dist)
    dist.mkdir(parents=True)
    (dist/"index.html").write_text(page,encoding="utf-8")
    # Split jobs per country (largest loads first, rest in background)
    (dist/"data").mkdir()
    cc=Counter(j["country"] for j in jobs)
    manifest={"updated":now.isoformat(),"total":len(jobs),"countries":[]}
    for c in sorted(cc,key=lambda c:-cc[c]):
        fname=f"data/jobs-{slugify(c)}.json"
        payload={"updated":now.isoformat(),"country":c,"jobs":[job_json(j) for j in jobs if j["country"]==c]}
        (dist/fname).write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
        manifest["countries"].append({"name":c,"count":cc[c],"file":fname})
    (dist/"data"/"index.json").write_text(json.dumps(manifest,ensure_ascii=False),encoding="utf-8")
    # Back-compat single file (not loaded by homepage first)
    data={"updated":now.isoformat(),"jobs":[job_json(j) for j in jobs]}
    (ROOT/"jobs.json").write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    shutil.copyfile(ROOT/"jobs.json",dist/"jobs.json")
    # SEO + trust pages
    seo,seo_sitemap=seo_pages(jobs,now)
    pages={**seo,**trust_pages(jobs,now)}
    for rel,content in pages.items():
        fp=dist/rel; fp.parent.mkdir(parents=True,exist_ok=True); fp.write_text(content,encoding="utf-8")
    # sitemap / robots / PWA
    urls=["/","/jobs/","/about/","/contact/","/privacy/","/terms/","/report/","/alerts/","/employers/"]
    urls+=["/"+rel.replace("index.html","") for rel in seo_sitemap]
    lastmod=now.strftime("%Y-%m-%d")
    sm='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm+="\n".join(f"<url><loc>https://{DOMAIN}{u}</loc><lastmod>{lastmod}</lastmod></url>" for u in sorted(set(urls)))+"\n</urlset>\n"
    (dist/"sitemap.xml").write_text(sm,encoding="utf-8")
    (dist/"robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: https://{DOMAIN}/sitemap.xml\n",encoding="utf-8")
    (dist/"404.html").write_text(page_shell("Page not found | Plutopress Jobs","This page moved. Search fresh jobs in all countries on Plutopress.","/404.html","<h1>Page not found</h1><p>This page moved or the job expired. Fresh jobs are added twice daily.</p><p><a href=\"/\">← Search all jobs</a> &nbsp; <a href=\"/jobs/\">Jobs by country</a> &nbsp; <a href=\"/alerts/\">Free job alerts</a></p>"),encoding="utf-8")
    (dist/"llms.txt").write_text("# Plutopress Jobs\n> Fresh jobs of all kinds across Europe, UK, USA, Canada, Australia, UAE and other developed countries, collected twice daily from trusted job websites. Search by job, country or category and apply on the original website. Plutopress is an aggregator, not the employer, and never charges job seekers.\n\n## Pages\n- [Home](https://plutopress.news/): search all jobs\n- [Jobs by country](https://plutopress.news/jobs/)\n- [Job alerts](https://plutopress.news/alerts/) · [Post a job](https://plutopress.news/employers/)\n- [About](https://plutopress.news/about/) · [Privacy](https://plutopress.news/privacy/) · [Terms](https://plutopress.news/terms/) · [Report a job](https://plutopress.news/report/)\n- [Sitemap](https://plutopress.news/sitemap.xml)\n",encoding="utf-8")
    (dist/"og-image.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630"><rect width="1200" height="630" fill="#ffffff"/><circle cx="600" cy="190" r="80" fill="#c40000"/><text x="600" y="225" font-size="90" text-anchor="middle" fill="#fff" font-family="Georgia" font-weight="bold">P</text><text x="600" y="380" font-size="76" text-anchor="middle" fill="#17202a" font-family="Georgia" font-weight="bold">PLUTOPRESS JOBS</text><text x="600" y="455" font-size="36" text-anchor="middle" fill="#c40000" font-family="Arial">Jobs in Malta, Europe, UK, USA &amp; more</text></svg>',encoding="utf-8")
    (dist/"manifest.webmanifest").write_text(json.dumps({"name":"Plutopress Jobs","short_name":"Plutopress","start_url":"/","display":"standalone","background_color":"#ffffff","theme_color":"#c40000","icons":[{"src":"/icon.svg","sizes":"any","type":"image/svg+xml"}]}),encoding="utf-8")
    (dist/"icon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="46" fill="#c40000"/><text x="50" y="66" font-size="52" text-anchor="middle" fill="#fff" font-family="Georgia" font-weight="bold">P</text></svg>',encoding="utf-8")
    (dist/"sw.js").write_text("const C='plutopress-v1';self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(['/','/icon.svg','/manifest.webmanifest'])).then(()=>self.skipWaiting()))});self.addEventListener('activate',e=>e.waitUntil(clients.claim()));self.addEventListener('fetch',e=>{if(e.request.method!=='GET')return;e.respondWith(fetch(e.request).then(r=>{const cp=r.clone();caches.open(C).then(c=>c.put(e.request,cp));return r;}).catch(()=>caches.match(e.request)))});",encoding="utf-8")
    menus=ROOT/"menus"
    if menus.exists(): shutil.copytree(menus,dist/"menus",dirs_exist_ok=True)
    cname=ROOT/"CNAME"
    if cname.exists(): shutil.copyfile(cname,dist/"CNAME")
    else: (dist/"CNAME").write_text(DOMAIN+"\n")
    by={c:sum(1 for j in jobs if c in j["categories"]) for c in CATEGORIES}
    bycountry=dict(Counter(j["country"] for j in jobs).most_common())
    print(f"Built {len(jobs)} unique jobs; countries={bycountry}")
    print(f"categories={by}; pages={len(pages)}; {len(page.encode()):,} bytes")
if __name__=="__main__": main()

# Schengen + Ireland countries

# checklist deploy retry
