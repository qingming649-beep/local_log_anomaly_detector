from collections import defaultdict
from datetime import datetime
from typing import List, Dict, Any, Set
from .parser import LogEntry


class HourlyStats:
    def __init__(self, hour: str):
        self.hour = hour
        self.total: int = 0
        self.errors: int = 0
        self.warnings: int = 0
        self.infos: int = 0
        self.module_counts: Dict[str, int] = defaultdict(int)
        self.module_errors: Dict[str, int] = defaultdict(int)
        self.module_warnings: Dict[str, int] = defaultdict(int)

    def add_entry(self, entry: LogEntry):
        self.total += 1
        self.module_counts[entry.module] += 1

        if entry.level == 'ERROR':
            self.errors += 1
            self.module_errors[entry.module] += 1
        elif entry.level == 'WARNING' or entry.level == 'WARN':
            self.warnings += 1
            self.module_warnings[entry.module] += 1
        elif entry.level == 'INFO':
            self.infos += 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            'hour': self.hour,
            'total': self.total,
            'errors': self.errors,
            'warnings': self.warnings,
            'infos': self.infos,
            'module_counts': dict(self.module_counts),
            'module_errors': dict(self.module_errors),
            'module_warnings': dict(self.module_warnings)
        }

    def __repr__(self) -> str:
        return f"HourlyStats({self.hour}, total={self.total}, errors={self.errors}, warnings={self.warnings})"


class LogStatistics:
    def __init__(self):
        self.hourly_stats: Dict[str, HourlyStats] = {}
        self.all_modules: Set[str] = set()
        self.total_entries: int = 0
        self.total_errors: int = 0
        self.total_warnings: int = 0

    def process_entries(self, entries: List[LogEntry]) -> None:
        if not entries:
            return

        for entry in entries:
            hour_key = entry.timestamp.strftime('%Y-%m-%d %H:00')

            if hour_key not in self.hourly_stats:
                self.hourly_stats[hour_key] = HourlyStats(hour_key)

            self.hourly_stats[hour_key].add_entry(entry)
            self.all_modules.add(entry.module)

        self.total_entries = len(entries)
        self.total_errors = sum(hs.errors for hs in self.hourly_stats.values())
        self.total_warnings = sum(hs.warnings for hs in self.hourly_stats.values())

    def get_sorted_hours(self) -> List[str]:
        return sorted(self.hourly_stats.keys())

    def get_hourly_errors(self) -> Dict[str, int]:
        return {hour: hs.errors for hour, hs in self.hourly_stats.items()}

    def get_hourly_warnings(self) -> Dict[str, int]:
        return {hour: hs.warnings for hour, hs in self.hourly_stats.items()}

    def get_hourly_error_warning_totals(self) -> Dict[str, int]:
        return {hour: hs.errors + hs.warnings for hour, hs in self.hourly_stats.items()}

    def get_module_stats(self) -> Dict[str, Dict[str, int]]:
        module_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {'total': 0, 'errors': 0, 'warnings': 0})

        for hs in self.hourly_stats.values():
            for module, count in hs.module_counts.items():
                module_stats[module]['total'] += count
            for module, count in hs.module_errors.items():
                module_stats[module]['errors'] += count
            for module, count in hs.module_warnings.items():
                module_stats[module]['warnings'] += count

        return dict(module_stats)

    def get_overall_summary(self) -> Dict[str, Any]:
        if not self.hourly_stats:
            return {
                'total_entries': 0,
                'total_errors': 0,
                'total_warnings': 0,
                'total_infos': 0,
                'hours_covered': 0,
                'unique_modules': 0,
                'avg_errors_per_hour': 0,
                'avg_warnings_per_hour': 0
            }

        total_infos = sum(hs.infos for hs in self.hourly_stats.values())
        hours_count = len(self.hourly_stats)

        return {
            'total_entries': self.total_entries,
            'total_errors': self.total_errors,
            'total_warnings': self.total_warnings,
            'total_infos': total_infos,
            'hours_covered': hours_count,
            'unique_modules': len(self.all_modules),
            'avg_errors_per_hour': round(self.total_errors / hours_count, 2) if hours_count > 0 else 0,
            'avg_warnings_per_hour': round(self.total_warnings / hours_count, 2) if hours_count > 0 else 0
        }

    def get_error_timeseries(self) -> List[Dict[str, Any]]:
        return [
            {'hour': hour, 'errors': hs.errors, 'warnings': hs.warnings, 'total': hs.total}
            for hour, hs in sorted(self.hourly_stats.items())
        ]
