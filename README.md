# Fuel Route API

Django 6.1 API: give a start and finish in the USA and get the route, the cheapest places to refuel and the fuel cost.

## Run
    pip install -r requirements.txt
    python manage.py runserver
    python manage.py test fuel

## Use
    GET /api/route/?start=New York, NY&finish=Los Angeles, CA
Accepts `City, ST`, `lat,lon` or a street address. The response has `route_geojson`, `fuel_stops`,
`total_fuel_cost_usd` and `map_url`, which opens an interactive map of the same plan.

## Speed and API calls
- One OSRM routing call per new trip; repeats come from a one-hour cache.
- Stations and `City, ST` inputs are geocoded offline. A free-text address adds one Nominatim call per place.

## Planning method
Stations within 10 miles of the route are kept, then the cheapest per 50-mile stretch. Dynamic programming picks
the cheapest plan: at each stop, buy just enough to reach the next one or fill the tank. A $5 ranking penalty per
stop avoids stopping to save a few cents; it is not added to the reported cost.

## Assumptions
- Range 500 miles, 10 mpg. The tank starts empty, so the cost covers the whole trip.
- Station positions are their town's centre, because the price file has no coordinates, so detour distance is ignored.
- Price rows with towns the offline gazetteer does not know are skipped (about 8% of US rows).
