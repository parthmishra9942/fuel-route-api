"""Finds stations along a route and chooses the cheapest way to fuel the trip."""
from functools import lru_cache

import numpy as np

EARTH_MILES = 3958.8
RANGE_MILES = 500.0
MPG = 10.0
CORRIDOR_MILES = 10.0
START_SEARCH_MILES = 30.0
SEGMENT_MILES = 50.0
STOP_PENALTY_USD = 5.0  # makes the planner skip stops that would save only cents


def haversine(lat1, lon1, lat2, lon2):
    """All arguments in radians."""
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_MILES * np.arcsin(np.sqrt(a))


def sample_route(points, total_miles, spacing=2.0):
    """Route points about every `spacing` miles, with their mile marker (in road miles)."""
    lonlat = np.radians(np.asarray(points, dtype=float))
    lon, lat = lonlat[:, 0], lonlat[:, 1]
    steps = haversine(lat[:-1], lon[:-1], lat[1:], lon[1:])
    miles = np.concatenate([[0.0], np.cumsum(steps)])
    wanted = np.arange(0.0, miles[-1] + spacing, spacing).clip(max=miles[-1])
    scale = total_miles / miles[-1] if miles[-1] else 1.0
    return np.interp(wanted, miles, lat), np.interp(wanted, miles, lon), wanted * scale


def stations_on_route(stations, coords, points, total_miles):
    lat, lon, markers = sample_route(points, total_miles)
    station_lat, station_lon = coords[:, 0], coords[:, 1]
    # Cheap bounding box first, then exact distance for the survivors only.
    pad = np.radians(1.0)
    near = np.flatnonzero(
        (station_lat > lat.min() - pad) & (station_lat < lat.max() + pad)
        & (station_lon > lon.min() - pad) & (station_lon < lon.max() + pad)
    )
    if not near.size:
        return []
    distance = haversine(station_lat[near, None], station_lon[near, None], lat[None, :], lon[None, :])
    closest = distance.argmin(axis=1)
    offset = distance[np.arange(near.size), closest]
    found = [
        {**stations[i], "mile": float(markers[c]), "off_route_miles": float(d)}
        for i, c, d in zip(near, closest, offset)
        if d <= CORRIDOR_MILES
    ]
    return sorted(found, key=lambda s: (s["mile"], s["price"]))


def cheapest_per_segment(on_route):
    """Keep the cheapest station in each stretch of road, so a driver is not asked to stop every few miles."""
    best = {}
    for station in on_route:
        segment = int(station["mile"] // SEGMENT_MILES)
        if segment not in best or station["price"] < best[segment]["price"]:
            best[segment] = station
    return [best[segment] for segment in sorted(best)]


def plan_fuel(on_route, total_miles):
    """Cheapest refuelling plan, found by dynamic programming.

    The truck starts with an empty tank and first fills at the cheapest station near the origin
    (or the first one on the route), so the total covers every mile of the trip. At each stop an
    optimal plan either buys exactly enough to reach the next stop or fills the tank, so only
    those two choices are searched. Each stop also carries a small penalty, which is used to
    rank plans but is not added to the reported cost.
    """
    if not on_route:
        raise ValueError("no fuel stations found along this route")
    near_start = [s for s in on_route if s["mile"] <= START_SEARCH_MILES]
    first = min(near_start, key=lambda s: s["price"]) if near_start else on_route[0]
    if first["mile"] > RANGE_MILES:
        raise ValueError("no fuel station near the start of the route")
    later = [s for s in cheapest_per_segment(on_route) if s["mile"] > max(first["mile"], START_SEARCH_MILES)]
    stations = [{**first, "mile": 0.0}] + later

    @lru_cache(maxsize=None)
    def best(i, fuel):
        """(score, purchases) from station i arriving with `fuel` miles of range in the tank."""
        here = stations[i]
        options = []

        def buying(miles):
            gallons = miles / MPG
            cost = gallons * here["price"]
            return cost + STOP_PENALTY_USD, ((i, gallons, cost),)

        remaining = total_miles - here["mile"]
        if remaining <= RANGE_MILES:
            options.append(buying(remaining - fuel) if remaining - fuel > 1e-6 else (0.0, ()))

        for j in range(i + 1, len(stations)):
            distance = stations[j]["mile"] - here["mile"]
            if distance > RANGE_MILES:
                break
            purchases = []  # (miles bought here, miles left on arrival at j)
            if fuel >= distance - 1e-6:
                purchases.append((0.0, fuel - distance))  # drive past without stopping
            else:
                purchases.append((distance - fuel, 0.0))
            if RANGE_MILES - fuel > 1e-6:
                purchases.append((RANGE_MILES - fuel, RANGE_MILES - distance))
            for miles, arrival in purchases:
                score, rest = best(j, round(max(arrival, 0.0), 6))
                paid, bought = buying(miles) if miles > 1e-6 else (0.0, ())
                options.append((paid + score, bought + rest))

        return min(options, key=lambda o: o[0]) if options else (float("inf"), ())

    score, purchases = best(0, 0.0)
    if score == float("inf"):
        raise ValueError(f"the route has a gap longer than {RANGE_MILES:.0f} miles without a fuel station")
    stops = [{**stations[i], "gallons": gallons, "cost": cost} for i, gallons, cost in purchases]
    return stops, sum(s["cost"] for s in stops)
