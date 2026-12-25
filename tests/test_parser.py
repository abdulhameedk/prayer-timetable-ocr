import csv
import io
import json
import unittest
from prayer_timetable_ocr import parse_timetable, parse_tesseract_tsv


def row(result, prayer):
    return result["prayers"][prayer]


class TimetableTests(unittest.TestCase):
    def test_explicit_columns_and_24_hour_mode(self):
        result = parse_timetable("Prayer Azan Jamaat\nFajr 05:10 05:45\nDhuhr 12:23 13:00", time_format="24h")
        self.assertEqual(row(result, "fajr")["azan"]["normalized"], "05:10")
        self.assertEqual(row(result, "dhuhr")["jamaat"]["normalized"], "13:00")

    def test_reversed_columns(self):
        result = parse_timetable("Prayer Jamaat Azan\nAsr 4:45 PM 4:15 PM")
        self.assertEqual(row(result, "asr")["azan"]["normalized"], "16:15")
        self.assertEqual(row(result, "asr")["jamaat"]["normalized"], "16:45")

    def test_unlabelled_columns_are_not_guessed(self):
        r = row(parse_timetable("Maghrib 6:30 6:33"), "maghrib")
        self.assertIsNone(r["azan"])
        self.assertIsNone(r["jamaat"])
        self.assertEqual([t["display"] for t in r["unclassified"]], ["6:30", "6:33"])
        self.assertIn("unknown_columns", r["warnings"])

    def test_partial_row_with_two_columns_is_not_shifted(self):
        r = row(parse_timetable("Azan Jamaat\nIsha 8:15 PM"), "isha")
        self.assertEqual(r["unclassified"][0]["normalized"], "20:15")
        self.assertIsNone(r["azan"])
        self.assertIsNone(r["jamaat"])
        self.assertIn("column_count_mismatch", r["warnings"])

    def test_single_known_column(self):
        r = row(parse_timetable("Prayer Jamaat\nJummah 1:30 PM"), "jummah")
        self.assertEqual(r["jamaat"]["normalized"], "13:30")
        self.assertIsNone(r["azan"])

    def test_ambiguous_meridiem_not_inferred(self):
        r = row(parse_timetable("Azan\nFajr 5:20"), "fajr")
        self.assertIsNone(r["azan"]["normalized"])
        self.assertEqual(r["azan"]["display"], "5:20")
        self.assertIn("ambiguous_meridiem", r["warnings"])

    def test_midnight_noon_and_24h_values(self):
        a = parse_timetable("Azan\nFajr 12:01 AM\nDhuhr 12:03 PM\nIsha 20:05")
        self.assertEqual(row(a, "fajr")["azan"]["normalized"],"00:01")
        self.assertEqual(row(a, "dhuhr")["azan"]["normalized"],"12:03")
        self.assertEqual(row(a, "isha")["azan"]["normalized"],"20:05")

    def test_arabic_urdu_hindi_labels_and_digits(self):
        a = parse_timetable("اذان إقامة\nالفجر ٠٥:١٠ ٠٥:٤٠\nظہر ١٢:٣٠ ١٣:٠٠\nअसर १६:३० १६:४५",time_format="24h")
        self.assertEqual(row(a, "fajr")["jamaat"]["normalized"],"05:40")
        self.assertEqual(row(a, "dhuhr")["azan"]["normalized"],"12:30")
        self.assertEqual(row(a, "asr")["jamaat"]["normalized"],"16:45")

    def test_ignore_clock_and_date_rows(self):
        a = parse_timetable("Azan Jamaat\nCurrent Time 12:20\nDate 25/12/2026\nSunrise 06:20\nFajr 05:05 05:45")
        self.assertEqual(set(a["prayers"]), {"fajr"})

    def test_invalid_times_not_silently_repaired(self):
        a = parse_timetable("Azan\nFajr 99:67\nIsha 13:99\nAsr 19:00 PM")
        self.assertEqual(a["prayers"], {})
        self.assertEqual(a["unparsed_prayer_lines"], 3)

    def test_conflicting_duplicate_rows_requires_review(self):
        r = row(parse_timetable("Jamaat\nFajr 05:45\nFajr 05:50",time_format="24h"), "fajr")
        self.assertIsNone(r["jamaat"])
        self.assertIn("conflicting_rows", r["warnings"])
        self.assertEqual([t["normalized"] for t in r["unclassified"]],["05:45","05:50"])

    def test_same_duplicate_rows_are_deduplicated(self):
        r = row(parse_timetable("Azan\nFajr 05:45\nFajr 05:45",time_format="24h"), "fajr")
        self.assertEqual(r["azan"]["normalized"],"05:45")
        self.assertNotIn("conflicting_rows",r["warnings"])

    def test_tesseract_tsv_word_coordinates_split_line(self):
        out=io.StringIO()
        fieldnames="level page_num block_num par_num line_num word_num left top width height conf text".split()
        w=csv.DictWriter(out,fieldnames=fieldnames,delimiter="\t");w.writeheader()
        for i,(word,x,y,line) in enumerate([("Prayer",10,10,1),("Azan",100,10,2),("Jamaat",200,10,3),("Fajr",10,40,4),("05:10",100,40,5),("05:45",200,40,6)]):
            w.writerow(dict(level=5,page_num=1,block_num=1,par_num=1,line_num=line,word_num=1,left=x,top=y,width=35,height=12,conf=95,text=word))
        a=parse_tesseract_tsv(out.getvalue(),time_format="24h")
        self.assertEqual(row(a,"fajr")["jamaat"]["normalized"],"05:45")

    def test_second_header_replaces_prior_header(self):
        a=parse_timetable("Azan Jamaat\nFajr 5:01 5:30\nJamaat\nAsr 4:45 PM")
        self.assertEqual(row(a,"asr")["jamaat"]["normalized"],"16:45")

    def test_time_format_validation(self):
        with self.assertRaises(ValueError):
            parse_timetable("Fajr 5:00", time_format="bad")
    
    def test_json_serializable_and_empty(self):
        a=parse_timetable("")
        self.assertEqual(a["prayers"],{})
        self.assertEqual(json.loads(json.dumps(a)),a)
        self.assertTrue(a["requires_review"])


if __name__ == "__main__":
    unittest.main()
