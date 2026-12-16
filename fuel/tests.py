from unittest import mock

from django.test import SimpleTestCase

from . import planner, routing


def station(mile, price):
    return {"mile": mile, "price": price}


class PlannerTests(SimpleTestCase):
    def test_short_trip_buys_only_what_it_needs(self):
        stops, cost = planner.plan_fuel([station(0, 3.0)], 200)
        self.assertEqual(len(stops), 1)
        self.assertAlmostEqual(cost, 60.0)

    def test_buys_just_enough_to_reach_cheaper_fuel(self):
        stops, cost = planner.plan_fuel([station(0, 4.0), station(100, 3.0)], 400)
        self.assertAlmostEqual(cost, 10 * 4.0 + 30 * 3.0)
        self.assertEqual([s["mile"] for s in stops], [0.0, 100])

    def test_fills_up_when_nothing_cheaper_is_in_range(self):
        stops, cost = planner.plan_fuel([station(0, 3.0), station(450, 4.0)], 900)
        self.assertAlmostEqual(cost, 50 * 3.0 + 40 * 4.0)

    def test_gap_longer_than_range_is_an_error(self):
        with self.assertRaises(ValueError):
            planner.plan_fuel([station(0, 3.0)], 900)


class ApiTests(SimpleTestCase):
    def test_missing_parameters(self):
        self.assertEqual(self.client.get("/api/route/").status_code, 400)

    def test_one_routing_call_per_new_trip(self):
        route = (200.0, 3.0, [[-95.37, 29.76], [-96.8, 32.78]])
        with mock.patch.object(routing, "get_route", return_value=route) as get_route:
            url = "/api/route/?start=Houston, TX&finish=Dallas, TX"
            first = self.client.get(url)
            self.client.get(url)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(get_route.call_count, 1)
