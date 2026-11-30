"""Personalised morning brief: weather + headlines + farm context -> today's plan.

The brief is what a farmer reads first thing in the morning. It blends:
  * local weather and a spray-window verdict (Open-Meteo)
  * live agri-headlines for their region (news_service)
  * their recent diagnoses and marketplace activity
and asks the LLM to pick the headlines that matter to *this* farmer, explain
why, and propose three focus tasks for the day. A deterministic rule-based
brief is always available when the LLM is offline.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json

from cachetools import TTLCache
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ROLE_BUYER, Diagnosis, Listing, User
from app.services import llm_service, news_service, weather_service
from app.services.rag_service import SEED_KNOWLEDGE

_cache: TTLCache = TTLCache(maxsize=1024, ttl=settings.briefing_cache_ttl_seconds)


def _cache_key(user: User) -> str:
    sig = "|".join(
        str(x)
        for x in (
            user.id, user.role, user.location, user.country, user.primary_crops,
            user.livestock, dt.datetime.now(dt.timezone.utc).date(),
        )
    )
    return hashlib.sha1(sig.encode()).hexdigest()


def _context(db: Session, user: User) -> dict:
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=21)
    recent = (
        db.query(Diagnosis)
        .filter(Diagnosis.user_id == user.id)
        .order_by(Diagnosis.created_at.desc())
        .limit(5)
        .all()
    )
    recent_issues = [
        d.disease_name
        for d in recent
        if "healthy" not in d.disease_name.lower()
        and "inconclusive" not in d.disease_name.lower()
        and (d.created_at.replace(tzinfo=dt.timezone.utc) if d.created_at.tzinfo is None else d.created_at) >= since
    ][:3]
    wanted = "sell" if user.role == ROLE_BUYER else "buy"
    matches = (
        db.query(Listing)
        .filter(Listing.status == "active", Listing.listing_type == wanted, Listing.seller_id != user.id)
        .count()
    )
    return {"recent_issues": recent_issues, "market_matches": matches}


def _crops(user: User) -> list[str]:
    return [c.strip() for c in (user.primary_crops or "").split(",") if c.strip()]


def _rule_based(user: User, weather: dict | None, articles: list[dict], ctx: dict) -> dict:
    crops = _crops(user)
    crop_txt = ", ".join(crops[:3]) if crops else "your farm"
    focus: list[str] = []
    headline = f"Here's what matters for {crop_txt} today."
    if weather:
        sw = weather["spray_window"]
        cur = weather["current"]
        headline = (
            f"{cur['condition']} and {round(cur['temp_c'] or 0)}°C in "
            f"{weather['location'].split(',')[0]} — {sw['label'].lower()}."
        )
        focus.append(
            "Spray or apply fertiliser this morning while it's dry and calm."
            if sw["ok"]
            else f"{sw['label']}: {sw['reason']}"
        )
        if (weather["current"].get("humidity") or 0) >= 85:
            focus.append("High humidity favours fungal disease — scout leaves for new spots.")
    if ctx["recent_issues"]:
        focus.append(f"Re-check plants treated for {ctx['recent_issues'][0]} and log progress.")
    if user.role == ROLE_BUYER:
        focus.append(
            f"Review {ctx['market_matches']} fresh farmer offers in the marketplace."
            if ctx["market_matches"]
            else "Post a buy request so farmers can find you."
        )
    elif ctx["market_matches"]:
        focus.append(f"{ctx['market_matches']} buyers are looking for produce — check the market.")
    else:
        focus.append("Walk your plots and scout for pests, disease and moisture stress.")
    focus = list(dict.fromkeys(focus))[:3]
    while len(focus) < 3:
        extra = [
            "Record today's inputs and costs so advice gets sharper over time.",
            "Check soil moisture before irrigating.",
        ][len(focus) % 2]
        if extra in focus:
            break
        focus.append(extra)

    local_first = sorted(articles, key=lambda a: 0 if a.get("scope") == "local" else 1)
    highlights = [
        {**a, "why_it_matters": "Relevant to farming in your region." if a.get("scope") == "local"
         else "A wider market trend worth watching."}
        for a in local_first[:3]
        if a.get("url")
    ]
    tip = SEED_KNOWLEDGE[dt.date.today().toordinal() % len(SEED_KNOWLEDGE)]
    return {"headline": headline, "highlights": highlights, "focus_today": focus, "farm_tip": tip}


def _ai_brief(user: User, weather: dict | None, articles: list[dict], ctx: dict) -> dict:
    listing = [
        {"i": i, "title": a["title"], "source": a.get("source"), "scope": a.get("scope")}
        for i, a in enumerate(articles[:12])
    ]
    weather_txt = "unavailable"
    if weather:
        c = weather["current"]
        d0 = weather["daily"][0] if weather["daily"] else {}
        weather_txt = (
            f"{weather['location']}: now {c['condition']}, {c['temp_c']}°C, humidity {c['humidity']}%, "
            f"wind {c['wind_kmh']} km/h; today {d0.get('min_c')}-{d0.get('max_c')}°C, "
            f"rain chance {d0.get('rain_chance')}%. Spray window: {weather['spray_window']['label']}."
        )
    role = "buyer/trader" if user.role == ROLE_BUYER else "farmer/producer"
    prompt = (
        "You write a short MORNING BRIEF for an agricultural app user. Be specific, warm and practical. "
        "Respond ONLY as JSON with keys:\n"
        '  "headline": one sentence (max 22 words) on what matters most for them today,\n'
        '  "highlights": array of up to 3 objects {"i": <article index>, "why_it_matters": '
        "<max 18 words linking the story to their crops, role or region>} — choose the most relevant "
        "articles, skip irrelevant ones,\n"
        '  "focus_today": array of exactly 3 short imperative tasks (max 14 words each) for today, '
        "using the weather, season and their recent issues,\n"
        '  "farm_tip": one practical tip (max 28 words).\n\n'
        f"USER ({role}): {user.profile_summary()}\n"
        f"RECENT CROP/ANIMAL ISSUES: {ctx['recent_issues'] or 'none'}\n"
        f"MARKET: {ctx['market_matches']} open {'farmer offers' if user.role == ROLE_BUYER else 'buyer requests'}\n"
        f"WEATHER: {weather_txt}\n"
        f"DATE: {dt.date.today().strftime('%A %d %B %Y')}\n"
        f"ARTICLES: {json.dumps(listing, ensure_ascii=False)}"
    )
    ai = llm_service.json_completion(
        [
            {"role": "system", "content": "You return only valid JSON. Never use emojis."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.4,
    )
    if not ai or not ai.get("headline"):
        return {}
    highlights = []
    for h in ai.get("highlights") or []:
        try:
            idx = int(h.get("i"))
        except (TypeError, ValueError, AttributeError):
            continue
        if 0 <= idx < len(articles) and all(x["title"] != articles[idx]["title"] for x in highlights):
            highlights.append({**articles[idx], "why_it_matters": str(h.get("why_it_matters") or "")})
    focus = [str(x) for x in (ai.get("focus_today") or []) if x][:3]
    return {
        "headline": str(ai["headline"]),
        "highlights": highlights[:3],
        "focus_today": focus,
        "farm_tip": str(ai.get("farm_tip") or ""),
    }


def get_briefing(db: Session, user: User, refresh: bool = False) -> dict:
    key = _cache_key(user)
    if not refresh and key in _cache:
        return {**_cache[key], "cached": True}

    loc = user.location or user.country
    weather = weather_service.get_weather(loc) if loc else None
    articles, _ = news_service.get_news(loc)
    ctx = _context(db, user)

    base = _rule_based(user, weather, articles, ctx)
    ai = _ai_brief(user, weather, articles, ctx) if settings.groq_enabled else {}
    brief = {
        "headline": ai.get("headline") or base["headline"],
        "highlights": ai.get("highlights") or base["highlights"],
        "focus_today": ai.get("focus_today") or base["focus_today"],
        "farm_tip": ai.get("farm_tip") or base["farm_tip"],
    }
    result = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "location": loc,
        "weather": weather,
        **brief,
        "market_matches": ctx["market_matches"],
        "recent_issues": ctx["recent_issues"],
        "articles": articles[:12],
        "generated_by": f"groq:{llm_service.active_model()}" if ai else "rule-based",
        "cached": False,
    }
    _cache[key] = result
    return result
