import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliTests(unittest.TestCase):
    def test_stdin_text_json(self):
        result = subprocess.run([sys.executable,"-m","prayer_timetable_ocr","--time-format","24h"],
                                input="Azan Jamaat\nFajr 05:10 05:55", text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["prayers"]["fajr"]["jamaat"]["normalized"],"05:55")

    def test_file_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"board.txt"; path.write_text("Jamaat\nAsr 4:30 PM",encoding="utf-8")
            result=subprocess.run([sys.executable,"-m","prayer_timetable_ocr",str(path)],text=True,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)["prayers"]["asr"]["jamaat"]["normalized"],"16:30")

    def test_invalid_tsv_exit(self):
        result=subprocess.run([sys.executable,"-m","prayer_timetable_ocr","--input-format","tsv"],
                              input="bad header",text=True,capture_output=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn("Missing required Tesseract TSV columns",result.stderr)


if __name__ == "__main__":
    unittest.main()
