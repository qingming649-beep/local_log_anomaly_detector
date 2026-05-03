# 本地日志异常检测平台

一个 Python 命令行工具，用于分析日志文件，检测异常峰值。

## 功能特性

- 解析多种日志格式，提取时间、级别、模块名、消息内容
- 按小时统计 ERROR/WARNING 数量
- 基于历史数据检测异常峰值
- 生成 CSV 异常报告和 Markdown 总结报告
- 模块化设计，易于扩展

## 项目结构

```
local_log_anomaly_detector/
├── logs/                    # 日志文件目录（输入）
│   ├── app.log
│   └── server.log
├── output/                  # 输出目录
│   ├── anomaly_report.csv   # 异常详细报告
│   └── summary.md           # 总结报告
├── src/
│   ├── __init__.py
│   ├── parser.py            # 日志解析器
│   ├── stats.py             # 统计器
│   ├── detector.py          # 异常检测器
│   └── reporter.py          # 报告生成器
├── test_detector.py         # 单元测试
├── main.py                  # 主程序入口
└── README.md
```

## 快速开始

```bash
# 运行分析（使用默认配置）
python main.py

# 自定义参数运行
python main.py \
    --logs-dir ./my_logs \
    --output-dir ./results \
    --error-threshold 2.0 \
    --warning-threshold 2.5 \
    --min-data-points 3
```

## 异常检测规则

### 核心算法

**每个小时只与它之前的历史数据对比，不使用未来数据**。

### 详细规则

1. **历史数据要求**
   - 只有当 **历史样本数 >= min_data_points** 时才进行异常检测
   - 默认 min_data_points = 3
   - 例如：第 4 个小时及之后才开始检测（需要前 3 个小时的历史数据）

2. **阈值计算（重点说明）**
   - **异常判定条件**：`当前值 > 历史平均值 × threshold_multiplier`
   - **重要**：必须是**大于**，**刚好等于不算异常**
   - ERROR 阈值：`当前值 > 历史平均值 × error_threshold_multiplier`
   - WARNING 阈值：`当前值 > 历史平均值 × warning_threshold_multiplier`
   - 默认：ERROR = 2.0x，WARNING = 2.5x

   **示例**：
   - 若历史平均 = 1，threshold = 2.0
   - 当前值 = 2 → `2 > 1 × 2` → `2 > 2` → **false** → 不是异常
   - 当前值 = 3 → `3 > 1 × 2` → `3 > 2` → **true** → 是异常

3. **独立统计**
   - ERROR 和 WARNING **分别独立统计和检测**
   - 模块级异常也是独立检测

4. **严重等级**

   | 等级 | 触发条件 |
   |------|----------|
   | CRITICAL | 倍率 >= 5.0x |
   | HIGH | 倍率 >= 3.0x |
   | MEDIUM | 倍率 >= 2.0x |
   | LOW | 倍率 < 2.0x |

### 示例

假设有以下每小时 ERROR 数据：

| 小时 | ERROR 数 | 历史数据 | 历史平均 | 阈值(2x) | 是否异常 |
|------|----------|----------|----------|----------|----------|
| 08:00 | 1 | 无 | - | - | 不检测（历史不足）|
| 09:00 | 1 | [1] | 1.0 | - | 不检测（历史不足3个）|
| 10:00 | 1 | [1, 1] | 1.0 | - | 不检测（历史不足3个）|
| 11:00 | 3 | [1, 1, 1] | 1.0 | 2.0 | **是** (3 > 2.0) |
| 12:00 | 1 | [1, 1, 1, 3] | 1.5 | 3.0 | 否 (1 <= 3.0) |

## 命令行参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--logs-dir` | `logs/` | 日志文件目录 |
| `--output-dir` | `output/` | 报告输出目录 |
| `--error-threshold` | 2.0 | ERROR 异常阈值乘数 |
| `--warning-threshold` | 2.5 | WARNING 异常阈值乘数 |
| `--min-data-points` | 3 | 检测异常所需最小历史数据点数 |

## 测试

```bash
# 运行单元测试
python test_detector.py
```

测试覆盖以下场景：
- 历史样本不足时不判异常
- 恰好等于阈值（2倍）时不判异常
- 超过阈值（>2倍）时报异常
- ERROR 和 WARNING 独立统计检测
- 只使用历史数据，不包含未来数据
- 多个异常点的检测
- 严重等级划分
- 边界情况（空数据、全零历史等）

## 支持的日志格式

支持多种常见日志格式，例如：

```
2026-05-01 08:00:15.123 INFO main - Application started
[2026-05-01 08:00:00.001] INFO server - Server listening on port 8080
2026/05/01 08:00:00 INFO main - Application started
```

解析字段：
- **时间戳**：支持多种日期时间格式
- **日志级别**：INFO, WARNING/WARN, ERROR 等
- **模块名**：日志来源模块
- **消息内容**：日志详细信息

## 输出说明

### anomaly_report.csv

包含所有检测到的异常详细信息：

| 列名 | 说明 |
|------|------|
| Hour | 异常发生的小时 |
| Type | 异常类型（ERROR_SPIKE/WARNING_SPIKE/MODULE_ERROR_SPIKE） |
| Module | 模块名（模块级异常）|
| Current Value | 当前值 |
| Historical Average | 历史平均值 |
| Threshold | 阈值 |
| Ratio | 倍率（当前值/平均值）|
| Severity | 严重程度 |

### summary.md

Markdown 格式的总结报告，包含：
- 概览统计
- 日志级别分布
- 异常检测结果（按严重程度、按类型）
- 模块统计（Top 10）
- 每小时趋势数据

## 扩展

代码采用模块化设计，便于后续扩展：

- 添加新的日志解析格式：修改 `src/parser.py`
- 添加新的异常检测算法：修改 `src/detector.py`
- 添加新的报告格式：修改 `src/reporter.py`
- 添加 Web 仪表盘：基于现有数据 API 层构建

## License

MIT
