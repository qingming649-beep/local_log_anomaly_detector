#!/usr/bin/env python3
import unittest
from typing import List, Dict
from datetime import datetime
from src.detector import AnomalyDetector, Anomaly
from src.stats import LogStatistics, HourlyStats
from src.parser import LogEntry


class MockLogStatistics:
    def __init__(self, hourly_error_data: Dict[str, int], hourly_warning_data: Dict[str, int] = None):
        self.hourly_stats: Dict[str, MockHourlyStats] = {}
        self.all_modules = set()

        for hour, error_count in hourly_error_data.items():
            warning_count = (hourly_warning_data or {}).get(hour, 0)
            hs = MockHourlyStats(hour)
            hs.errors = error_count
            hs.warnings = warning_count
            self.hourly_stats[hour] = hs

    def get_sorted_hours(self) -> List[str]:
        return sorted(self.hourly_stats.keys())


class MockHourlyStats:
    def __init__(self, hour: str):
        self.hour = hour
        self.errors = 0
        self.warnings = 0
        self.module_errors: Dict[str, int] = {}
        self.module_warnings: Dict[str, int] = {}


class TestAnomalyDetectorRules(unittest.TestCase):
    def setUp(self):
        self.detector = AnomalyDetector(
            error_threshold_multiplier=2.0,
            warning_threshold_multiplier=2.0,
            min_data_points=3
        )

    def test_insufficient_history_no_anomaly(self):
        hourly_errors = {
            '2026-05-01 08:00': 1,
            '2026-05-01 09:00': 1,
        }
        stats = MockLogStatistics(hourly_errors)

        anomalies = self.detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[1, 1],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        self.assertEqual(len(anomalies), 0, "历史数据不足3个时，不应检测到异常")

    def test_exact_2_times_not_anomaly(self):
        hourly_errors = {
            '2026-05-01 08:00': 1,
            '2026-05-01 09:00': 1,
            '2026-05-01 10:00': 1,
            '2026-05-01 11:00': 2,
        }
        stats = MockLogStatistics(hourly_errors)

        anomalies = self.detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[1, 1, 1, 2],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        self.assertEqual(len(anomalies), 0, "刚好等于2倍时，不应标记为异常")

    def test_over_2_times_is_anomaly(self):
        hourly_errors = {
            '2026-05-01 08:00': 1,
            '2026-05-01 09:00': 1,
            '2026-05-01 10:00': 1,
            '2026-05-01 11:00': 3,
        }
        stats = MockLogStatistics(hourly_errors)

        anomalies = self.detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[1, 1, 1, 3],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        self.assertEqual(len(anomalies), 1, "超过2倍时，应标记为异常")
        anomaly = anomalies[0]
        self.assertEqual(anomaly.hour, '2026-05-01 11:00')
        self.assertEqual(anomaly.current_value, 3)
        self.assertEqual(anomaly.average, 1.0)
        self.assertEqual(anomaly.threshold, 2.0)
        self.assertEqual(anomaly.ratio, 3.0)

    def test_error_and_warning_separate(self):
        hourly_errors = {
            '2026-05-01 08:00': 1,
            '2026-05-01 09:00': 1,
            '2026-05-01 10:00': 1,
            '2026-05-01 11:00': 3,
        }
        hourly_warnings = {
            '2026-05-01 08:00': 2,
            '2026-05-01 09:00': 2,
            '2026-05-01 10:00': 2,
            '2026-05-01 11:00': 5,
        }
        stats = MockLogStatistics(hourly_errors, hourly_warnings)

        error_anomalies = self.detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[stats.hourly_stats[h].errors for h in stats.get_sorted_hours()],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        warning_anomalies = self.detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[stats.hourly_stats[h].warnings for h in stats.get_sorted_hours()],
            threshold_multiplier=2.0,
            anomaly_type='WARNING_SPIKE'
        )

        self.assertEqual(len(error_anomalies), 1, "ERROR 应该检测到1个异常")
        self.assertEqual(error_anomalies[0].anomaly_type, 'ERROR_SPIKE')

        self.assertEqual(len(warning_anomalies), 1, "WARNING 应该检测到1个异常")
        self.assertEqual(warning_anomalies[0].anomaly_type, 'WARNING_SPIKE')
        self.assertEqual(warning_anomalies[0].current_value, 5)
        self.assertEqual(warning_anomalies[0].average, 2.0)

    def test_history_only_uses_past_data(self):
        hourly_errors = {
            '2026-05-01 08:00': 1,
            '2026-05-01 09:00': 1,
            '2026-05-01 10:00': 1,
            '2026-05-01 11:00': 10,
            '2026-05-01 12:00': 2,
        }
        stats = MockLogStatistics(hourly_errors)

        anomalies = self.detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[1, 1, 1, 10, 2],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        self.assertEqual(len(anomalies), 1)
        anomaly = anomalies[0]
        self.assertEqual(anomaly.hour, '2026-05-01 11:00')
        self.assertEqual(anomaly.average, 1.0)
        self.assertEqual(anomaly.current_value, 10)
        self.assertNotEqual(anomaly.hour, '2026-05-01 12:00')

    def test_multiple_anomaly_points(self):
        hourly_errors = {
            '2026-05-01 08:00': 1,
            '2026-05-01 09:00': 1,
            '2026-05-01 10:00': 1,
            '2026-05-01 11:00': 3,
            '2026-05-01 12:00': 1,
            '2026-05-01 13:00': 1,
            '2026-05-01 14:00': 5,
        }
        stats = MockLogStatistics(hourly_errors)

        anomalies = self.detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[1, 1, 1, 3, 1, 1, 5],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        self.assertEqual(len(anomalies), 2)
        hours_with_anomalies = [a.hour for a in anomalies]
        self.assertIn('2026-05-01 11:00', hours_with_anomalies)
        self.assertIn('2026-05-01 14:00', hours_with_anomalies)

        for anomaly in anomalies:
            if anomaly.hour == '2026-05-01 11:00':
                self.assertEqual(anomaly.average, 1.0)
            elif anomaly.hour == '2026-05-01 14:00':
                expected_avg = (1 + 1 + 1 + 3 + 1 + 1) / 6
                self.assertAlmostEqual(anomaly.average, expected_avg)

    def test_severity_levels(self):
        hourly_errors = {
            '2026-05-01 08:00': 1,
            '2026-05-01 09:00': 1,
            '2026-05-01 10:00': 1,
            '2026-05-01 11:00': 2,
            '2026-05-01 12:00': 1,
            '2026-05-01 13:00': 1,
            '2026-05-01 14:00': 4,
            '2026-05-01 15:00': 1,
            '2026-05-01 16:00': 1,
            '2026-05-01 17:00': 8,
        }
        stats = MockLogStatistics(hourly_errors)

        anomalies = self.detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[1, 1, 1, 2, 1, 1, 4, 1, 1, 8],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        anomaly_map = {a.hour: a for a in anomalies}

        self.assertIn('2026-05-01 14:00', anomaly_map)
        self.assertEqual(anomaly_map['2026-05-01 14:00'].severity, 'HIGH')

        self.assertIn('2026-05-01 17:00', anomaly_map)
        self.assertEqual(anomaly_map['2026-05-01 17:00'].severity, 'CRITICAL')


class TestAnomalyDetectorEdgeCases(unittest.TestCase):
    def test_empty_data(self):
        detector = AnomalyDetector(min_data_points=3)
        hourly_errors = {}
        stats = MockLogStatistics(hourly_errors)

        anomalies = detector._detect_anomalies(
            sorted_hours=[],
            values=[],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        self.assertEqual(len(anomalies), 0)

    def test_all_zero_history(self):
        detector = AnomalyDetector(min_data_points=3)
        hourly_errors = {
            '2026-05-01 08:00': 0,
            '2026-05-01 09:00': 0,
            '2026-05-01 10:00': 0,
            '2026-05-01 11:00': 5,
        }
        stats = MockLogStatistics(hourly_errors)

        anomalies = detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[0, 0, 0, 5],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        self.assertEqual(len(anomalies), 0, "历史全为0时，不应检测异常(避免除以0)")

    def test_threshold_not_met(self):
        detector = AnomalyDetector(min_data_points=3)
        hourly_errors = {
            '2026-05-01 08:00': 2,
            '2026-05-01 09:00': 2,
            '2026-05-01 10:00': 2,
            '2026-05-01 11:00': 3,
        }
        stats = MockLogStatistics(hourly_errors)

        anomalies = detector._detect_anomalies(
            sorted_hours=stats.get_sorted_hours(),
            values=[2, 2, 2, 3],
            threshold_multiplier=2.0,
            anomaly_type='ERROR_SPIKE'
        )

        self.assertEqual(len(anomalies), 0, "3 < 2*4=4，不应检测到异常")


if __name__ == '__main__':
    unittest.main(verbosity=2)
