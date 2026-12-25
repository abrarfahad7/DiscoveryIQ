import unittest
from unittest.mock import Mock
from datetime import date
from discoveriq.sync import charts, Filters, discover
from discoveriq.world import normalize


class RefreshTests(unittest.TestCase):
    def test_discover_applies_tv_region_and_status(self):
        client=Mock()
        client.fetch.return_value={"results":[{"id":123},{"id":8,"adult":True}]}
        result=discover(client, Filters(status="Ended",language="ko",country="KR"))
        self.assertEqual(result,[("tv",123)])
        client.fetch.assert_called_once_with("discover/tv",page=1,with_status=3,
                                             with_original_language="ko",with_origin_country="KR")

    def test_upcoming_charts_start_tomorrow(self):
        shelves = {name: params for name, _, _, params in charts(date(2026,12,31))}
        self.assertEqual(shelves["upcoming"]["primary_release_date.gte"], "2027-01-01")
        self.assertEqual(shelves["soon"]["first_air_date.gte"], "2027-01-01")
        self.assertEqual(shelves["korea"]["with_origin_country"], "KR")

    def test_undated_and_adult_titles_do_not_enter_the_catalog(self):
        item = {"name":"Example","id":15,"first_air_date":""}
        self.assertIsNone(normalize("tv",item,{}))
        item.update(first_air_date="2025-12-01",adult=True)
        self.assertIsNone(normalize("tv",item,{}))
