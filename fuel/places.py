"""Offline US city lookup, so station and address geocoding costs no API calls."""
import re
from functools import lru_cache

from geonamescache import GeonamesCache


def normalise(name):
    name = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    name = re.sub(r"\bst\b", "saint", name)
    name = re.sub(r"\bft\b", "fort", name)
    name = re.sub(r"\bmt\b", "mount", name)
    return name.replace(" ", "")


@lru_cache(maxsize=1)
def city_index():
    cities = GeonamesCache(min_city_population=500).get_cities().values()
    index = {}
    # Smallest first, so the biggest city wins when two share a name.
    for city in sorted(cities, key=lambda c: c["population"]):
        if city["countrycode"] != "US":
            continue
        for name in [city["name"], *city["alternatenames"]]:
            if name.isascii():
                index[(normalise(name), city["admin1code"])] = (city["latitude"], city["longitude"])
    return index


def lookup(city, state):
    return city_index().get((normalise(city), state.strip().upper()))
