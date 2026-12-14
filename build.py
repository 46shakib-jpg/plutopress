#!/usr/bin/env python3
"""
Plutopress builder — Python standard library only.

Fetches public RSS feeds, builds a static news portal (index.html),
and copies it (plus CNAME) into dist/ for GitHub Pages deployment.

Run:  python3 build.py
"""
import concurrent.futures
import html
import json
import re
import shutil
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOMAIN = "plutopress.news"
USER_AGENT = "Plutopress/1.0 (+https://plutopress.news) RSS reader"
TIMEOUT = 15
MAX_PER_CATEGORY = 12

# category -> list of (source name, feed URL, publisher homepage)
FEEDS = {
    "World": [
        ("NPR", "https://feeds.npr.org/1004/rss.xml", "https://www.npr.org/sections/world/"),
        ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", "https://www.bbc.com/news/world"),
        ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "https://www.aljazeera.com"),
        ("The Guardian", "https://www.theguardian.com/world/rss", "https://www.theguardian.com/world"),
    ],
    "Politics": [
        ("NPR", "https://feeds.npr.org/1014/rss.xml", "https://www.npr.org/sections/politics/"),
        ("BBC News", "https://feeds.bbci.co.uk/news/politics/rss.xml", "https://www.bbc.com/news/politics"),
        ("The Guardian", "https://www.theguardian.com/politics/rss", "https://www.theguardian.com/politics"),
    ],
    "Business": [
        ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "https://www.cnbc.com"),
        ("BBC News", "https://feeds.bbci.co.uk/news/business/rss.xml", "https://www.bbc.com/news/business"),
        ("The Guardian", "https://www.theguardian.com/business/rss", "https://www.theguardian.com/business"),
    ],
    "Technology": [
        ("The Verge", "https://www.theverge.com/rss/index.xml", "https://www.theverge.com"),
        ("BBC News", "https://feeds.bbci.co.uk/news/technology/rss.xml", "https://www.bbc.com/news/technology"),
        ("The Guardian", "https://www.theguardian.com/technology/rss", "https://www.theguardian.com/technology"),
        ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "https://arstechnica.com"),
    ],
    "Sport": [
        ("ESPN", "https://www.espn.com/espn/rss/news", "https://www.espn.com"),
        ("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml", "https://www.bbc.com/sport"),
        ("The Guardian", "https://www.theguardian.com/sport/rss", "https://www.theguardian.com/sport"),
    ],
    "Entertainment": [
        ("Variety", "https://variety.com/feed/", "https://variety.com"),
        ("BBC News", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml", "https://www.bbc.com/news/entertainment_and_arts"),
        ("The Guardian", "https://www.theguardian.com/culture/rss", "https://www.theguardian.com/culture"),
    ],
    "Health": [
        ("NPR", "https://feeds.npr.org/1128/rss.xml", "https://www.npr.org/sections/health/"),
        ("BBC News", "https://feeds.bbci.co.uk/news/health/rss.xml", "https://www.bbc.com/news/health"),
        ("The Guardian", "https://www.theguardian.com/society/health/rss", "https://www.theguardian.com/society/health"),
    ],
    "Science": [
        ("ScienceDaily", "https://www.sciencedaily.com/rss/top/science.xml", "https://www.sciencedaily.com"),
        ("BBC News", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "https://www.bbc.com/news/science_and_environment"),
        ("The Guardian", "https://www.theguardian.com/science/rss", "https://www.theguardian.com/science"),
        ("NASA", "https://www.nasa.gov/rss/dyn/breaking_news.rss", "https://www.nasa.gov"),
    ],
    "Lifestyle": [
        ("NPR", "https://feeds.npr.org/1048/rss.xml", "https://www.npr.org/sections/arts/"),
        ("The Guardian", "https://www.theguardian.com/lifeandstyle/rss", "https://www.theguardian.com/lifeandstyle"),
        ("BBC News", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml", "https://www.bbc.com/news/entertainment_and_arts"),
    ],
}

CATEGORIES = list(FEEDS.keys())

CATEGORY_COLOURS = {
    "World": "#0b3d91", "Politics": "#5b2d8e",
    "Business": "#0f6b4f", "Technology": "#0057b8", "Sport": "#e07b00",
    "Entertainment": "#c2185b", "Health": "#00838f", "Science": "#33691e",
    "Lifestyle": "#8e24aa",
}

WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Fog", 51: "Light drizzle", 53: "Drizzle", 55: "Drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain",
    67: "Freezing rain", 71: "Light snow", 73: "Snow", 75: "Heavy snow",
    77: "Snow grains", 80: "Light showers", 81: "Showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Snow showers", 95: "Thunderstorm",
    96: "Thunderstorm with hail", 99: "Thunderstorm with hail",
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read()


def clean_text(raw, limit=220):
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return text


def parse_date(raw):
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = parsedate_to_datetime(raw)
        if dt is not None:
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        pass
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def child_text(elem, names):
    for child in elem:
        if local(child.tag) in names and child.text and child.text.strip():
            return child.text.strip()
    return ""


def parse_feed(data, source, category):
    """Parse RSS 2.0 or Atom into story dicts."""
    stories = []
    root = ET.fromstring(data)
    items = [e for e in root.iter() if local(e.tag) in ("item", "entry")]
    for item in items:
        title = clean_text(child_text(item, ("title",)), 180)
        link = child_text(item, ("link",))
        if not link:  # Atom: <link href="..."/>
            for child in item:
                if local(child.tag) == "link" and child.get("href"):
                    if child.get("rel") in (None, "alternate"):
                        link = child.get("href")
                        break
        raw_desc = child_text(item, ("description", "summary", "subtitle", "encoded"))
        summary = clean_text(raw_desc, 520)
        image = ""
        for child in item.iter():
            if local(child.tag) in ("content", "thumbnail", "enclosure"):
                url = child.get("url") or ""
                typ = (child.get("type") or "") + (child.get("medium") or "")
                if url.startswith("http") and ("image" in typ or url.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png", ".webp"))):
                    image = url
                    break
        if not image:
            m = re.search(r'<img[^>]+src=["\'](https?://[^"\']+)', raw_desc or "")
            if m:
                image = html.unescape(m.group(1))
        date_raw = child_text(item, ("pubdate", "published", "updated", "date"))
        if title and link.startswith("http"):
            stories.append({
                "title": title, "link": link, "summary": summary,
                "source": source, "category": category, "image": image,
                "published": parse_date(date_raw),
            })
    return stories


def fetch_category(category, feeds):
    stories, report = [], []
    for source, url, _home in feeds:
        try:
            got = parse_feed(fetch(url), source, category)
            report.append((category, source, url, len(got), None))
            stories.extend(got[:MAX_PER_CATEGORY])
        except Exception as exc:  # never let one feed break the build
            report.append((category, source, url, 0, f"{type(exc).__name__}: {exc}"))
    # De-duplicate by link/title, newest first (undated last).
    seen, unique = set(), []
    for s in stories:
        key = (s["link"], s["title"].lower())
        if key not in seen:
            seen.add(key)
            unique.append(s)
    unique.sort(key=lambda s: s["published"] or datetime.min.replace(tzinfo=timezone.utc),
                reverse=True)
    return category, unique[:MAX_PER_CATEGORY], report


def fallback_stories(category):
    """Publisher homepages so a section is never empty."""
    out = []
    for source, _url, home in FEEDS[category]:
        out.append({
            "title": f"Latest {category} headlines from {source}",
            "link": home,
            "summary": f"Our live feed from {source} is temporarily unavailable. "
                       f"Tap to read the latest {category.lower()} news on the original portal.",
            "source": source, "category": category, "published": None, "image": "",
        })
    if not out:
        out.append({
            "title": f"Latest {category} news",
            "link": "https://www.bbc.com/news",
            "summary": "Tap to read the latest headlines on the original portal.",
            "source": "BBC News", "category": category, "published": None, "image": "",
        })
    return out


def fetch_weather():
    """Valletta forecast from Open-Meteo (free, no API key)."""
    url = ("https://api.open-meteo.com/v1/forecast?latitude=35.8989&longitude=14.5146"
           "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
           "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
           "&timezone=Europe%2FMalta&forecast_days=7")
    try:
        data = json.loads(fetch(url).decode("utf-8"))
        cur, daily = data["current"], data["daily"]
        days = []
        for i, day in enumerate(daily["time"]):
            days.append({
                "date": day,
                "label": datetime.fromisoformat(day).strftime("%a %d %b"),
                "desc": WEATHER_CODES.get(daily["weather_code"][i], "—"),
                "max": round(daily["temperature_2m_max"][i]),
                "min": round(daily["temperature_2m_min"][i]),
                "rain": daily.get("precipitation_probability_max", [None] * 7)[i],
            })
        return {
            "temp": round(cur["temperature_2m"]),
            "desc": WEATHER_CODES.get(cur["weather_code"], "—"),
            "humidity": cur.get("relative_humidity_2m"),
            "wind": round(cur.get("wind_speed_10m", 0)),
            "days": days, "ok": True, "source": "Open-Meteo",
            "source_url": "https://open-meteo.com",
        }
    except Exception as exc:
        print(f"  ! Open-Meteo failed ({exc}); trying wttr.in fallback", file=sys.stderr)
    try:  # Fallback: wttr.in (free, no API key)
        data = json.loads(fetch("https://wttr.in/Valletta?format=j1").decode("utf-8"))
        cur = data["current_condition"][0]
        days = []
        for day in data["weather"][:7]:
            hourly = day.get("hourly", [])
            midday = hourly[len(hourly) // 2] if hourly else {}
            days.append({
                "date": day["date"],
                "label": datetime.fromisoformat(day["date"]).strftime("%a %d %b"),
                "desc": (midday.get("weatherDesc", [{}])[0].get("value", "—")),
                "max": int(day["maxtempC"]), "min": int(day["mintempC"]),
                "rain": int(midday["chanceofrain"]) if midday.get("chanceofrain") else None,
            })
        return {
            "temp": int(cur["temp_C"]),
            "desc": cur["weatherDesc"][0]["value"],
            "humidity": int(cur["humidity"]),
            "wind": int(cur["windspeedKmph"]),
            "days": days, "ok": True, "source": "wttr.in",
            "source_url": "https://wttr.in/Valletta",
        }
    except Exception as exc:
        print(f"  ! weather failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return {"temp": None, "desc": "Forecast temporarily unavailable",
                "humidity": None, "wind": None, "days": [], "ok": False,
                "source": "Open-Meteo", "source_url": "https://open-meteo.com"}


def time_ago(dt, now):
    if not dt:
        return ""
    secs = max(0, int((now - dt).total_seconds()))
    if secs < 3600:
        m = max(1, secs // 60)
        return f"{m} min ago"
    if secs < 86400:
        h = secs // 3600
        return f"{h} hour{'s' if h != 1 else ''} ago"
    d = secs // 86400
    return f"{d} day{'s' if d != 1 else ''} ago"


def esc(s):
    return html.escape(s or "", quote=True)


def card_html(s, now):
    colour = CATEGORY_COLOURS[s["category"]]
    when = time_ago(s["published"], now)
    meta = esc(s["source"]) + (f" · {when}" if when else "")
    summary = f'<p class="summary">{esc(s["summary"])}</p>' if s["summary"] else ""
    if s.get("image"):
        visual = (f'<button class="card-img-btn" type="button" aria-label="Read summary">'
                  f'<img class="card-img" src="{esc(s["image"])}" alt="" loading="lazy" '
                  f'referrerpolicy="no-referrer" onerror="this.closest(\'.card\').classList.add(\'no-img\');this.remove()">'
                  f'<span class="img-badge" style="background:{colour}">{esc(s["category"])}</span></button>')
    else:
        visual = f'<div class="tile" style="background:{colour}"><span>{esc(s["category"])}</span></div>'
    return f"""<article class="card" data-category="{esc(s['category'])}"
      data-title="{esc(s['title'])}" data-summary="{esc(s['summary'])}"
      data-source="{esc(s['source'])}" data-link="{esc(s['link'])}"
      data-image="{esc(s.get('image',''))}" data-when="{esc(when)}"
      data-search="{esc((s['title'] + ' ' + s['source'] + ' ' + s['category']).lower())}">
      {visual}
      <div class="card-body">
        <p class="kicker" style="color:{colour}">{esc(s['category'])}</p>
        <h3><a href="{esc(s['link'])}" class="open-story">{esc(s['title'])}</a></h3>
        {summary}
        <p class="meta">{meta}</p>
        <div class="card-actions"><button class="read-btn open-story-btn" type="button">Read summary</button>
        <a class="read" href="{esc(s['link'])}" target="_blank" rel="noopener noreferrer">Full story at {esc(s['source'])} →</a></div>
      </div>
    </article>"""


def upgrade_image(url):
    """Ask publisher image CDNs for a larger version where the URL allows it."""
    if not url:
        return url
    url = re.sub(r"(ichef\.bbci\.co\.uk/ace/standard/)\d+/", r"\g<1>1024/", url)
    url = re.sub(r"(ichef\.bbci\.co\.uk/news/)\d+/", r"\g<1>1024/", url)
    return url


def fetch_og_image(article_url):
    """High-resolution preview image from the article page, if available."""
    try:
        req = urllib.request.Request(article_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=10) as resp:
            head = resp.read(262144).decode("utf-8", "ignore")
        m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', head)
        if not m:
            m = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', head)
        if m:
            return html.unescape(m.group(1))
    except Exception:
        pass
    return ""


def enrich_images(stories_by_cat):
    """Replace tiny feed thumbnails (e.g. Guardian 140px) with article og:images."""
    jobs = []
    for stories in stories_by_cat.values():
        for story in stories:
            img = story.get("image", "")
            story["image"] = upgrade_image(img)
            if "i.guim.co.uk" in img or (img and "width=140" in img):
                jobs.append(story)
    if not jobs:
        return
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(fetch_og_image, st["link"]): st for st in jobs}
        for fut in concurrent.futures.as_completed(futures):
            better = fut.result()
            if better.startswith("http"):
                futures[fut]["image"] = upgrade_image(better)


def render(stories_by_cat, weather, now, briefing=None, archive=None, on_this_day=None):
    all_stories = [s for cat in CATEGORIES for s in stories_by_cat[cat]]
    dated = [s for s in all_stories if s["published"]]
    latest = sorted(dated, key=lambda s: s["published"], reverse=True)[:10] or all_stories[:10]
    top = (latest or all_stories)[0]
    ticker_items = latest[:8]

    updated = now.strftime("%A %d %B %Y · %H:%M UTC")

    nav = ('<button class="nav-btn" data-filter="Briefing">Briefing</button>' if briefing and briefing.get("stories") else "") + "".join(
        f'<button class="nav-btn" data-filter="{esc(c)}">{esc(c)}</button>' for c in CATEGORIES)
    ticker = "".join(
        f'<a href="{esc(s["link"])}" target="_blank" rel="noopener noreferrer">{esc(s["title"])}</a><span class="dot">●</span>'
        for s in ticker_items)
    latest_html = "".join(
        f"""<li><a href="{esc(s['link'])}" target="_blank" rel="noopener noreferrer">{esc(s['title'])}</a>
        <span>{esc(s['source'])}{' · ' + time_ago(s['published'], now) if s['published'] else ''}</span></li>"""
        for s in latest)

    sections = []
    for cat in CATEGORIES:
        cards = "\n".join(card_html(s, now) for s in stories_by_cat[cat])
        sections.append(f"""
    <section class="section" data-section="{esc(cat)}">
      <h2 class="section-title" style="border-color:{CATEGORY_COLOURS[cat]}">{esc(cat)}</h2>
      <div class="grid">{cards}</div>
    </section>""")


    def brief_cards(stories):
        items = []
        for b in stories:
            sources = " · ".join(
                f'<a href="{esc(src.get("url",""))}" target="_blank" rel="noopener noreferrer">{esc(src.get("name",""))}</a>'
                for src in b.get("sources", []))
            search_text = (b.get('headline','') + ' ' + b.get('brief','') + ' ' + b.get('category','')).lower()
            n_src = len(b.get("sources", []))
            status = b.get('status','')
            score = min(100, 30 + 18 * n_src) if 'Confirmed' in status else min(80, 20 + 15 * n_src)
            trust_html = f"""<div class="trust"><span>Trust Meter · cross-checked with {n_src} source{'s' if n_src != 1 else ''}</span><div class="trust-bar"><i style="width:{score}%"></i></div></div>"""
            timeline_html = ""
            if b.get("timeline"):
                entries = "".join(f"<li><strong>{esc(t.get('time',''))}</strong> {esc(t.get('note',''))}</li>" for t in b["timeline"])
                timeline_html = f"""<div class="timeline"><p class="timeline-title">What changed</p><ul>{entries}</ul></div>"""
            items.append(f"""<article class="brief-card" data-search="{esc(search_text)}">
              <p class="kicker" style="color:#b80000">{esc(b.get('category',''))} · {esc(b.get('status',''))}</p>
              <h3>{esc(b.get('headline',''))}</h3>
              <p class="brief-text">{esc(b.get('brief',''))}</p>
              <p class="brief-meta"><strong>Confirmed:</strong> {esc(b.get('confirmed',''))}</p>
              <p class="brief-meta"><strong>Still unconfirmed:</strong> {esc(b.get('unconfirmed',''))}</p>
              {trust_html}
              {timeline_html}
              <p class="meta">Sources: {sources}</p>
              <div class="share-row" data-headline="{esc(b.get('headline',''))}">
                <span>Share:</span>
                <button type="button" class="share-btn" data-share="whatsapp">WhatsApp</button>
                <button type="button" class="share-btn" data-share="facebook">Facebook</button>
                <button type="button" class="share-btn" data-share="x">X</button>
                <button type="button" class="share-btn" data-share="copy">Copy link</button>
              </div>
            </article>""")
        return items
    briefing_html = ""
    if briefing and briefing.get("stories"):
        items = brief_cards(briefing["stories"])
        briefing_html = f"""
  <section class="section" data-section="Briefing" id="briefing">
    <h2 class="section-title" style="border-color:#b80000">Plutopress Verified Briefing</h2>
    <p class="brief-intro">{esc(briefing.get('edition',''))} — cross-checked across top portals and written by Plutopress. Every claim links to its sources.</p>
    <div class="brief-grid">{''.join(items)}</div>
  </section>"""

    on_this_day_html = ""
    if on_this_day:
        entries = "".join(
            f"""<li><strong>{esc(str(e.get('year','')))}</strong> {esc(e.get('text',''))}</li>"""
            for e in on_this_day[:5])
        on_this_day_html = f"""
  <section class="section" data-section="History" id="history">
    <h2 class="section-title" style="border-color:#8e24aa">On This Day in History</h2>
    <p class="brief-intro">{now.strftime('%d %B')} through the years, from Wikipedia.</p>
    <div class="history-band"><ul>{entries}</ul></div>
  </section>"""

    archive_html = ""
    if archive:
        days = []
        for day in archive[:30]:
            if not day.get("stories"):
                continue
            cards = brief_cards(day["stories"])
            days.append(f"""<details class="archive-day"><summary>{esc(day.get('edition',''))} · {len(cards)} briefs</summary><div class="brief-grid">{''.join(cards)}</div></details>""")
        if days:
            archive_html = f"""
  <section class="section" data-section="Archive" id="archive">
    <h2 class="section-title" style="border-color:#101828">Briefing Archive</h2>
    <p class="brief-intro">Previous Plutopress Verified Briefings, kept for readers who want to look back.</p>
    {''.join(days)}
  </section>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Plutopress — World news as it happens</title>
<meta name="description" content="Plutopress: world news headlines from trusted publishers, updated hourly. Every story links to its original source.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ccircle cx='50' cy='50' r='46' fill='%23b80000'/%3E%3Cellipse cx='50' cy='50' rx='20' ry='46' fill='none' stroke='white' stroke-width='6'/%3E%3Cpath d='M4 50h92M12 28h76M12 72h76' stroke='white' stroke-width='6' fill='none'/%3E%3C/svg%3E">
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#ffffff;color:#101828;
font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}}
a{{color:inherit}} .wrap{{max-width:1180px;margin:0 auto;padding:0 18px}}
.topbar{{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;
padding:10px 0;font-size:12.5px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:#667085;border-bottom:1px solid #eaecf0}}
.masthead{{text-align:center;padding:34px 0 20px}}
.logo{{display:flex;align-items:center;justify-content:center;gap:14px}}
.globe{{width:58px;height:58px;flex:0 0 auto;filter:drop-shadow(0 6px 14px rgba(184,0,0,.28))}}
.wordmark{{font-family:Georgia,"Times New Roman",serif;font-size:clamp(38px,8vw,68px);
font-weight:900;letter-spacing:-.015em;line-height:1}}
.wordmark .press{{color:#b80000}}
.tagline{{margin:12px auto 0;color:#475467;font-size:clamp(14px,2.5vw,17px);letter-spacing:.01em}}
.tagline::before,.tagline::after{{content:"";display:inline-block;width:44px;height:1px;background:#d0d5dd;vertical-align:middle;margin:0 14px}}
.ticker{{background:linear-gradient(90deg,#7a0000,#b80000 45%,#7a0000);color:#fff;overflow:hidden;white-space:nowrap;box-shadow:0 8px 24px rgba(184,0,0,.22)}}
.ticker-inner{{display:inline-block;padding:11px 0;animation:scroll 90s linear infinite;font-size:14.5px}}
.ticker a{{color:#fff;text-decoration:none;font-weight:600;margin:0 14px}}
.ticker .dot{{opacity:.7}} @keyframes scroll{{from{{transform:translateX(0)}}to{{transform:translateX(-50%)}}}}
nav{{position:sticky;top:0;background:rgba(255,255,255,.94);backdrop-filter:blur(14px);z-index:10;border-bottom:1px solid #eaecf0;
box-shadow:0 10px 30px rgba(16,24,40,.06)}}
.nav-row{{display:flex;gap:4px;overflow-x:auto;padding:8px 0;scrollbar-width:none}}
.nav-row::-webkit-scrollbar{{display:none}}
.nav-btn{{border:0;background:none;font:inherit;font-weight:700;font-size:15px;
padding:8px 12px;border-radius:999px;cursor:pointer;white-space:nowrap}}
.nav-btn:hover{{background:#f2f4f7}} .nav-btn.active{{background:#b80000;color:#fff;box-shadow:0 6px 16px rgba(184,0,0,.28)}}
.search-row{{display:flex;gap:10px;align-items:center;padding:16px 0 4px}}
.search-row input{{flex:1;font:inherit;padding:13px 18px;border:1px solid #d0d5dd;border-radius:999px;background:#fcfcfd;box-shadow:inset 0 1px 2px rgba(16,24,40,.04);outline:none}}
.search-row input:focus{{border-color:#b80000;box-shadow:0 0 0 4px rgba(184,0,0,.12);background:#fff}}
.updated{{color:#666;font-size:13px;white-space:nowrap}}
.hero{{display:grid;grid-template-columns:2fr 1fr;gap:26px;padding:22px 0 6px}}
.top-story{{background:linear-gradient(145deg,#16090b,#3d0505 58%,#7a0000);color:#fff;border-radius:26px;padding:34px;box-shadow:0 24px 50px rgba(61,5,5,.28);position:relative;overflow:hidden}}
.top-story::after{{content:"";position:absolute;right:-70px;top:-70px;width:230px;height:230px;border:1px solid rgba(255,255,255,.18);border-radius:50%;box-shadow:0 0 0 34px rgba(255,255,255,.035),0 0 0 72px rgba(255,255,255,.025)}}
.top-story .kicker{{color:#ffb3b3;position:relative;z-index:1;font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:13px;margin:0}}
.top-story h1{{font-family:Georgia,"Times New Roman",serif;font-size:clamp(28px,4.5vw,44px);
line-height:1.08;margin:12px 0;position:relative;z-index:1}} .top-story h1 a{{text-decoration:none}}
.top-story h1 a:hover{{text-decoration:underline}}
.top-story p{{font-size:17px;line-height:1.6;color:#f2dede;position:relative;z-index:1}}
.top-story .meta{{color:#e5caca}}
.top-story .read{{color:#fff;background:#b80000;padding:10px 16px;border-radius:999px;display:inline-block}}
.top-story .read:hover{{background:#d60000;text-decoration:none}}
.latest{{border:1px solid #eaecf0;border-radius:26px;padding:24px;background:#fcfcfd;box-shadow:0 14px 36px rgba(16,24,40,.06)}}
.latest h2{{margin:0 0 12px;font-size:18px;text-transform:uppercase;letter-spacing:.06em}}
.latest ol{{margin:0;padding-left:20px}} .latest li{{margin:0 0 12px;line-height:1.35}}
.latest a{{font-weight:650;text-decoration:none}} .latest a:hover{{text-decoration:underline}}
.latest span{{display:block;color:#777;font-size:12.5px;margin-top:2px}}
.section{{padding:34px 0 4px}} .section-title{{font-family:Georgia,serif;font-size:32px;letter-spacing:-.01em;
border-left:6px solid #b80000;padding-left:14px;margin:0 0 20px;display:flex;align-items:center;gap:18px}}
.section-title::after{{content:"";height:1px;background:#eaecf0;flex:1}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(265px,1fr));gap:18px}}
.card{{background:#fff;border:1px solid #eaecf0;border-radius:22px;overflow:hidden;
display:flex;flex-direction:column;box-shadow:0 8px 28px rgba(16,24,40,.06);transition:transform .22s ease,box-shadow .22s ease}}
.card:hover{{transform:translateY(-5px);box-shadow:0 20px 42px rgba(16,24,40,.13)}}
.tile{{height:82px;background-image:linear-gradient(135deg,rgba(255,255,255,.22),transparent 55%),radial-gradient(circle at 88% 12%,rgba(255,255,255,.35),transparent 34%);display:flex;align-items:flex-end;padding:12px 16px;color:#fff;
font-weight:800;letter-spacing:.06em;text-transform:uppercase;font-size:13px}}
.card-body{{padding:19px;display:flex;flex-direction:column;gap:8px;flex:1}}
.kicker{{margin:0;font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.08em}}
.card h3{{font-family:Georgia,"Times New Roman",serif;font-size:21px;line-height:1.25;margin:0}}
.card h3 a{{text-decoration:none}} .card h3 a:hover{{text-decoration:underline}}
.summary{{margin:0;color:#475467;line-height:1.5;font-size:15px}}
.meta{{margin:auto 0 0;color:#777;font-size:13px}}
.read{{font-weight:750;color:#b80000;text-decoration:none;font-size:14.5px}}
.read:hover{{text-decoration:underline}}
.weather-band{{background:linear-gradient(145deg,#eaf4fb,#f7fbff);border:1px solid #d6e9f7;border-radius:26px;padding:26px;margin:8px 0 30px;box-shadow:0 14px 36px rgba(2,119,189,.09)}}
.weather-now{{font-size:18px}} .days{{display:grid;
grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:12px}}
.day{{background:#fff;border:1px solid #e3eef7;border-radius:16px;padding:15px;box-shadow:0 6px 18px rgba(16,24,40,.05);display:flex;flex-direction:column;gap:5px}}
.day b{{font-size:19px}} .day small{{color:#0277bd}}
.no-results{{display:none;text-align:center;color:#666;padding:40px 0;font-size:17px}}
footer{{background:#101828;margin-top:56px;padding:42px 0 50px;color:#d0d5dd;line-height:1.65}}
footer .wrap{{max-width:1180px}}
footer .wordmark{{font-size:32px;color:#fff}}
.hidden{{display:none!important}}
.archive-day{{margin:14px 0;border:1px solid #e5e7eb;border-radius:14px;padding:14px 18px;background:#fff}}.archive-day summary{{cursor:pointer;font-weight:700;font-size:17px}}.archive-day .brief-grid{{margin-top:14px}}.trust{{margin:12px 0 4px;font-size:13px;font-weight:700;color:#475467}}.trust-bar{{height:8px;background:#f1f5f9;border-radius:99px;margin-top:6px;overflow:hidden}}.trust-bar i{{display:block;height:100%;background:linear-gradient(90deg,#f59e0b,#16a34a);border-radius:99px}}.timeline{{background:#fff7ed;border:1px solid #fed7aa;border-radius:12px;padding:10px 14px;margin:12px 0}}.timeline-title{{margin:0 0 6px;font-weight:800;color:#9a3412}}.timeline ul{{margin:0;padding-left:18px}}.timeline li{{margin:4px 0}}.audio-brief{{display:flex;align-items:center;gap:14px;flex-wrap:wrap;background:#101828;color:#fff;border-radius:16px;padding:14px 18px;margin:0 0 20px}}.audio-btn{{background:#b80000;color:#fff;border:0;border-radius:99px;padding:10px 20px;font-weight:800;cursor:pointer;font-size:15px}}.share-row{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:14px;font-size:13px;font-weight:700;color:#475467}}.share-btn{{border:1px solid #e5e7eb;background:#fff;border-radius:99px;padding:7px 14px;font-weight:700;cursor:pointer;font-size:13px}}.share-btn:hover{{background:#b80000;color:#fff;border-color:#b80000}}.history-band{{background:linear-gradient(145deg,#faf5ff,#fff);border:1px solid #e9d5ff;border-radius:20px;padding:20px 26px}}.history-band ul{{margin:0;padding-left:20px}}.history-band li{{margin:10px 0;font-size:16px;line-height:1.5}}.brief-intro{{color:#475467;font-size:16px;margin:-6px 0 20px}}
.brief-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:18px}}
.brief-card{{background:linear-gradient(160deg,#fff,#fff7f7);border:1px solid #f0dede;border-radius:22px;padding:22px;box-shadow:0 10px 30px rgba(184,0,0,.07)}}
.brief-card h3{{font-family:Georgia,serif;font-size:22px;line-height:1.25;margin:6px 0 10px}}
.brief-text{{color:#1d2939;line-height:1.65;font-size:15.5px}}
.brief-meta{{color:#475467;font-size:13.5px;line-height:1.55}}
.brief-card .meta a{{color:#b80000;font-weight:650;text-decoration:none}}
.brief-card .meta a:hover{{text-decoration:underline}}

.card-img-btn{{position:relative;display:block;width:100%;padding:0;border:0;background:#f2f4f7;cursor:pointer}}
.card-img{{display:block;width:100%;height:190px;object-fit:cover}}
.img-badge{{position:absolute;left:14px;bottom:14px;color:#fff;font-weight:800;font-size:11.5px;letter-spacing:.07em;text-transform:uppercase;padding:6px 10px;border-radius:999px;box-shadow:0 6px 16px rgba(0,0,0,.25)}}
.summary{{display:-webkit-box;-webkit-line-clamp:5;-webkit-box-orient:vertical;overflow:hidden}}
.card-actions{{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-top:4px}}
.read-btn{{font:inherit;font-weight:750;font-size:14px;color:#fff;background:#b80000;border:0;border-radius:999px;padding:8px 14px;cursor:pointer}}
.read-btn:hover{{background:#d60000}}
.modal-backdrop{{position:fixed;inset:0;background:rgba(16,24,40,.62);backdrop-filter:blur(6px);z-index:50;display:none;align-items:flex-end;justify-content:center}}
.modal-backdrop.open{{display:flex}}
.modal{{background:#fff;width:min(760px,100%);max-height:92vh;overflow:auto;border-radius:26px 26px 0 0;box-shadow:0 -20px 60px rgba(0,0,0,.3)}}
@media(min-width:700px){{.modal-backdrop{{align-items:center;padding:24px}}.modal{{border-radius:26px}}}}
.modal img.hero-img{{width:100%;height:min(360px,45vh);object-fit:cover;display:block}}
.modal-body{{padding:26px 28px 32px}}
.modal .kicker{{color:#b80000}}
.modal h2{{font-family:Georgia,serif;font-size:clamp(26px,4.5vw,38px);line-height:1.15;margin:8px 0 12px}}
.modal .full-summary{{font-size:17.5px;line-height:1.7;color:#344054}}
.modal-close{{position:sticky;top:14px;float:right;margin:14px 14px 0 0;width:40px;height:40px;border-radius:50%;border:0;background:rgba(16,24,40,.82);color:#fff;font-size:20px;cursor:pointer;z-index:2}}
.modal .read{{display:inline-block;background:#b80000;color:#fff;padding:12px 18px;border-radius:999px;margin-top:14px}}
.modal .read:hover{{background:#d60000;text-decoration:none}}

@media(max-width:820px){{.hero{{grid-template-columns:1fr}}.updated{{display:none}}}}
</style>
</head>
<body>
<div class="wrap topbar"><span>{esc(updated)}</span></div>
<header class="wrap masthead">
  <div class="logo">
    <svg class="globe" viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46" fill="#b80000"/><ellipse cx="50" cy="50" rx="20" ry="46" fill="none" stroke="#fff" stroke-width="5"/><path d="M4 50h92M12 28h76M12 72h76" stroke="#fff" stroke-width="5" fill="none"/></svg>
    <div class="wordmark">PLUTO<span class="press">PRESS</span></div>
  </div>
  <p class="tagline">World news as it happens — every section, all day, every day.</p>
</header>
<div class="ticker" aria-label="Breaking headlines"><div class="ticker-inner">{ticker}{ticker}</div></div>
<nav><div class="wrap nav-row">
  <button class="nav-btn active" data-filter="All">All</button>{nav}
</div></nav>
<main class="wrap">
  <div class="search-row">
    <input id="search" type="search" placeholder="Search headlines or sources…" aria-label="Search headlines">
    <span class="updated">Last updated {esc(updated)}</span>
  </div>

  <div class="hero" id="hero">
    <article class="top-story">
      <p class="kicker">Top story · {esc(top['category'])}</p>
      <h1><a href="{esc(top['link'])}" target="_blank" rel="noopener noreferrer">{esc(top['title'])}</a></h1>
      <p>{esc(top['summary'])}</p>
      <p class="meta">{esc(top['source'])}{' · ' + time_ago(top['published'], now) if top['published'] else ''}</p>
      <p><a class="read" href="{esc(top['link'])}" target="_blank" rel="noopener noreferrer">Read the full story at {esc(top['source'])} →</a></p>
    </article>
    <aside class="latest"><h2>Latest headlines</h2><ol>{latest_html}</ol></aside>
  </div>

  {briefing_html}
  {on_this_day_html}
  {archive_html}

  {''.join(sections)}


  <p class="no-results" id="noResults">No headlines match your search. Try another word, or choose “All”.</p>
</main>
<footer><div class="wrap">
  <div class="wordmark">PLUTO<span class="press">PRESS</span></div>
  <p>Plutopress gathers headlines from trusted publishers around the world and
  links you to the original article. Headlines and summaries belong to their publishers;
  Plutopress does not copy full articles.</p>
  <p>© {now.year} Plutopress · plutopress.news · Updated hourly · Last updated {esc(updated)}</p>
</div></footer>
<div class="modal-backdrop" id="modalBackdrop" role="dialog" aria-modal="true" aria-labelledby="modalTitle">
  <article class="modal">
    <button class="modal-close" id="modalClose" aria-label="Close">×</button>
    <img class="hero-img" id="modalImg" alt="" referrerpolicy="no-referrer">
    <div class="modal-body">
      <p class="kicker" id="modalKicker"></p>
      <h2 id="modalTitle"></h2>
      <p class="meta" id="modalMeta"></p>
      <p class="full-summary" id="modalSummary"></p>
      <a class="read" id="modalLink" href="#" target="_blank" rel="noopener noreferrer">Read the full story at the original publisher →</a>
      <p class="meta">Summary and photo via the publisher's news feed. Full article © its publisher.</p>
    </div>
  </article>
</div>
<script>
const buttons=[...document.querySelectorAll('.nav-btn')];
const cards=[...document.querySelectorAll('.card')];
const sections=[...document.querySelectorAll('.section')];
const search=document.getElementById('search');
const hero=document.getElementById('hero');
const noResults=document.getElementById('noResults');
let filter='All';
function apply(){{
  const q=search.value.trim().toLowerCase();
  let visible=0;
  cards.forEach(c=>{{
    const ok=(filter==='All'||c.dataset.category===filter)&&(!q||c.dataset.search.includes(q));
    c.classList.toggle('hidden',!ok); if(ok)visible++;
  }});
  sections.forEach(s=>{{
    const cat=s.dataset.section;
    const hasCards=[...s.querySelectorAll('.card')].some(c=>!c.classList.contains('hidden'));
    const showWeather=false;
    const briefCards=[...s.querySelectorAll('.brief-card')];
    briefCards.forEach(c=>c.classList.toggle('hidden',!!q&&!c.dataset.search.includes(q)));
    const showBriefing=cat==='Briefing'&&(filter==='All'||filter==='Briefing')&&briefCards.some(c=>!c.classList.contains('hidden'));
    s.classList.toggle('hidden',!(hasCards||showWeather||showBriefing));
  }});
  hero.classList.toggle('hidden',filter!=='All'||!!q);
  noResults.style.display=(visible===0&&filter!=='Briefing'&&!document.querySelector('.brief-card:not(.hidden)'))?'block':'none';
}}
buttons.forEach(b=>b.addEventListener('click',()=>{{
  buttons.forEach(x=>x.classList.remove('active')); b.classList.add('active');
  filter=b.dataset.filter; apply();
  window.scrollTo({{top:0,behavior:'smooth'}});
}}));
search.addEventListener('input',apply);
document.querySelectorAll('.share-btn').forEach(btn=>btn.addEventListener('click',async()=>{{
  const row=btn.closest('.share-row');const headline=row.dataset.headline;
  const url='https://plutopress.news/#briefing';
  const text=headline+' — Plutopress Verified Briefing';
  const kind=btn.dataset.share;
  if(kind==='whatsapp')window.open('https://wa.me/?text='+encodeURIComponent(text+' '+url),'_blank');
  else if(kind==='facebook')window.open('https://www.facebook.com/sharer/sharer.php?u='+encodeURIComponent(url)+'&quote='+encodeURIComponent(text),'_blank');
  else if(kind==='x')window.open('https://twitter.com/intent/tweet?text='+encodeURIComponent(text)+'&url='+encodeURIComponent(url),'_blank');
  else if(kind==='copy'){{try{{await navigator.clipboard.writeText(text+' '+url);btn.textContent='Copied ✓';setTimeout(()=>btn.textContent='Copy link',2000);}}catch(e){{prompt('Copy this link:',url);}}}}
}}));
const backdrop=document.getElementById('modalBackdrop');
function openStory(card){{
  document.getElementById('modalKicker').textContent=card.dataset.category;
  document.getElementById('modalTitle').textContent=card.dataset.title;
  document.getElementById('modalMeta').textContent=card.dataset.source+(card.dataset.when?' · '+card.dataset.when:'');
  document.getElementById('modalSummary').textContent=card.dataset.summary||'Open the full story at the original publisher for the details.';
  const link=document.getElementById('modalLink');
  link.href=card.dataset.link;
  link.textContent='Read the full story at '+card.dataset.source+' →';
  const img=document.getElementById('modalImg');
  if(card.dataset.image){{img.src=card.dataset.image;img.style.display='block';}}else{{img.removeAttribute('src');img.style.display='none';}}
  backdrop.classList.add('open');document.body.style.overflow='hidden';
}}
function closeStory(){{backdrop.classList.remove('open');document.body.style.overflow='';}}
cards.forEach(c=>{{
  c.querySelectorAll('.open-story,.open-story-btn,.card-img-btn').forEach(el=>el.addEventListener('click',e=>{{e.preventDefault();openStory(c);}}));
}});
document.getElementById('modalClose').addEventListener('click',closeStory);
backdrop.addEventListener('click',e=>{{if(e.target===backdrop)closeStory();}});
document.addEventListener('keydown',e=>{{if(e.key==='Escape')closeStory();}});

</script>
</body>
</html>
"""



def fetch_on_this_day(now):
    try:
        url = f"https://api.wikimedia.org/feed/v1/wikipedia/en/onthisday/selected/{now.month:02d}/{now.day:02d}"
        req = urllib.request.Request(url, headers={"User-Agent": "Plutopress/1.0 (plutopress.news)"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [{"year": e.get("year"), "text": e.get("text", "")} for e in data.get("selected", []) if e.get("text")]
    except Exception as exc:
        print(f"  ! on-this-day failed: {exc}", file=sys.stderr)
        return []

def main():
    now = datetime.now(timezone.utc)
    print(f"Building Plutopress at {now.isoformat()} …")
    stories_by_cat, report = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(fetch_category, cat, FEEDS[cat])
                   for cat in CATEGORIES if FEEDS[cat]]
        for fut in concurrent.futures.as_completed(futures):
            cat, stories, rep = fut.result()
            stories_by_cat[cat] = stories
            report.extend(rep)

    for cat, source, url, count, error in sorted(report):
        if error:
            print(f"  ✗ {cat:13} {source:24} {error}  ({url})")
        else:
            print(f"  ✓ {cat:13} {source:24} {count} stories")

    for cat in CATEGORIES:
        if not stories_by_cat.get(cat):
            print(f"  ! {cat}: no live stories — using publisher fallback links")
            stories_by_cat[cat] = fallback_stories(cat)

    weather = {"ok": False}

    enrich_images(stories_by_cat)
    briefing = None
    briefing_path = ROOT / "briefing.json"
    if briefing_path.exists():
        try:
            briefing = json.loads(briefing_path.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"  ! briefing.json unreadable: {exc}", file=sys.stderr)
    archive = None
    archive_path = ROOT / "briefing-archive.json"
    if archive_path.exists():
        try:
            archive = json.loads(archive_path.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"  ! briefing-archive.json unreadable: {exc}", file=sys.stderr)
    page = render(stories_by_cat, weather, now, briefing, archive, fetch_on_this_day(now))
    (ROOT / "index.html").write_text(page, encoding="utf-8")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    (dist / "index.html").write_text(page, encoding="utf-8")
    audio = ROOT / "briefing-audio.mp3"
    if audio.exists():
        shutil.copyfile(audio, dist / "briefing-audio.mp3")
    menus = ROOT / "menus"
    if menus.exists():
        shutil.copytree(menus, dist / "menus", dirs_exist_ok=True)
    cname = ROOT / "CNAME"
    if cname.exists():
        shutil.copyfile(cname, dist / "CNAME")
    else:
        (dist / "CNAME").write_text(DOMAIN + "\n", encoding="utf-8")

    total = sum(len(v) for v in stories_by_cat.values())
    print(f"Done: {total} stories across {len(CATEGORIES)} categories → "
          f"index.html and dist/index.html ({len(page.encode('utf-8')):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Plutopress builder
