import csv
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
from .parser import LogParser
from .stats import LogStatistics
from .detector import AnomalyDetector, Anomaly


class ReportGenerator:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_anomaly_csv(
        self,
        anomalies: Dict[str, List[Anomaly]],
        filename: str = 'anomaly_report.csv'
    ) -> Path:
        output_path = self.output_dir / filename

        all_anomalies: List[Anomaly] = []
        for category, anomaly_list in anomalies.items():
            all_anomalies.extend(anomaly_list)

        all_anomalies.sort(key=lambda a: (a.hour, a.severity), reverse=True)

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'Hour', 'Type', 'Module', 'Current Value', 'Historical Average',
                'Threshold', 'Ratio', 'Severity'
            ])

            for anomaly in all_anomalies:
                writer.writerow([
                    anomaly.hour,
                    anomaly.anomaly_type,
                    anomaly.module if anomaly.module else 'N/A',
                    anomaly.current_value,
                    f'{anomaly.average:.2f}',
                    f'{anomaly.threshold:.2f}',
                    f'{anomaly.ratio:.2f}x',
                    anomaly.severity
                ])

        return output_path

    def generate_summary_markdown(
        self,
        parser_stats: Dict[str, int],
        stats: LogStatistics,
        anomaly_summary: Dict[str, Any],
        anomalies: Dict[str, List[Anomaly]],
        filename: str = 'summary.md'
    ) -> Path:
        output_path = self.output_dir / filename
        overall_stats = stats.get_overall_summary()
        module_stats = stats.get_module_stats()

        sorted_modules = sorted(
            module_stats.items(),
            key=lambda x: x[1]['errors'] + x[1]['warnings'],
            reverse=True
        )[:10]

        all_anomalies: List[Anomaly] = []
        for category, anomaly_list in anomalies.items():
            all_anomalies.extend(anomaly_list)
        all_anomalies.sort(key=lambda a: (a.hour, a.severity), reverse=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('# 日志异常检测报告\n\n')
            f.write(f'**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}\n\n')

            f.write('## 1. 概览\n\n')
            f.write('| 指标 | 数值 |\n')
            f.write('|------|------|\n')
            f.write(f'| 解析的日志条目 | {parser_stats["parsed"]} |\n')
            f.write(f'| 解析失败的行 | {parser_stats["failed"]} |\n')
            f.write(f'| 覆盖的小时数 | {overall_stats["hours_covered"]} |\n')
            f.write(f'| 唯一模块数 | {overall_stats["unique_modules"]} |\n\n')

            f.write('### 1.1 日志级别统计\n\n')
            f.write('| 级别 | 数量 | 占比 |\n')
            f.write('|------|------|------|\n')
            total = overall_stats['total_entries']
            if total > 0:
                f.write(f'| ERROR | {overall_stats["total_errors"]} | {overall_stats["total_errors"]/total*100:.1f}% |\n')
                f.write(f'| WARNING | {overall_stats["total_warnings"]} | {overall_stats["total_warnings"]/total*100:.1f}% |\n')
                f.write(f'| INFO | {overall_stats["total_infos"]} | {overall_stats["total_infos"]/total*100:.1f}% |\n')
            f.write('\n')

            f.write('### 1.2 每小时平均值\n\n')
            f.write(f'- 平均每小时 ERROR 数: {overall_stats["avg_errors_per_hour"]}\n')
            f.write(f'- 平均每小时 WARNING 数: {overall_stats["avg_warnings_per_hour"]}\n\n')

            f.write('## 2. 异常检测结果\n\n')
            f.write(f'**总异常数**: {anomaly_summary["total_anomalies"]}\n\n')

            f.write('### 2.1 按严重程度统计\n\n')
            f.write('| 严重程度 | 数量 |\n')
            f.write('|----------|------|\n')
            sev = anomaly_summary['by_severity']
            f.write(f'| CRITICAL | {sev.get("CRITICAL", 0)} |\n')
            f.write(f'| HIGH | {sev.get("HIGH", 0)} |\n')
            f.write(f'| MEDIUM | {sev.get("MEDIUM", 0)} |\n\n')

            f.write('### 2.2 按类型统计\n\n')
            f.write('| 类型 | 数量 |\n')
            f.write('|------|------|\n')
            by_cat = anomaly_summary['by_category']
            f.write(f'| 小时级 ERROR 峰值 | {by_cat.get("hourly_errors", 0)} |\n')
            f.write(f'| 小时级 WARNING 峰值 | {by_cat.get("hourly_warnings", 0)} |\n')
            f.write(f'| 模块级 ERROR 峰值 | {by_cat.get("module_errors", 0)} |\n\n')

            if all_anomalies:
                f.write('### 2.3 异常详情\n\n')
                f.write('| 时间 | 类型 | 模块 | 当前值 | 平均值 | 倍率 | 严重程度 |\n')
                f.write('|------|------|------|--------|--------|------|----------|\n')

                for anomaly in all_anomalies[:20]:
                    module = anomaly.module if anomaly.module else '-'
                    f.write(f'| {anomaly.hour} | {anomaly.anomaly_type} | {module} | {anomaly.current_value} | {anomaly.average:.2f} | {anomaly.ratio:.2f}x | {anomaly.severity} |\n')

                if len(all_anomalies) > 20:
                    f.write(f'\n*注: 仅显示前 20 条异常，共 {len(all_anomalies)} 条。详见 anomaly_report.csv*\n')
                f.write('\n')

            f.write('## 3. 模块统计 (Top 10)\n\n')
            f.write('| 模块 | 总计 | ERROR | WARNING | INFO |\n')
            f.write('|------|------|-------|---------|------|\n')
            for module, counts in sorted_modules:
                infos = counts['total'] - counts['errors'] - counts['warnings']
                f.write(f'| {module} | {counts["total"]} | {counts["errors"]} | {counts["warnings"]} | {infos} |\n')
            f.write('\n')

            f.write('## 4. 时间序列数据\n\n')
            timeseries = stats.get_error_timeseries()
            f.write('### 4.1 每小时 ERROR/WARNING 趋势\n\n')
            f.write('| 时间 | ERROR | WARNING | 总计 |\n')
            f.write('|------|-------|---------|------|\n')
            for ts in timeseries:
                f.write(f'| {ts["hour"]} | {ts["errors"]} | {ts["warnings"]} | {ts["total"]} |\n')
            f.write('\n')

            f.write('---\n\n')
            f.write('*报告由日志异常检测平台自动生成*\n')

        return output_path

    def generate_all_reports(
        self,
        parser: LogParser,
        stats: LogStatistics,
        detector: AnomalyDetector,
        anomalies: Dict[str, List[Anomaly]]
    ) -> Dict[str, Path]:
        anomaly_summary = detector.get_anomaly_summary(anomalies)

        csv_path = self.generate_anomaly_csv(anomalies)
        md_path = self.generate_summary_markdown(
            parser.get_stats(),
            stats,
            anomaly_summary,
            anomalies
        )

        return {
            'anomaly_report': csv_path,
            'summary': md_path
        }
