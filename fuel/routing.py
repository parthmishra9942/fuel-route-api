import re

import requests

from . import places

OSRM_URL = "https://router.project-osrm.org/route/v1/driving/{}"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "fuel-route-api/1.0"}
METERS_PER_MILE = 1609.344


class RouteError(Exception):
    pass


def in_usa(lat, lon):
    return (18 <= lat <= 72) and (-180 <= lon <= -66)


def geocode(text):
    """'lat,lon' and 'City, ST' are solved offline; anything else uses one Nominatim call."""
    text = text.strip()
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", text)
    if match:
        position = float(match[1]), float(match[2])
    else:
        parts = [p.strip() for p in text.split(",")]
        position = places.lookup(parts[0], parts[1]) if len(parts) == 2 and len(parts[1]) == 2 else None
        if not position:
            position = _nominatim(text)
    if not in_usa(*position):
        raise RouteError(f"'{text}' is outside the USA")
    return position


def _nominatim(text):
    try:
        response = requests.get(
            NOMINATIM_URL,
            params={"q": text, "countrycodes": "us", "format": "jsonv2", "limit": 1},
            headers=HEADERS,
            timeout=10,
        )
        response.raise_for_status()
        results = response.json()
    except requests.RequestException as error:
        raise RouteError(f"geocoding service failed: {error}") from error
    if not results:
        raise RouteError(f"could not find '{text}' in the USA")
    return float(results[0]["lat"]), float(results[0]["lon"])


def get_route(start, finish):
    """The single routing call. Returns distance in miles, duration in hours and [lon, lat] points."""
    coordinates = f"{start[1]},{start[0]};{finish[1]},{finish[0]}"
    try:
        response = requests.get(
            OSRM_URL.format(coordinates),
            params={"overview": "full", "geometries": "geojson"},
            headers=HEADERS,
            timeout=20,
        )
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        raise RouteError(f"routing service failed: {error}") from error
    if data.get("code") != "Ok":
        raise RouteError("no driving route between those points")
    route = data["routes"][0]
    return (
        route["distance"] / METERS_PER_MILE,
        route["duration"] / 3600,
        route["geometry"]["coordinates"],
    )
