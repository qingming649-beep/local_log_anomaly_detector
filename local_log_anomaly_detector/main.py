#!/usr/bin/env python3
import argparse
from pathlib import Path
from src.parser import LogParser
from src.stats import LogStatistics
from src.detector import AnomalyDetector
from src.reporter import ReportGenerator


def main():
    parser = argparse.ArgumentParser(
        description='本地日志异常检测平台 - 分析日志文件，检测异常峰值'
    )
    parser.add_argument(
        '--logs-dir',
        type=Path,
        default=Path('logs'),
        help='日志文件目录 (默认: logs)'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=Path('output'),
        help='输出目录 (默认: output)'
    )
    parser.add_argument(
        '--error-threshold',
        type=float,
        default=2.0,
        help='ERROR 异常阈值乘数 (默认: 2.0，即超过平均值2倍)'
    )
    parser.add_argument(
        '--warning-threshold',
        type=float,
        default=2.5,
        help='WARNING 异常阈值乘数 (默认: 2.5)'
    )
    parser.add_argument(
        '--min-data-points',
        type=int,
        default=3,
        help='异常检测所需最小数据点数 (默认: 3)'
    )

    args = parser.parse_args()

    logs_dir = args.logs_dir
    output_dir = args.output_dir

    if not logs_dir.exists():
        print(f"错误: 日志目录不存在: {logs_dir}")
        print(f"请在 {logs_dir} 目录下放置 .log 文件")
        return 1

    print("=" * 60)
    print("本地日志异常检测平台")
    print("=" * 60)
    print(f"日志目录: {logs_dir.absolute()}")
    print(f"输出目录: {output_dir.absolute()}")
    print(f"ERROR 阈值: {args.error_threshold}x 平均值")
    print(f"WARNING 阈值: {args.warning_threshold}x 平均值")
    print("-" * 60)

    print("\n[1/4] 正在解析日志文件...")
    log_parser = LogParser()
    entries = log_parser.parse_directory(logs_dir)

    if not entries:
        print("错误: 未找到可解析的日志条目")
        return 1

    parser_stats = log_parser.get_stats()
    print(f"  [OK] 解析完成: {parser_stats['parsed']} 条成功, {parser_stats['failed']} 条失败")

    print("\n[2/4] 正在统计日志数据...")
    stats = LogStatistics()
    stats.process_entries(entries)
    overall = stats.get_overall_summary()
    print(f"  [OK] 统计完成:")
    print(f"    - 总条目: {overall['total_entries']}")
    print(f"    - ERROR: {overall['total_errors']}")
    print(f"    - WARNING: {overall['total_warnings']}")
    print(f"    - 覆盖小时: {overall['hours_covered']}")
    print(f"    - 平均每小时 ERROR: {overall['avg_errors_per_hour']}")

    print("\n[3/4] 正在检测异常...")
    detector = AnomalyDetector(
        error_threshold_multiplier=args.error_threshold,
        warning_threshold_multiplier=args.warning_threshold,
        min_data_points=args.min_data_points
    )
    anomalies = detector.detect_all(stats)
    anomaly_summary = detector.get_anomaly_summary(anomalies)
    print(f"  [OK] 异常检测完成:")
    print(f"    - 总异常数: {anomaly_summary['total_anomalies']}")
    sev = anomaly_summary['by_severity']
    if sev.get('CRITICAL', 0) > 0:
        print(f"    - CRITICAL: {sev.get('CRITICAL', 0)}")
    if sev.get('HIGH', 0) > 0:
        print(f"    - HIGH: {sev.get('HIGH', 0)}")
    if sev.get('MEDIUM', 0) > 0:
        print(f"    - MEDIUM: {sev.get('MEDIUM', 0)}")

    print("\n[4/4] 正在生成报告...")
    reporter = ReportGenerator(output_dir)
    report_paths = reporter.generate_all_reports(
        log_parser,
        stats,
        detector,
        anomalies
    )

    print(f"  [OK] 报告已生成:")
    for name, path in report_paths.items():
        print(f"    - {name}: {path.absolute()}")

    print("\n" + "=" * 60)
    print("分析完成!")
    print("=" * 60)

    if anomaly_summary['total_anomalies'] > 0:
        print(f"\n[WARNING] 检测到 {anomaly_summary['total_anomalies']} 个异常，请查看报告详情。")
    else:
        print("\n[OK] 未检测到异常，日志运行正常。")

    print("\n后续可添加 Web 仪表盘功能进行可视化展示。")

    return 0


if __name__ == '__main__':
    exit(main())
