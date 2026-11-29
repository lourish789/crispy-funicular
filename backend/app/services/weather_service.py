"""Farm weather via Open-Meteo (free, no API key) with TTL caching.

Returns current conditions, a 3-day outlook, and a farm-specific spray-window
verdict (rain + wind decide whether pesticide/fungicide spraying is sensible).
"""
from __future__ import annotations

import httpx
from cachetools import TTLCache

from app.config import settings

_cache: TTLCache = TTLCache(maxsize=256, ttl=settings.weather_cache_ttl_seconds)
_geo_cache: TTLCache = TTLCache(maxsize=512, ttl=7 * 24 * 3600)

# WMO weather interpretation codes -> (label, icon key used by the frontend)
_WMO = {
    0: ("Clear sky", "sun"),
    1: ("Mainly clear", "sun"),
    2: ("Partly cloudy", "cloud-sun"),
    3: ("Overcast", "cloud"),
    45: ("Fog", "fog"),
    48: ("Rime fog", "fog"),
    51: ("Light drizzle", "drizzle"),
    53: ("Drizzle", "drizzle"),
    55: ("Heavy drizzle", "drizzle"),
    61: ("Light rain", "rain"),
    63: ("Rain", "rain"),
    65: ("Heavy rain", "rain"),
    66: ("Freezing rain", "rain"),
    67: ("Freezing rain", "rain"),
    71: ("Light snow", "snow"),
    73: ("Snow", "snow"),
    75: ("Heavy snow", "snow"),
    80: ("Rain showers", "rain"),
    81: ("Rain showers", "rain"),
    82: ("Violent showers", "storm"),
    95: ("Thunderstorm", "storm"),
    96: ("Thunderstorm, hail", "storm"),
    99: ("Thunderstorm, hail", "storm"),
}


def describe(code: int | None) -> tuple[str, str]:
    return _WMO.get(int(code) if code is not None else -1, ("Unknown", "cloud"))


def _geocode(location: str) -> dict | None:
    key = location.lower().strip()
    if key in _geo_cache:
        return _geo_cache[key]
    # "Ibadan, Oyo, Nigeria" -> try the full string, then the first segment.
    parts = [p.strip() for p in location.split(",") if p.strip()]
    tries = [location.strip()] + ([parts[0]] if len(parts) > 1 else [])
    country_hint = parts[-1].lower() if len(parts) > 1 else ""
    for name in tries:
        try:
            resp = httpx.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": name, "count": 5, "language": "en"},
                timeout=6,
            )
            resp.raise_for_status()
            results = resp.json().get("results") or []
        except Exception:
            continue
        if not results:
            continue
        best = results[0]
        if country_hint:  # prefer a match in the stated country
            for r in results:
                if country_hint in (r.get("country") or "").lower():
                    best = r
                    break
        geo = {
            "name": best.get("name"),
            "region": best.get("admin1"),
            "country": best.get("country"),
            "latitude": best["latitude"],
            "longitude": best["longitude"],
        }
        _geo_cache[key] = geo
        return geo
    return None


def _spray_window(rain_prob: float | None, wind_kmh: float | None, precip_now: float | None) -> dict:
    rain_prob = rain_prob or 0
    wind_kmh = wind_kmh or 0
    if (precip_now or 0) > 0.2 or rain_prob >= 60:
        return {"ok": False, "label": "Hold off spraying",
                "reason": f"Rain is likely ({int(rain_prob)}%) and would wash chemicals off."}
    if wind_kmh > 15:
        return {"ok": False, "label": "Too windy to spray",
                "reason": f"Wind at {round(wind_kmh)} km/h causes drift; wait for calmer air."}
    if rain_prob >= 35:
        return {"ok": True, "label": "Spray early",
                "reason": f"{int(rain_prob)}% chance of rain later — spray in the morning."}
    return {"ok": True, "label": "Good spray window",
            "reason": "Dry with light wind — a good day for spraying and field work."}


def get_weather(location: str | None) -> dict | None:
    """Return a weather summary for `location`, or None if unavailable."""
    if not settings.weather_enabled or not location or not location.strip():
        return None
    key = location.lower().strip()
    if key in _cache:
        return _cache[key]
    geo = _geocode(location)
    if not geo:
        return None
    try:
        resp = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": geo["latitude"],
                "longitude": geo["longitude"],
                "current": "temperature_2m,relative_humidity_2m,precipitation,"
                "weather_code,wind_speed_10m,is_day",
                "daily": "temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,precipitation_sum,weather_code",
                "timezone": "auto",
                "forecast_days": 4,
            },
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return None

    cur = data.get("current") or {}
    daily = data.get("daily") or {}
    label, icon = describe(cur.get("weather_code"))
    days = []
    for i, day in enumerate(daily.get("time") or []):
        d_label, d_icon = describe((daily.get("weather_code") or [None])[i])
        days.append(
            {
                "date": day,
                "min_c": (daily.get("temperature_2m_min") or [None])[i],
                "max_c": (daily.get("temperature_2m_max") or [None])[i],
                "rain_chance": (daily.get("precipitation_probability_max") or [None])[i],
                "rain_mm": (daily.get("precipitation_sum") or [None])[i],
                "condition": d_label,
                "icon": d_icon,
            }
        )
    today_rain = days[0]["rain_chance"] if days else None
    result = {
        "location": ", ".join(x for x in (geo["name"], geo.get("region"), geo.get("country")) if x),
        "timezone": data.get("timezone"),
        "local_time": cur.get("time"),
        "current": {
            "temp_c": cur.get("temperature_2m"),
            "humidity": cur.get("relative_humidity_2m"),
            "precip_mm": cur.get("precipitation"),
            "wind_kmh": cur.get("wind_speed_10m"),
            "is_day": bool(cur.get("is_day", 1)),
            "condition": label,
            "icon": icon,
        },
        "daily": days,
        "spray_window": _spray_window(today_rain, cur.get("wind_speed_10m"), cur.get("precipitation")),
        "source": "Open-Meteo",
    }
    _cache[key] = result
    return result
