import csv
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import places

CSV_PATH = Path(__file__).parent / "data" / "fuel-prices.csv"


@lru_cache(maxsize=1)
def load_stations():
    """One row per truckstop (cheapest listed price), geocoded by city and state."""
    stations = {}
    with open(CSV_PATH, newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            position = places.lookup(row["City"], row["State"])
            if not position:
                continue  # Canadian or unknown town
            price = float(row["Retail Price"])
            key = row["OPIS Truckstop ID"]
            if key not in stations or price < stations[key]["price"]:
                stations[key] = {
                    "name": row["Truckstop Name"].strip(),
                    "address": row["Address"].strip(),
                    "city": row["City"].strip(),
                    "state": row["State"].strip(),
                    "price": price,
                    "lat": position[0],
                    "lon": position[1],
                }
    rows = list(stations.values())
    coords = np.radians([[s["lat"], s["lon"]] for s in rows])
    return rows, coords
