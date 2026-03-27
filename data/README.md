# 数据文件说明

本目录包含医生操作响应延迟画像系统的示例数据。

## 文件列表

| 文件名 | 说明 |
|--------|------|
| `his_operations.csv` | HIS操作日志（13187条记录） |
| `doctor_info.csv` | 医生信息表（20名医生） |
| `quality_indicators.csv` | 医生质量指标（20名医生） |
| `sample_analysis_result.json` | 示例分析输出 |
| `generate_mock_his_log.py` | 模拟数据生成脚本 |

---

## his_operations.csv

HIS操作日志，记录医生的各类操作及响应时延。

### 字段说明

| 字段名 | 类型 | 说明 |
|--------|------|------|
| record_id | string | 记录唯一标识，格式：R+8位数字 |
| patient_id | string | 患者唯一标识，格式：P+6位数字 |
| doctor_id | string | 医生ID，格式：D+科室编号+医生序号（如D0101） |
| department | string | 科室编号，格式：DEPT+2位数字 |
| operation_type | string | 操作类型 |
| operation_time | datetime | 操作时间（格式：YYYY-MM-DD HH:MM:SS） |
| related_time | datetime | 相关时间（如计费确认时间、出院时间等） |
| latency_minutes | int | 时延（分钟），operation_time到related_time的间隔 |
| is_abnormal | bool | 是否异常（True/False） |

### 操作类型

| 类型 | 说明 | 正常时延范围 |
|------|------|--------------|
| order_create | 开医嘱→计费确认 | 均值15分钟，标准差8分钟 |
| progress_note | 入院→病程记录 | 均值480分钟（8小时），标准差240分钟 |
| consult_response | 会诊请求→响应 | 均值60分钟，标准差30分钟 |
| discharge_summary | 出院→小结完成 | 均值240分钟（4小时），标准差120分钟 |

### 数据规模

- 时间范围：2026-01-01 至 2026-04-30（约120天）
- 科室数量：10个
- 医生数量：20名（每科室2名）
- 记录总数：13187条
- 异常率：约10-11%

---

## doctor_info.csv

医生基本信息表。

### 字段说明

| 字段名 | 类型 | 说明 |
|--------|------|------|
| doctor_id | string | 医生ID（与his_operations.csv对应） |
| department | string | 所属科室 |
| name | string | 医生姓名 |
| years_employed | int | 从业年限 |

---

## quality_indicators.csv

医生质量指标表。

### 字段说明

| 字段名 | 类型 | 说明 |
|--------|------|------|
| doctor_id | string | 医生ID |
| infection_rate | float | 院内感染率 |
| complaint_rate | float | 投诉率 |
| avg_length_of_stay | float | 平均住院日 |

---

## sample_analysis_result.json

示例分析输出，包含完整的分析结果结构。

### JSON结构

```json
{
  "timestamp": "分析时间戳",
  "config": "分析配置",
  "latency": {
    "by_doctor": { ... },      // 按医生分组的时延统计
    "global": { ... },         // 全院时延统计
    "summary_table": [ ... ]   // 时延汇总表格
  },
  "anomalies": {
    "by_doctor": { ... },      // 按医生分组的异常检测结果
    "high_risk": [ ... ],      // 高风险医生列表
    "summary": { ... }         // 异常检测汇总
  },
  "clusters": {
    "labels": { ... },         // 医生聚类标签
    "summary": { ... }         // 聚类汇总
  },
  "quality_correlation": {
    "correlations": { ... },   // 相关性分析结果
    "risk_doctors": [ ... ],   // 风险医生列表
    "report": { ... }          // 关联分析报告
  },
  "reports": {
    "doctor_reports": { ... }, // 医生个人报告
    "department_reports": { ... }, // 科室报告
    "summary_report": "..."    // 全院概览报告
  }
}
```

---

## 生成新的模拟数据

如需重新生成模拟数据，运行：

```bash
python data/generate_mock_his_log.py
```

这将重新生成 `his_operations.csv` 和 `doctor_info.csv`。

### 重新生成数据的注意事项

1. 确保随机种子已设置（默认为42）以保证可复现性
2. 如需修改数据规模，编辑 `generate_mock_his_log.py` 中的 `DAYS` 和 `num_ops` 参数
3. 生成后需重新运行分析以更新 `sample_analysis_result.json`
