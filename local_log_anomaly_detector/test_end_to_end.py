#!/usr/bin/env python3
import os
import sys
import tempfile
import shutil
import subprocess
import unittest
from pathlib import Path


class TestEndToEnd(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix='log_anomaly_test_')
        self.logs_dir = Path(self.test_dir) / 'logs'
        self.output_dir = Path(self.test_dir) / 'output'
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def write_test_logs(self):
        log_content = """2026-05-01 08:00:15.123 INFO main - Application started
2026-05-01 08:05:32.456 INFO database - Connected successfully
2026-05-01 08:15:45.789 ERROR api - Connection error
2026-05-01 09:01:33.789 INFO main - Health check
2026-05-01 09:10:45.123 INFO api - GET request
2026-05-01 09:20:55.345 ERROR database - Query failed
2026-05-01 10:05:12.345 INFO main - Session started
2026-05-01 10:15:23.567 INFO database - Query ok
2026-05-01 10:25:34.789 ERROR main - Config error
2026-05-01 11:00:00.000 INFO main - System maintenance
2026-05-01 11:05:10.123 ERROR database - Connection timeout
2026-05-01 11:06:20.345 ERROR database - Connection timeout
2026-05-01 11:07:30.567 ERROR api - Service unavailable
2026-05-01 12:00:00.000 INFO main - Normal operations
2026-05-01 12:15:30.123 INFO api - GET request ok
"""

        log_file = self.logs_dir / 'test.log'
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write(log_content)

    def write_warning_test_logs(self):
        log_content = """2026-05-01 08:00:15.123 INFO main - Started
2026-05-01 08:05:32.456 WARNING api - Slow response
2026-05-01 09:01:33.789 INFO main - Check
2026-05-01 09:10:45.123 WARNING database - Disk space
2026-05-01 10:05:12.345 INFO main - Session
2026-05-01 10:15:23.567 WARNING cache - Cache miss
2026-05-01 11:00:00.000 INFO main - Peak hour
2026-05-01 11:05:10.123 WARNING api - Rate limit
2026-05-01 11:06:20.345 WARNING api - Rate limit
2026-05-01 11:07:30.567 WARNING api - Rate limit
2026-05-01 11:08:40.789 WARNING database - Lock wait
2026-05-01 12:00:00.000 INFO main - Normal
"""

        log_file = self.logs_dir / 'warning_test.log'
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write(log_content)

    def run_main(self):
        project_root = Path(__file__).parent.absolute()
        main_py = project_root / 'main.py'

        cmd = [
            sys.executable,
            str(main_py),
            '--logs-dir', str(self.logs_dir),
            '--output-dir', str(self.output_dir),
            '--error-threshold', '2.0',
            '--warning-threshold', '2.0',
            '--min-data-points', '3'
        ]

        result = subprocess.run(
            cmd,
            cwd=str(project_root),
            capture_output=True,
            text=True
        )
        return result

    def test_end_to_end_error_detection(self):
        self.write_test_logs()

        result = self.run_main()

        self.assertEqual(result.returncode, 0,
                         f"main.py failed with stderr: {result.stderr}")

        csv_file = self.output_dir / 'anomaly_report.csv'
        md_file = self.output_dir / 'summary.md'

        self.assertTrue(csv_file.exists(), f"CSV file not found: {csv_file}")
        self.assertTrue(md_file.exists(), f"Markdown file not found: {md_file}")

        with open(csv_file, 'r', encoding='utf-8') as f:
            csv_content = f.read()

        self.assertIn('2026-05-01 11:00', csv_content,
                      "Expected anomaly hour '2026-05-01 11:00' not found in CSV")
        self.assertIn('ERROR_SPIKE', csv_content,
                      "Expected 'ERROR_SPIKE' not found in CSV")

        with open(md_file, 'r', encoding='utf-8') as f:
            md_content = f.read()

        self.assertIn('2026-05-01 11:00', md_content,
                      "Expected anomaly hour '2026-05-01 11:00' not found in MD")

    def test_end_to_end_warning_detection(self):
        self.write_warning_test_logs()

        result = self.run_main()

        self.assertEqual(result.returncode, 0,
                         f"main.py failed with stderr: {result.stderr}")

        csv_file = self.output_dir / 'anomaly_report.csv'
        md_file = self.output_dir / 'summary.md'

        self.assertTrue(csv_file.exists(), f"CSV file not found: {csv_file}")
        self.assertTrue(md_file.exists(), f"Markdown file not found: {md_file}")

        with open(csv_file, 'r', encoding='utf-8') as f:
            csv_content = f.read()

        self.assertIn('2026-05-01 11:00', csv_content,
                      "Expected anomaly hour '2026-05-01 11:00' not found in CSV")
        self.assertIn('WARNING_SPIKE', csv_content,
                      "Expected 'WARNING_SPIKE' not found in CSV")

    def test_insufficient_history_no_anomaly(self):
        log_content = """2026-05-01 08:00:15.123 INFO main - Started
2026-05-01 08:05:32.456 ERROR api - Error 1
2026-05-01 09:01:33.789 ERROR database - Error 2
2026-05-01 09:10:45.123 INFO main - Check
"""

        log_file = self.logs_dir / 'insufficient.log'
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write(log_content)

        result = self.run_main()

        self.assertEqual(result.returncode, 0,
                         f"main.py failed with stderr: {result.stderr}")

        csv_file = self.output_dir / 'anomaly_report.csv'

        with open(csv_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        header = lines[0].strip()
        data_lines = lines[1:] if len(lines) > 1 else []

        self.assertTrue(header.startswith('Hour,'), "CSV header not found")
        self.assertEqual(len(data_lines), 0,
                         f"Expected 0 anomalies with insufficient history, but got {len(data_lines)}")


if __name__ == '__main__':
    unittest.main(verbosity=2)
