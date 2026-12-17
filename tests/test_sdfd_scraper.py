import unittest
from unittest.mock import Mock, patch

from backend.scrapers.sdfd import scrape_sdfd_incidents


def scrape(**fields):
    record = {
        "ResponseDate": "2026-12-17T00:06:00-08:00", "CallType": "Medical",
        "Address": "16TH ST", "CrossStreet": "G ST/F ST", **fields,
    }
    response = Mock(json=Mock(return_value=[record]))
    with patch("backend.scrapers.sdfd.requests.get", return_value=response):
        return scrape_sdfd_incidents()[0]


class SdfdUnitsTest(unittest.TestCase):
    def test_reads_units_from_the_current_feed_format(self):
        self.assertEqual(
            scrape(UnitName="E7, M01")["Details"],
            ["Cross Street: G ST/F ST", "Units: E7, M01"],
        )

    def test_still_reads_the_older_units_list(self):
        self.assertIn("Units: E7, M01", scrape(Units=[{"Code": "E7"}, {"Code": "M01"}])["Details"])

    def test_missing_units_add_no_detail(self):
        for fields in ({}, {"UnitName": None}, {"UnitName": ""}, {"Units": None}):
            with self.subTest(fields=fields):
                self.assertEqual(scrape(**fields)["Details"], ["Cross Street: G ST/F ST"])


if __name__ == "__main__":
    unittest.main()
