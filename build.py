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
    "Malta": [
        ("Times of Malta", "https://rss.timesofmalta.com/", "https://timesofmalta.com"),
        ("MaltaToday", "https://www.maltatoday.com.mt/rss", "https://www.maltatoday.com.mt"),
        ("The Malta Independent", "https://www.independent.com.mt/rss", "https://www.independent.com.mt"),
    ],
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
    # Weather has no RSS here: it is filled from Open-Meteo below.
    "Weather": [],
}

CATEGORIES = list(FEEDS.keys())

CATEGORY_COLOURS = {
    "Malta": "#b80000", "World": "#0b3d91", "Politics": "#5b2d8e",
    "Business": "#0f6b4f", "Technology": "#0057b8", "Sport": "#e07b00",
    "Entertainment": "#c2185b", "Health": "#00838f", "Science": "#33691e",
    "Lifestyle": "#8e24aa", "Weather": "#0277bd",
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
        summary = clean_text(child_text(item, ("description", "summary", "subtitle")), 220)
        date_raw = child_text(item, ("pubdate", "published", "updated", "date"))
        if title and link.startswith("http"):
            stories.append({
                "title": title, "link": link, "summary": summary,
                "source": source, "category": category,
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
            "source": source, "category": category, "published": None,
        })
    if not out:
        out.append({
            "title": f"Latest {category} news",
            "link": "https://www.bbc.com/news",
            "summary": "Tap to read the latest headlines on the original portal.",
            "source": "BBC News", "category": category, "published": None,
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
    return f"""<article class="card" data-category="{esc(s['category'])}"
      data-search="{esc((s['title'] + ' ' + s['source'] + ' ' + s['category']).lower())}">
      <div class="tile" style="background:{colour}"><span>{esc(s['category'])}</span></div>
      <div class="card-body">
        <p class="kicker" style="color:{colour}">{esc(s['category'])}</p>
        <h3><a href="{esc(s['link'])}" target="_blank" rel="noopener noreferrer">{esc(s['title'])}</a></h3>
        {summary}
        <p class="meta">{meta}</p>
        <a class="read" href="{esc(s['link'])}" target="_blank" rel="noopener noreferrer">Read at {esc(s['source'])} →</a>
      </div>
    </article>"""


def render(stories_by_cat, weather, now):
    all_stories = [s for cat in CATEGORIES for s in stories_by_cat[cat]]
    dated = [s for s in all_stories if s["published"]]
    latest = sorted(dated, key=lambda s: s["published"], reverse=True)[:10] or all_stories[:10]
    malta_live = [s for s in stories_by_cat["Malta"] if s["published"]]
    top = (malta_live or latest or all_stories)[0]
    ticker_items = latest[:8]

    updated = now.strftime("%A %d %B %Y · %H:%M UTC")
    weather_chip = (f"Valletta {weather['temp']}°C · {esc(weather['desc'])}"
                    if weather["ok"] else "Valletta weather")

    nav = "".join(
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
        if cat == "Weather":
            continue
        cards = "\n".join(card_html(s, now) for s in stories_by_cat[cat])
        sections.append(f"""
    <section class="section" data-section="{esc(cat)}">
      <h2 class="section-title" style="border-color:{CATEGORY_COLOURS[cat]}">{esc(cat)}</h2>
      <div class="grid">{cards}</div>
    </section>""")

    if weather["ok"]:
        day_cards = "".join(
            f"""<div class="day"><strong>{esc(d['label'])}</strong><span>{esc(d['desc'])}</span>
            <b>{d['max']}° / {d['min']}°</b>
            <small>{('Rain ' + str(d['rain']) + '%') if d['rain'] is not None else ''}</small></div>"""
            for d in weather["days"])
        weather_body = f"""
      <p class="weather-now">Valletta now: <strong>{weather['temp']}°C</strong> · {esc(weather['desc'])}
      · Humidity {weather['humidity']}% · Wind {weather['wind']} km/h</p>
      <div class="days">{day_cards}</div>
      <p class="meta">Forecast: {esc(weather["source"])} · <a href="{esc(weather["source_url"])}" target="_blank" rel="noopener noreferrer">{esc(weather["source_url"])}</a></p>"""
    else:
        weather_body = '<p class="weather-now">Valletta forecast is temporarily unavailable. It will return on the next hourly update.</p>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Plutopress — World news as it happens</title>
<meta name="description" content="Plutopress: Malta and world news headlines from trusted publishers, updated hourly. Every story links to its original source.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ccircle cx='50' cy='50' r='46' fill='%23b80000'/%3E%3Cellipse cx='50' cy='50' rx='20' ry='46' fill='none' stroke='white' stroke-width='6'/%3E%3Cpath d='M4 50h92M12 28h76M12 72h76' stroke='white' stroke-width='6' fill='none'/%3E%3C/svg%3E">
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#ffffff;color:#141414;
font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}}
a{{color:inherit}} .wrap{{max-width:1180px;margin:0 auto;padding:0 18px}}
.topbar{{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;
padding:10px 0;font-size:13px;color:#555;border-bottom:1px solid #eee}}
.masthead{{text-align:center;padding:26px 0 14px}}
.logo{{display:flex;align-items:center;justify-content:center;gap:14px}}
.globe{{width:54px;height:54px;flex:0 0 auto}}
.wordmark{{font-family:Georgia,"Times New Roman",serif;font-size:clamp(38px,8vw,68px);
font-weight:900;letter-spacing:.02em;line-height:1}}
.wordmark .press{{color:#b80000}}
.tagline{{margin:8px 0 0;color:#444;font-size:clamp(14px,2.5vw,18px)}}
.ticker{{background:#b80000;color:#fff;overflow:hidden;white-space:nowrap}}
.ticker-inner{{display:inline-block;padding:9px 0;animation:scroll 90s linear infinite}}
.ticker a{{color:#fff;text-decoration:none;font-weight:600;margin:0 14px}}
.ticker .dot{{opacity:.7}} @keyframes scroll{{from{{transform:translateX(0)}}to{{transform:translateX(-50%)}}}}
nav{{position:sticky;top:0;background:#fff;z-index:10;border-bottom:2px solid #141414;
box-shadow:0 2px 10px rgba(0,0,0,.05)}}
.nav-row{{display:flex;gap:4px;overflow-x:auto;padding:8px 0;scrollbar-width:none}}
.nav-row::-webkit-scrollbar{{display:none}}
.nav-btn{{border:0;background:none;font:inherit;font-weight:700;font-size:15px;
padding:8px 12px;border-radius:999px;cursor:pointer;white-space:nowrap}}
.nav-btn:hover{{background:#f3f3f3}} .nav-btn.active{{background:#141414;color:#fff}}
.search-row{{display:flex;gap:10px;align-items:center;padding:16px 0 4px}}
.search-row input{{flex:1;font:inherit;padding:12px 16px;border:1px solid #ccc;border-radius:999px}}
.updated{{color:#666;font-size:13px;white-space:nowrap}}
.hero{{display:grid;grid-template-columns:2fr 1fr;gap:26px;padding:22px 0 6px}}
.top-story{{background:#fff7f7;border:1px solid #f0dede;border-radius:20px;padding:26px}}
.top-story .kicker{{color:#b80000;font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:13px;margin:0}}
.top-story h1{{font-family:Georgia,"Times New Roman",serif;font-size:clamp(28px,4.5vw,44px);
line-height:1.12;margin:10px 0}} .top-story h1 a{{text-decoration:none}}
.top-story h1 a:hover{{text-decoration:underline}}
.top-story p{{font-size:17px;line-height:1.55;color:#333}}
.latest{{border:1px solid #e7e7e7;border-radius:20px;padding:20px}}
.latest h2{{margin:0 0 12px;font-size:18px;text-transform:uppercase;letter-spacing:.06em}}
.latest ol{{margin:0;padding-left:20px}} .latest li{{margin:0 0 12px;line-height:1.35}}
.latest a{{font-weight:650;text-decoration:none}} .latest a:hover{{text-decoration:underline}}
.latest span{{display:block;color:#777;font-size:12.5px;margin-top:2px}}
.section{{padding:26px 0 4px}} .section-title{{font-family:Georgia,serif;font-size:30px;
border-left:6px solid #b80000;padding-left:12px;margin:0 0 18px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(265px,1fr));gap:18px}}
.card{{background:#fff;border:1px solid #e7e7e7;border-radius:18px;overflow:hidden;
display:flex;flex-direction:column;box-shadow:0 2px 10px rgba(0,0,0,.04)}}
.tile{{height:74px;display:flex;align-items:flex-end;padding:12px 16px;color:#fff;
font-weight:800;letter-spacing:.06em;text-transform:uppercase;font-size:13px}}
.card-body{{padding:16px;display:flex;flex-direction:column;gap:8px;flex:1}}
.kicker{{margin:0;font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.08em}}
.card h3{{font-family:Georgia,"Times New Roman",serif;font-size:21px;line-height:1.25;margin:0}}
.card h3 a{{text-decoration:none}} .card h3 a:hover{{text-decoration:underline}}
.summary{{margin:0;color:#444;line-height:1.5;font-size:15px}}
.meta{{margin:auto 0 0;color:#777;font-size:13px}}
.read{{font-weight:750;color:#b80000;text-decoration:none;font-size:14.5px}}
.read:hover{{text-decoration:underline}}
.weather-band{{background:#eaf4fb;border-radius:20px;padding:24px;margin:30px 0}}
.weather-now{{font-size:18px}} .days{{display:grid;
grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:12px}}
.day{{background:#fff;border-radius:14px;padding:14px;display:flex;flex-direction:column;gap:5px}}
.day b{{font-size:19px}} .day small{{color:#0277bd}}
.no-results{{display:none;text-align:center;color:#666;padding:40px 0;font-size:17px}}
footer{{border-top:2px solid #141414;margin-top:44px;padding:28px 0 44px;color:#555;line-height:1.6}}
footer .wordmark{{font-size:30px;color:#141414}}
.hidden{{display:none!important}}
@media(max-width:820px){{.hero{{grid-template-columns:1fr}}.updated{{display:none}}}}
</style>
</head>
<body>
<div class="wrap topbar"><span>{esc(updated)}</span><span>{weather_chip}</span></div>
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

  {''.join(sections)}

  <section class="section" data-section="Weather">
    <h2 class="section-title" style="border-color:{CATEGORY_COLOURS['Weather']}">Weather</h2>
    <div class="weather-band">{weather_body}</div>
  </section>

  <p class="no-results" id="noResults">No headlines match your search. Try another word, or choose “All”.</p>
</main>
<footer><div class="wrap">
  <div class="wordmark">PLUTO<span class="press">PRESS</span></div>
  <p>Plutopress gathers headlines from trusted publishers around Malta and the world and
  links you to the original article. Headlines and summaries belong to their publishers;
  Plutopress does not copy full articles.</p>
  <p>© {now.year} Plutopress · plutopress.news · Updated hourly · Last updated {esc(updated)}</p>
</div></footer>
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
    const showWeather=cat==='Weather'&&!q&&(filter==='All'||filter==='Weather');
    s.classList.toggle('hidden',!(hasCards||showWeather));
  }});
  hero.classList.toggle('hidden',filter!=='All'||!!q);
  noResults.style.display=(visible===0&&filter!=='Weather')?'block':'none';
}}
buttons.forEach(b=>b.addEventListener('click',()=>{{
  buttons.forEach(x=>x.classList.remove('active')); b.classList.add('active');
  filter=b.dataset.filter; apply();
  window.scrollTo({{top:0,behavior:'smooth'}});
}}));
search.addEventListener('input',apply);
</script>
</body>
</html>
"""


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
    stories_by_cat["Weather"] = []

    for cat, source, url, count, error in sorted(report):
        if error:
            print(f"  ✗ {cat:13} {source:24} {error}  ({url})")
        else:
            print(f"  ✓ {cat:13} {source:24} {count} stories")

    for cat in CATEGORIES:
        if cat != "Weather" and not stories_by_cat.get(cat):
            print(f"  ! {cat}: no live stories — using publisher fallback links")
            stories_by_cat[cat] = fallback_stories(cat)

    weather = fetch_weather()
    print(f"  {'✓' if weather['ok'] else '✗'} Weather       {weather['source']} Valletta")

    page = render(stories_by_cat, weather, now)
    (ROOT / "index.html").write_text(page, encoding="utf-8")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    (dist / "index.html").write_text(page, encoding="utf-8")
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
