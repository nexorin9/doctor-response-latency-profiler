# API 接口说明

## 概述

医生操作响应延迟画像系统提供 Python API 接口，支持数据加载、时延计算、异常检测、聚类分析、质量关联和报告生成等完整分析流程。

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

```python
from src import DoctorLatencyProfiler, ProfilerConfig

# 创建分析引擎
profiler = DoctorLatencyProfiler(
    operations_csv='data/his_operations.csv',
    doctor_info_csv='data/doctor_info.csv',
    quality_csv='data/quality_indicators.csv'
)

# 加载数据
profiler.load_data()

# 运行完整分析
results = profiler.run_full_analysis()

# 保存结果
profiler.save_results(results, 'reports/')
```

## 核心类

### DoctorLatencyProfiler

主分析引擎类，整合所有分析模块。

```python
from src import DoctorLatencyProfiler, ProfilerConfig

# 方式一：直接传参
profiler = DoctorLatencyProfiler(
    operations_csv='data/his_operations.csv',
    doctor_info_csv='data/doctor_info.csv',
    quality_csv='data/quality_indicators.csv',
    zscore_threshold=2.0,
    iqr_k=1.5,
    n_clusters=4,
    output_dir='reports'
)

# 方式二：使用配置对象
config = ProfilerConfig(
    operations_csv='data/his_operations.csv',
    zscore_threshold=2.0
)
profiler = DoctorLatencyProfiler(config=config)
```

#### 方法

##### load_data()

加载数据文件。

```python
profiler.load_data(
    operations_csv='data/his_operations.csv',
    doctor_info_csv='data/doctor_info.csv',
    quality_csv='data/quality_indicators.csv'
)
```

##### compute_latencies(doctor_ids=None)

计算时延指标。

```python
latency_results = profiler.compute_latencies(doctor_ids=['D001', 'D002'])
# 返回: {'by_doctor': {...}, 'global': {...}, 'summary_table': DataFrame}
```

##### detect_anomalies(doctor_ids=None)

检测时延异常。

```python
anomaly_results = profiler.detect_anomalies(doctor_ids=['D001', 'D002'])
# 返回: {'by_doctor': {...}, 'high_risk': [...], 'summary': {...}}
```

##### cluster_doctors(n_clusters=None)

对医生进行聚类分析。

```python
cluster_results = profiler.cluster_doctors(n_clusters=4)
# 返回: {'by_doctor': {...}, 'n_clusters': 4, 'cluster_labels': {...}, ...}
```

##### correlate_quality()

质量指标关联分析。

```python
quality_results = profiler.correlate_quality()
# 返回: {'correlation': {...}, 'risk_doctors': [...], 'report': {...}}
```

##### generate_report(doctor_ids=None, report_type='doctor')

生成分析报告。

```python
# 医生报告
reports = profiler.generate_report(
    doctor_ids=['D001'],
    report_type='doctor'
)

# 科室报告
reports = profiler.generate_report(
    report_type='department',
    dept_id='DEPT01'
)

# 全院报告
reports = profiler.generate_report(report_type='summary')
```

##### run_full_analysis(doctor_ids=None, output_dir='reports', include_reports=True, visualize=False)

运行完整分析流程。

```python
results = profiler.run_full_analysis(
    doctor_ids=None,      # None 表示全院
    output_dir='reports',
    include_reports=True,
    visualize=True       # 生成可视化图表
)
```

##### save_results(results, output_dir)

保存分析结果。

```python
profiler.save_results(results, 'reports/')
```

##### batch_analyze(doctor_ids)

批量分析多个医生。

```python
batch_results = profiler.batch_analyze(doctor_ids=['D001', 'D002', 'D003'])
```

##### analyze_department(dept_id)

分析整个科室。

```python
dept_results = profiler.analyze_department(dept_id='DEPT01')
```

---

## 数据加载模块 (data_loader)

```python
from src import load_operations, load_doctor_info, filter_operations_by_date_range

# 加载操作日志
df = load_operations('data/his_operations.csv')

# 加载医生信息
doctor_df = load_doctor_info('data/doctor_info.csv')

# 按日期范围过滤
filtered_df = filter_operations_by_date_range(
    df,
    start_date='2026-01-01',
    end_date='2026-03-01'
)
```

### 函数列表

| 函数 | 说明 |
|------|------|
| `load_operations(csv_path)` | 加载HIS操作日志CSV |
| `load_doctor_info(csv_path)` | 加载医生信息CSV |
| `filter_operations_by_doctor(df, doctor_id)` | 按医生ID筛选 |
| `filter_operations_by_type(df, operation_type)` | 按操作类型筛选 |
| `filter_operations_by_date_range(df, start_date, end_date)` | 按日期范围筛选 |
| `get_operation_types(df)` | 获取所有操作类型 |
| `get_doctor_ids(df)` | 获取所有医生ID |
| `sample_operations(df, max_records, threshold)` | 数据采样 |
| `get_data_stats(df)` | 获取数据统计信息 |

---

## 时延计算模块 (latency_engine)

```python
from src import (
    calculate_overall_doctor_latency,
    calculate_department_latency,
    calculate_global_latency,
    get_latency_summary_table,
    OP_ORDER_CREATE, OP_PROGRESS_NOTE,
    OP_CONSULT_RESPONSE, OP_DISCHARGE_SUMMARY
)

# 计算单个医生时延
latency = calculate_overall_doctor_latency(df, 'D001', include_breakdown=True)

# 计算科室时延
dept_latency = calculate_department_latency(df, 'DEPT01')

# 计算全院时延
global_latency = calculate_global_latency(df)

# 获取时延汇总表
summary_table = get_latency_summary_table(df)
```

### 操作类型常量

| 常量 | 值 | 说明 |
|------|-----|------|
| `OP_ORDER_CREATE` | `'order_create'` | 医嘱开立 |
| `OP_PROGRESS_NOTE` | `'progress_note'` | 病程记录 |
| `OP_CONSULT_RESPONSE` | `'consult_response'` | 会诊响应 |
| `OP_DISCHARGE_SUMMARY` | `'discharge_summary'` | 出院小结 |

### 时延阈值 (LATENCY_THRESHOLDS)

| 操作类型 | 阈值（分钟） | 说明 |
|----------|-------------|------|
| order_create | 30 | 医嘱到计费：30分钟内正常 |
| progress_note | 480 | 入院到病程：8小时内正常 |
| consult_response | 120 | 会诊响应：2小时内正常 |
| discharge_summary | 1440 | 出院到小结：24小时内正常 |

---

## 异常检测模块 (anomaly_detector)

```python
from src import (
    detect_zscore_anomaly,
    detect_iqr_anomaly,
    compute_anomaly_score,
    get_anomaly_type,
    detect_doctor_anomaly,
    detect_batch_anomalies,
    get_high_risk_doctors,
    summarize_anomaly_detection,
    AnomalyResult
)

# Z-score异常检测
zscore_indices, zscores = detect_zscore_anomaly(series, threshold=2.0)

# IQR异常检测
iqr_indices, flags = detect_iqr_anomaly(series, k=1.5)

# 计算综合异常评分
anomaly_score = compute_anomaly_score(latency_dict)

# 判断异常类型
anomaly_type = get_anomaly_type(latency_dict)

# 检测单个医生异常
result = detect_doctor_anomaly(df, 'D001')

# 批量检测
results = detect_batch_anomalies(df, doctor_ids=['D001', 'D002'])

# 获取高风险医生
high_risk = get_high_risk_doctors(results, score_threshold=50.0)

# 生成汇总报告
summary = summarize_anomaly_detection(results)
```

### 异常类型

| 常量 | 值 | 说明 |
|------|-----|------|
| `ANOMALY_TYPE_SPEED_SLOW` | `'speed_slow'` | 速度慢 |
| `ANOMALY_TYPE_VOLATILITY_HIGH` | `'volatility_high'` | 波动大 |
| `ANOMALY_TYPE_OCCASIONAL_TIMEOUT` | `'occasional_timeout'` | 偶发超时 |
| `ANOMALY_TYPE_NORMAL` | `'normal'` | 正常 |

---

## 聚类分析模块 (clustering)

```python
from src import (
    extract_features,
    normalize_features,
    cluster_doctors,
    label_clusters,
    cluster_analysis,
    ClusteringResult,
    CLUSTER_LABEL_EFFICIENT,
    CLUSTER_LABEL_VOLATILE,
    CLUSTER_LABEL_SLOW,
    CLUSTER_LABEL_NORMAL
)

# 提取特征
features = extract_features(latency_df)

# 标准化特征
normalized = normalize_features(features)

# K-means聚类
labels, centroids, feature_names = cluster_doctors(normalized, n_clusters=4)

# 为聚类生成标签
cluster_labels = label_clusters(labels, centroids, feature_names)

# 执行完整聚类流程
cluster_result = cluster_analysis(latency_df, n_clusters=4)
```

### 聚类标签

| 常量 | 值 | 说明 |
|------|-----|------|
| `CLUSTER_LABEL_EFFICIENT` | `'efficient'` | 高效型 |
| `CLUSTER_LABEL_VOLATILE` | `'volatile'` | 波动型 |
| `CLUSTER_LABEL_SLOW` | `'slow'` | 缓慢型 |
| `CLUSTER_LABEL_NORMAL` | `'normal'` | 正常型 |

---

## 质量关联模块 (quality_correlator)

```python
from src import (
    load_quality_data,
    correlate_latency_quality,
    identify_risk_doctors,
    generate_correlation_report,
    RISK_THRESHOLDS
)

# 加载质量指标
quality_df = load_quality_data('data/quality_indicators.csv')

# 计算相关性
correlation = correlate_latency_quality(latency_df, quality_df)

# 识别风险医生
risk_doctors = identify_risk_doctors(
    latency_df,
    quality_df,
    latency_threshold_percentile=75
)

# 生成完整关联报告
report = generate_correlation_report(latency_df, quality_df)
```

### 风险阈值 (RISK_THRESHOLDS)

| 指标 | 阈值 | 说明 |
|------|------|------|
| infection_rate_high | 0.025 | 感染率高于2.5%视为高风险 |
| complaint_rate_high | 0.020 | 投诉率高于2%视为高风险 |
| avg_length_of_stay_high | 8.0 | 平均住院日高于8天视为高风险 |
| latency_high_percentile | 75 | 时延高于75分位视为异常 |

---

## 报告生成模块 (report_generator)

```python
from src import (
    generate_doctor_report,
    generate_department_report,
    generate_summary_report,
    save_report,
    ReportConfig,
    REPORT_LEVEL_CONCISE,
    REPORT_LEVEL_DETAILED,
    REPORT_LEVEL_SUBMISSION
)

# 配置报告参数
config = ReportConfig(
    model='gpt-4o-mini',
    temperature=0.3,
    max_tokens=2000,
    provider='openai',
    report_level='detailed'
)

# 生成医生报告
doctor_report = generate_doctor_report(
    doctor_id='D001',
    latency_stats=latency_dict,
    anomaly_score=35.0,
    anomaly_type='volatility_high',
    cluster_label='volatile',
    config=config
)

# 生成科室报告
dept_report = generate_department_report(
    dept_id='DEPT01',
    doctor_list=doctor_list,
    dept_stats=dept_stats,
    config=config
)

# 生成全院报告
summary_report = generate_summary_report(
    all_doctors=all_doctors_list,
    overall_stats=global_stats,
    config=config
)

# 保存报告
save_report(report, 'output/report.md', format='markdown')
```

### 报告级别

| 常量 | 值 | 说明 |
|------|-----|------|
| `REPORT_LEVEL_CONCISE` | `'concise'` | 简洁版（约150-200字） |
| `REPORT_LEVEL_DETAILED` | `'detailed'` | 详细版（约300-500字） |
| `REPORT_LEVEL_SUBMISSION` | `'submission'` | 提交版（约500-800字） |

---

## 可视化模块 (visualizer)

```python
from src import (
    plot_doctor_latency,
    plot_latency_boxplot,
    plot_department_heatmap,
    plot_anomaly_timeline,
    plot_cluster_distribution,
    plot_quality_correlation,
    generate_all_visualizations
)

# 医生时延柱状图
plot_doctor_latency('D001', latency_stats, 'output/doctor_D001.png')

# 全体医生箱线图
plot_latency_boxplot(all_doctors_latency, 'output/boxplot.png')

# 科室时延热力图
plot_department_heatmap(dept_latency, 'output/heatmap.png')

# 时延异常时间线
plot_anomaly_timeline(latency_df, 'output/timeline.png')

# 聚类分布图
plot_cluster_distribution(cluster_results, 'output/cluster.png')

# 质量相关性图
plot_quality_correlation(latency_df, quality_df, 'output/quality.png')

# 生成所有可视化
all_viz = generate_all_visualizations(
    latency_df,
    output_dir='output/',
    cluster_results=cluster_results,
    quality_df=quality_df,
    doctor_latency_stats=latency_stats
)
```

---

## 配置管理模块 (config)

```python
from src import (
    load_config,
    config_to_profiler_config,
    validate_config,
    print_config,
    ProfilerSettings,
    DataConfig,
    AnomalyConfig,
    ClusteringConfig,
    LLMConfig,
    PerformanceConfig,
    OutputConfig,
    VisualizationConfig
)

# 从YAML文件加载配置
settings = load_config('config.yaml')

# 转换为ProfilerConfig格式
config_dict = config_to_profiler_config(settings)

# 验证配置
warnings = validate_config(settings)
for w in warnings:
    print(f"警告: {w}")

# 打印配置
print_config(settings)
```

### 配置类

- `DataConfig`: 数据文件配置
- `AnomalyConfig`: 异常检测配置
- `ClusteringConfig`: 聚类分析配置
- `LLMConfig`: LLM报告生成配置
- `PerformanceConfig`: 性能优化配置
- `OutputConfig`: 输出配置
- `VisualizationConfig`: 可视化配置
- `ProfilerSettings`: 完整分析引擎配置

---

## 命令行接口 (CLI)

```bash
# 单医生分析
python -m src.main --operations data/his_operations.csv --doctor-id D001

# 科室分析
python -m src.main --operations data/his_operations.csv --dept-id DEPT01 --report-type department

# 全院分析
python -m src.main --operations data/his_operations.csv --all --output reports/

# 带可视化
python -m src.main --operations data/his_operations.csv --all --visualize

# 使用配置文件
python -m src.main --config config.yaml

# 批量分析模式
python -m src.main --operations data/his_operations.csv --batch --batch-file doctor_ids.txt
```

### CLI 参数

| 参数 | 说明 |
|------|------|
| `--operations`, `--doctor-info`, `--quality` | 数据文件路径 |
| `--doctor-id`, `--dept-id` | 分析目标 |
| `--all` | 分析所有医生 |
| `--start-date`, `--end-date` | 日期范围 |
| `--zscore-threshold`, `--iqr-k` | 异常检测参数 |
| `--n-clusters` | 聚类数量 |
| `--report-type` | 报告类型 (doctor/department/summary/all) |
| `--output` | 输出目录 |
| `--format` | 输出格式 (markdown/json/txt) |
| `--visualize` | 生成可视化 |
| `--config` | 配置文件路径 |
| `--llm-provider`, `--llm-model`, `--llm-temperature` | LLM配置 |

---

## 数据格式

### HIS操作日志 (his_operations.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| doctor_id | string | 医生ID |
| operation_type | string | 操作类型 |
| operation_time | datetime | 操作时间 |
| related_time | datetime | 关联时间 |
| latency_minutes | float | 时延（分钟） |
| department | string | 科室 |

### 医生信息 (doctor_info.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| doctor_id | string | 医生ID |
| department | string | 科室 |
| name | string | 姓名（可选） |
| hire_year | int | 入职年份（可选） |

### 质量指标 (quality_indicators.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| doctor_id | string | 医生ID |
| infection_rate | float | 感染率 |
| complaint_rate | float | 投诉率 |
| avg_length_of_stay | float | 平均住院日 |
