from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.http import urlencode
from django.views.decorators.http import require_GET

from . import planner, routing
from .stations import load_stations


def build_plan(start_text, finish_text):
    key = "plan:" + urlencode({"s": start_text.lower().strip(), "f": finish_text.lower().strip()})
    cached = cache.get(key)
    if cached:
        return cached

    start, finish = routing.geocode(start_text), routing.geocode(finish_text)
    miles, hours, points = routing.get_route(start, finish)
    stations, coords = load_stations()
    stops, total_cost = planner.plan_fuel(planner.stations_on_route(stations, coords, points, miles), miles)

    step = max(1, len(points) // 1500)
    result = {
        "start": {"query": start_text, "lat": start[0], "lon": start[1]},
        "finish": {"query": finish_text, "lat": finish[0], "lon": finish[1]},
        "distance_miles": round(miles, 1),
        "drive_hours": round(hours, 1),
        "vehicle": {"range_miles": planner.RANGE_MILES, "mpg": planner.MPG},
        "total_gallons": round(miles / planner.MPG, 2),
        "total_fuel_cost_usd": round(total_cost, 2),
        "fuel_stops": [
            {
                "name": s["name"],
                "address": s["address"],
                "city": s["city"],
                "state": s["state"],
                "lat": s["lat"],
                "lon": s["lon"],
                "route_mile": round(s["mile"], 1),
                "price_per_gallon": round(s["price"], 3),
                "gallons": round(s["gallons"], 2),
                "cost_usd": round(s["cost"], 2),
            }
            for s in stops
        ],
        "route_geojson": {"type": "LineString", "coordinates": points[::step] + [points[-1]]},
    }
    cache.set(key, result)
    return result


def _plan_from_request(request):
    start, finish = request.GET.get("start", ""), request.GET.get("finish", "")
    if not start.strip() or not finish.strip():
        return None, ("both 'start' and 'finish' are required", 400)
    try:
        return build_plan(start, finish), None
    except (routing.RouteError, ValueError) as error:
        return None, (str(error), 422)


@require_GET
def route_api(request):
    plan, error = _plan_from_request(request)
    if error:
        return JsonResponse({"error": error[0]}, status=error[1])
    query = urlencode({"start": plan["start"]["query"], "finish": plan["finish"]["query"]})
    return JsonResponse({**plan, "map_url": request.build_absolute_uri(f"/map/?{query}")})


@require_GET
def route_map(request):
    plan, error = _plan_from_request(request)
    if error:
        return JsonResponse({"error": error[0]}, status=error[1])
    return render(request, "fuel/map.html", {"plan": plan})
