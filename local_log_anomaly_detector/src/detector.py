from collections import defaultdict
from typing import List, Dict, Any, Optional
from .stats import LogStatistics, HourlyStats


class Anomaly:
    def __init__(
        self,
        hour: str,
        anomaly_type: str,
        current_value: int,
        average: float,
        threshold: float,
        severity: str = 'MEDIUM',
        module: Optional[str] = None
    ):
        self.hour = hour
        self.anomaly_type = anomaly_type
        self.current_value = current_value
        self.average = average
        self.threshold = threshold
        self.severity = severity
        self.module = module
        self.ratio = round(current_value / average, 2) if average > 0 else 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            'hour': self.hour,
            'type': self.anomaly_type,
            'module': self.module,
            'current': self.current_value,
            'average': self.average,
            'threshold': self.threshold,
            'ratio': self.ratio,
            'severity': self.severity
        }

    def __repr__(self) -> str:
        module_str = f" [{self.module}]" if self.module else ""
        return (f"Anomaly({self.hour}{module_str}: {self.anomaly_type} - "
                f"current={self.current_value}, avg={self.average:.2f}, ratio={self.ratio}x)")


class AnomalyDetector:
    """
    异常检测器 - 基于历史数据检测异常峰值

    核心规则：
    1. 每个小时只与它之前的历史数据对比（不含未来数据）
    2. 只有当历史样本数 >= min_data_points 时才检测异常
    3. error 阈值：当前值 > 历史平均值 * error_threshold_multiplier
    4. warning 阈值：当前值 > 历史平均值 * warning_threshold_multiplier
    5. error 和 warning 分别独立统计检测
    """

    def __init__(
        self,
        error_threshold_multiplier: float = 2.0,
        warning_threshold_multiplier: float = 2.5,
        min_data_points: int = 3
    ):
        self.error_threshold_multiplier = error_threshold_multiplier
        self.warning_threshold_multiplier = warning_threshold_multiplier
        self.min_data_points = min_data_points

    def _get_severity(self, ratio: float) -> str:
        if ratio >= 5.0:
            return 'CRITICAL'
        elif ratio >= 3.0:
            return 'HIGH'
        elif ratio >= 2.0:
            return 'MEDIUM'
        else:
            return 'LOW'

    def _calculate_historical_average(self, values: List[int], current_idx: int) -> float:
        if current_idx <= 0:
            return 0.0
        history = values[:current_idx]
        if not history:
            return 0.0
        return sum(history) / len(history)

    def _detect_anomalies(
        self,
        sorted_hours: List[str],
        values: List[int],
        threshold_multiplier: float,
        anomaly_type: str,
        module: Optional[str] = None
    ) -> List[Anomaly]:
        anomalies: List[Anomaly] = []

        if len(sorted_hours) != len(values):
            return anomalies

        for i in range(len(sorted_hours)):
            if i < self.min_data_points:
                continue

            history_values = values[:i]
            if len(history_values) < self.min_data_points:
                continue

            historical_avg = sum(history_values) / len(history_values)
            if historical_avg <= 0:
                continue

            current_value = values[i]
            threshold = historical_avg * threshold_multiplier

            if current_value > threshold:
                severity = self._get_severity(current_value / historical_avg)
                anomalies.append(Anomaly(
                    hour=sorted_hours[i],
                    anomaly_type=anomaly_type,
                    current_value=current_value,
                    average=historical_avg,
                    threshold=threshold,
                    severity=severity,
                    module=module
                ))

        return anomalies

    def detect_hourly_errors(
        self,
        stats: LogStatistics
    ) -> List[Anomaly]:
        sorted_hours = stats.get_sorted_hours()
        hourly_errors = [stats.hourly_stats[h].errors for h in sorted_hours]

        return self._detect_anomalies(
            sorted_hours=sorted_hours,
            values=hourly_errors,
            threshold_multiplier=self.error_threshold_multiplier,
            anomaly_type='ERROR_SPIKE'
        )

    def detect_hourly_warnings(
        self,
        stats: LogStatistics
    ) -> List[Anomaly]:
        sorted_hours = stats.get_sorted_hours()
        hourly_warnings = [stats.hourly_stats[h].warnings for h in sorted_hours]

        return self._detect_anomalies(
            sorted_hours=sorted_hours,
            values=hourly_warnings,
            threshold_multiplier=self.warning_threshold_multiplier,
            anomaly_type='WARNING_SPIKE'
        )

    def detect_module_errors(
        self,
        stats: LogStatistics,
        min_total_errors: int = 5
    ) -> List[Anomaly]:
        anomalies: List[Anomaly] = []

        sorted_hours = stats.get_sorted_hours()
        if len(sorted_hours) < self.min_data_points:
            return anomalies

        all_modules = stats.all_modules

        for module in all_modules:
            module_hourly_errors = [
                stats.hourly_stats[h].module_errors.get(module, 0)
                for h in sorted_hours
            ]

            total_module_errors = sum(module_hourly_errors)
            if total_module_errors < min_total_errors:
                continue

            module_anomalies = self._detect_anomalies(
                sorted_hours=sorted_hours,
                values=module_hourly_errors,
                threshold_multiplier=self.error_threshold_multiplier,
                anomaly_type='MODULE_ERROR_SPIKE',
                module=module
            )
            anomalies.extend(module_anomalies)

        return anomalies

    def detect_all(
        self,
        stats: LogStatistics
    ) -> Dict[str, List[Anomaly]]:
        return {
            'hourly_errors': self.detect_hourly_errors(stats),
            'hourly_warnings': self.detect_hourly_warnings(stats),
            'module_errors': self.detect_module_errors(stats)
        }

    def get_anomaly_summary(self, anomalies: Dict[str, List[Anomaly]]) -> Dict[str, Any]:
        all_anomalies: List[Anomaly] = []
        for category, anomaly_list in anomalies.items():
            all_anomalies.extend(anomaly_list)

        critical_count = sum(1 for a in all_anomalies if a.severity == 'CRITICAL')
        high_count = sum(1 for a in all_anomalies if a.severity == 'HIGH')
        medium_count = sum(1 for a in all_anomalies if a.severity == 'MEDIUM')

        return {
            'total_anomalies': len(all_anomalies),
            'by_category': {
                'hourly_errors': len(anomalies.get('hourly_errors', [])),
                'hourly_warnings': len(anomalies.get('hourly_warnings', [])),
                'module_errors': len(anomalies.get('module_errors', []))
            },
            'by_severity': {
                'CRITICAL': critical_count,
                'HIGH': high_count,
                'MEDIUM': medium_count
            },
            'unique_hours': len(set(a.hour for a in all_anomalies)),
            'unique_modules': len(set(a.module for a in all_anomalies if a.module))
        }
