import unittest

import pandas as pd

from scripts.analysis.regional_analysis import COLLECTOR_PILOT, DATA, integrate, summarize


class RegionalAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.areas = pd.read_csv(DATA / "hh_city_regions.csv", dtype={"area_id": "string"})
        self.wages = pd.read_csv(DATA / "regional_wages.csv")

    def test_wages_match_official_workbook(self):
        source = pd.read_excel(DATA / "bns_wages_2026_q2.xlsx", header=None,
                               skiprows=3, usecols="A:B")
        expected = dict(zip(source[0].str.split().str.join(" "), source[1]))
        actual = self.wages.set_index("region").avg_monthly_wage_kzt.to_dict()
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), 20)
        self.assertEqual(set(self.wages.wage_period), {"2026-Q2"})
        self.assertEqual(set(self.wages.wage_unit), {"KZT/month"})

    def test_backup_workbook_matches_official_wages(self):
        backup = pd.read_excel(DATA / "bns_wages_2026_q2_full.xlsx", sheet_name="7.",
                               header=None, skiprows=6, nrows=20, usecols="A:B")
        latin = str.maketrans({"А": "A", "К": "K", "М": "M", "о": "o", "е": "e"})
        names = backup[0].str.translate(latin).str.split().str.join(" ")
        names = names.replace({"Atyrau oblysy": "Atyrau"})
        self.assertEqual(dict(zip(names, backup[1])),
                         self.wages.set_index("region").avg_monthly_wage_kzt.to_dict())

    def test_real_pilot_counts(self):
        pilot = pd.read_csv(DATA / "hh_public_pilot.csv", dtype={"area_id": "string"})
        merged = integrate(pilot, self.areas, self.wages)
        summary = summarize(merged).set_index("region")
        self.assertEqual(merged.vacancy_id.tolist(), pilot.vacancy_id.tolist())
        self.assertEqual(len(merged), 100)
        self.assertTrue(merged.avg_monthly_wage_kzt.notna().all())
        self.assertEqual(len(summary), 13)
        self.assertEqual(summary.vacancies.sum(), 100)
        self.assertEqual(summary.disclosed.sum(), 80)
        self.assertEqual(summary.loc["Almaty city", "disclosure_share"], 36 / 49)

    def test_collector_rss_pilot_matches_reported_counts(self):
        pilot = pd.read_csv(COLLECTOR_PILOT, dtype={"area_id": "string"})
        self.assertTrue(pilot.area_id.isna().all())
        merged = integrate(pilot, self.areas, self.wages)
        summary = summarize(merged).set_index("region")
        self.assertEqual(merged.vacancy_id.tolist(), pilot.vacancy_id.tolist())
        self.assertTrue(merged.avg_monthly_wage_kzt.notna().all())
        self.assertEqual(len(summary), 12)
        self.assertEqual(summary.vacancies.sum(), 50)
        self.assertEqual(summary.disclosed.sum(), 30)
        self.assertEqual(summary.loc["Almaty city", "disclosure_share"], 12 / 24)
        self.assertEqual(merged.loc[merged.city.eq("Талгар"), "region"].item(), "Almaty")
        self.assertEqual(merged.loc[merged.city.eq("Аксай (Казахстан)"), "region"].item(),
                         "Batys Kazakhstan")

    def test_upper_bound_unknown_area_and_distinct_geographies(self):
        pilot = pd.DataFrame({
            "vacancy_id": [1, 2, 3],
            "area_id": ["160", "17954", "unmapped"],
            "salary_from": [None, None, 12],
            "salary_to": [100, None, None],
        })
        merged = integrate(pilot, self.areas, self.wages)
        self.assertEqual(merged.region.iloc[:2].tolist(), ["Almaty city", "Almaty"])
        self.assertTrue(pd.isna(merged.region.iloc[2]))
        self.assertEqual(merged.salary_disclosed.tolist(), [True, False, True])
        self.assertEqual(summarize(merged).vacancies.sum(), 2)

    def test_duplicate_reference_key_fails(self):
        pilot = pd.read_csv(DATA / "hh_public_pilot.csv", dtype={"area_id": "string"})
        duplicate = pd.concat([self.areas, self.areas.iloc[:1]], ignore_index=True)
        with self.assertRaises(pd.errors.MergeError):
            integrate(pilot, duplicate, self.wages)


if __name__ == "__main__":
    unittest.main()
