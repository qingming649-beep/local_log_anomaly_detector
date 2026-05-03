import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional


class LogEntry:
    def __init__(
        self,
        timestamp: datetime,
        level: str,
        module: str,
        message: str,
        raw_line: str,
        source_file: str
    ):
        self.timestamp = timestamp
        self.level = level.upper()
        self.module = module
        self.message = message
        self.raw_line = raw_line
        self.source_file = source_file

    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': self.timestamp,
            'level': self.level,
            'module': self.module,
            'message': self.message,
            'raw_line': self.raw_line,
            'source_file': self.source_file,
            'hour': self.timestamp.strftime('%Y-%m-%d %H:00')
        }

    def __repr__(self) -> str:
        return f"LogEntry({self.timestamp}, {self.level}, {self.module})"


class LogParser:
    COMMON_PATTERNS = [
        re.compile(
            r'(?P<timestamp>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[.,]\d+)\s+'
            r'(?P<level>[A-Z]+)\s+'
            r'(?P<module>[\w.]+)\s*[-:]\s*'
            r'(?P<message>.*)$'
        ),
        re.compile(
            r'\[(?P<timestamp>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[.,]\d+)\]\s+'
            r'(?P<level>[A-Z]+)\s+'
            r'(?P<module>[\w.]+)\s*[-:]\s*'
            r'(?P<message>.*)$'
        ),
        re.compile(
            r'(?P<timestamp>\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})\s+'
            r'(?P<level>[A-Z]+)\s+'
            r'(?P<module>[\w.]+)\s*[-:]\s*'
            r'(?P<message>.*)$'
        ),
        re.compile(
            r'(?P<timestamp>\d{2}:\d{2}:\d{2}[.,]\d+)\s+'
            r'(?P<level>[A-Z]+)\s+'
            r'(?P<module>[\w.]+)\s*[-:]\s*'
            r'(?P<message>.*)$'
        ),
    ]

    TIMESTAMP_FORMATS = [
        '%Y-%m-%d %H:%M:%S.%f',
        '%Y-%m-%d %H:%M:%S,%f',
        '%Y/%m/%d %H:%M:%S',
        '%H:%M:%S.%f',
        '%H:%M:%S,%f',
    ]

    def __init__(self):
        self.parsed_count = 0
        self.failed_count = 0

    def parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        for fmt in self.TIMESTAMP_FORMATS:
            try:
                parsed = datetime.strptime(timestamp_str, fmt)
                if parsed.year == 1900:
                    parsed = parsed.replace(year=datetime.now().year)
                return parsed
            except ValueError:
                continue
        return None

    def parse_line(self, line: str, source_file: str) -> Optional[LogEntry]:
        line = line.strip()
        if not line:
            return None

        for pattern in self.COMMON_PATTERNS:
            match = pattern.match(line)
            if match:
                groups = match.groupdict()
                timestamp = self.parse_timestamp(groups['timestamp'])
                if timestamp:
                    self.parsed_count += 1
                    return LogEntry(
                        timestamp=timestamp,
                        level=groups['level'],
                        module=groups['module'],
                        message=groups['message'],
                        raw_line=line,
                        source_file=source_file
                    )

        self.failed_count += 1
        return None

    def parse_file(self, file_path: Path) -> List[LogEntry]:
        entries: List[LogEntry] = []
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    entry = self.parse_line(line, file_path.name)
                    if entry:
                        entries.append(entry)
        except Exception as e:
            print(f"Error reading file {file_path}: {e}")

        return entries

    def parse_directory(self, directory: Path) -> List[LogEntry]:
        all_entries: List[LogEntry] = []
        log_files = list(directory.glob('*.log'))

        if not log_files:
            print(f"No .log files found in {directory}")
            return all_entries

        for log_file in log_files:
            print(f"Parsing: {log_file.name}")
            entries = self.parse_file(log_file)
            all_entries.extend(entries)

        return sorted(all_entries, key=lambda x: x.timestamp)

    def get_stats(self) -> Dict[str, int]:
        return {
            'parsed': self.parsed_count,
            'failed': self.failed_count
        }
