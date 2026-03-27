# 输出格式说明

## 概述

医生操作响应延迟画像系统支持多种输出格式，包括结构化JSON、结构化CSV和格式化Markdown报告。本文档详细说明各输出格式的字段定义。

## 输出目录结构

```
reports/
├── full_analysis_result.json    # 完整分析结果（JSON）
├── latency_summary.csv          # 时延汇总表
├── anomaly_results.csv          # 异常检测结果
├── clustering_results.csv       # 聚类结果
├── visualizations/              # 可视化图表
│   ├── latency_boxplot.png
│   ├── department_heatmap.png
│   ├── anomaly_timeline.png
│   ├── cluster_distribution.png
│   └── quality_correlation.png
└── reports/                    # Markdown报告
    ├── doctors/
    │   ├── D001_report.md
    │   └── D002_report.md
    ├── department_DEPT01_report.md
    └── hospital_summary_report.md
```

---

## JSON 输出格式

### 完整分析结果 (full_analysis_result.json)

```json
{
  "timestamp": "20260327_155634",
  "latency": {
    "by_doctor": {
      "D001": {
        "doctor_id": "D001",
        "total_operations": 150,
        "operation_counts": {
          "order_create": 80,
          "progress_note": 40,
          "consult_response": 20,
          "discharge_summary": 10
        },
        "overall": {
          "count": 150,
          "mean": 12.5,
          "median": 10.0,
          "p90": 20.0,
          "p95": 25.0,
          "std": 8.2,
          "anomaly_rate": 0.08
        },
        "breakdown": {
          "order_create": {
            "operation_type": "order_create",
            "count": 80,
            "mean": 5.0,
            "median": 4.0,
            "p90": 8.0,
            "p95": 10.0,
            "std": 3.5,
            "anomaly_rate": 0.05,
            "min": 1.0,
            "max": 45.0
          },
          "progress_note": {
            "operation_type": "progress_note",
            "count": 40,
            "mean": 30.0,
            "median": 25.0,
            "p90": 50.0,
            "p95": 60.0,
            "std": 15.0,
            "anomaly_rate": 0.10,
            "min": 10.0,
            "max": 600.0
          },
          "consult_response": {
            "operation_type": "consult_response",
            "count": 20,
            "mean": 45.0,
            "median": 40.0,
            "p90": 80.0,
            "p95": 90.0,
            "std": 20.0,
            "anomaly_rate": 0.15,
            "min": 15.0,
            "max": 180.0
          },
          "discharge_summary": {
            "operation_type": "discharge_summary",
            "count": 10,
            "mean": 60.0,
            "median": 55.0,
            "p90": 90.0,
            "p95": 100.0,
            "std": 25.0,
            "anomaly_rate": 0.20,
            "min": 30.0,
            "max": 200.0
          }
        }
      }
    },
    "global": {
      "total_doctors": 200,
      "total_operations": 25000,
      "operation_types": {
        "order_create": 15000,
        "progress_note": 5000,
        "consult_response": 3000,
        "discharge_summary": 2000
      },
      "overall_mean": 15.2,
      "overall_median": 12.0,
      "avg_anomaly_rate": 0.10,
      "departments": ["DEPT01", "DEPT02", "DEPT03"]
    },
    "summary_table": [
      {
        "doctor_id": "D001",
        "department": "DEPT01",
        "order_create_mean": 5.0,
        "order_create_count": 80,
        "progress_note_mean": 30.0,
        "progress_note_count": 40,
        "consult_response_mean": 45.0,
        "consult_response_count": 20,
        "discharge_summary_mean": 60.0,
        "discharge_summary_count": 10,
        "overall_mean": 12.5
      }
    ]
  },
  "anomaly": {
    "by_doctor": {
      "D001": {
        "doctor_id": "D001",
        "anomaly_score": 35.0,
        "anomaly_type": "volatility_high",
        "zscore_anomaly_count": 5,
        "iqr_anomaly_count": 8,
        "details": {
          "total_operations": 150,
          "operation_counts": {...},
          "overall_stats": {...},
          "zscore_threshold": 2.0,
          "iqr_k": 1.5,
          "breakdown": {...}
        }
      }
    },
    "high_risk": [
      {
        "doctor_id": "D005",
        "anomaly_score": 72.0,
        "anomaly_type": "speed_slow"
      }
    ],
    "summary": {
      "total_doctors": 200,
      "high_risk_count": 15,
      "avg_anomaly_score": 28.5,
      "max_anomaly_score": 72.0,
      "min_anomaly_score": 5.0,
      "anomaly_type_distribution": {
        "normal": 150,
        "speed_slow": 25,
        "volatility_high": 15,
        "occasional_timeout": 10
      },
      "high_risk_doctors": [...]
    }
  },
  "clustering": {
    "by_doctor": {
      "D001": {
        "doctor_id": "D001",
        "cluster_id": 0,
        "cluster_label": "efficient",
        "distances": {0: 0.5, 1: 2.3, 2: 3.1, 3: 4.2},
        "features": {
          "order_create_mean": 5.0,
          "progress_note_mean": 30.0,
          "consult_response_mean": 45.0,
          "discharge_summary_mean": 60.0,
          "overall_mean": 12.5,
          "overall_std": 8.2,
          "overall_anomaly_rate": 0.08,
          "total_operations": 150
        }
      }
    },
    "n_clusters": 4,
    "cluster_labels": {
      "0": "efficient",
      "1": "volatile",
      "2": "slow",
      "3": "normal"
    },
    "cluster_counts": {
      "efficient": 50,
      "volatile": 30,
      "slow": 25,
      "normal": 95
    },
    "centroids": [[...], [...], [...], [...]],
    "feature_names": ["order_create_mean", "progress_note_mean", ...]
  },
  "quality": {
    "correlation": {
      "doctor_count": 200,
      "correlations": {
        "overall_mean": {
          "infection_rate": 0.72,
          "complaint_rate": 0.65,
          "avg_length_of_stay": 0.80
        },
        "order_create_mean": {...},
        "progress_note_mean": {...}
      },
      "significance": {
        "overall_mean": {
          "infection_rate": 0.001,
          "complaint_rate": 0.003,
          "avg_length_of_stay": 0.0001
        }
      },
      "interpretation": [
        "综合时延与感染率呈强正相关 (r=0.720, p=0.0010)",
        "综合时延与平均住院日呈强正相关 (r=0.800, p=0.0001)"
      ]
    },
    "risk_doctors": [
      {
        "doctor_id": "D005",
        "department": "DEPT02",
        "risk_score": 85,
        "risk_factors": [
          "综合时延偏高(85.2min > P75)",
          "感染率偏高(3.2%)",
          "时延与质量指标双重异常(高危)"
        ],
        "latency_mean": 85.2,
        "infection_rate": 0.032,
        "complaint_rate": 0.015,
        "avg_length_of_stay": 9.5,
        "risk_level": "高危"
      }
    ],
    "report": {...}
  },
  "visualizations": {
    "boxplot": "reports/visualizations/latency_boxplot.png",
    "heatmap": "reports/visualizations/department_heatmap.png",
    "timeline": "reports/visualizations/anomaly_timeline.png",
    "cluster": "reports/visualizations/cluster_distribution.png",
    "quality": "reports/visualizations/quality_correlation.png"
  }
}
```

---

## CSV 输出格式

### 时延汇总表 (latency_summary.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| doctor_id | string | 医生ID |
| department | string | 科室 |
| order_create_mean | float | 医嘱开立平均时延（分钟） |
| order_create_count | int | 医嘱开立次数 |
| progress_note_mean | float | 病程记录平均时延（分钟） |
| progress_note_count | int | 病程记录次数 |
| consult_response_mean | float | 会诊响应平均时延（分钟） |
| consult_response_count | int | 会诊响应次数 |
| discharge_summary_mean | float | 出院小结平均时延（分钟） |
| discharge_summary_count | int | 出院小结次数 |
| overall_mean | float | 总体平均时延（分钟） |

示例：
```csv
doctor_id,department,order_create_mean,order_create_count,progress_note_mean,progress_note_count,consult_response_mean,consult_response_count,discharge_summary_mean,discharge_summary_count,overall_mean
D001,DEPT01,5.0,80,30.0,40,45.0,20,60.0,10,12.5
D002,DEPT01,6.5,75,35.0,38,50.0,18,65.0,12,15.2
D003,DEPT02,8.0,70,40.0,35,55.0,22,70.0,8,18.5
```

### 异常检测结果 (anomaly_results.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| doctor_id | string | 医生ID |
| anomaly_score | float | 综合异常评分（0-100） |
| anomaly_type | string | 异常类型 |
| total_operations | int | 总操作数 |
| mean_latency | float | 平均时延（分钟） |
| anomaly_rate | float | 异常率 |

示例：
```csv
doctor_id,anomaly_score,anomaly_type,total_operations,mean_latency,anomaly_rate
D001,35.0,volatility_high,150,12.5,0.08
D002,28.5,normal,145,11.2,0.06
D003,72.0,speed_slow,120,35.2,0.25
D004,65.0,occasional_timeout,130,28.0,0.18
```

### 聚类结果 (clustering_results.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| doctor_id | string | 医生ID |
| cluster_id | int | 聚类ID |
| cluster_label | string | 聚类标签 |

示例：
```csv
doctor_id,cluster_id,cluster_label
D001,0,efficient
D002,3,normal
D003,2,slow
D004,1,volatile
```

---

## Markdown 报告格式

### 医生报告 (D001_report.md)

```markdown
# 医生 D001 绩效分析报告

## 一、基本情况

本报告基于统计周期内的操作日志数据，对医生 D001 的关键操作响应时延进行综合分析。共监测到150次关键操作，涉及医嘱开立、病程记录、会诊响应及出院小结等核心环节。

## 二、时延统计

| 指标 | 数值 |
|------|------|
| 总操作数 | 150 次 |
| 平均时延 | 12.5 分钟 |
| 中位数时延 | 10.0 分钟 |
| P90时延 | 20.0 分钟 |
| P95时延 | 25.0 分钟 |
| 异常率 | 8.00% |

**分类指标：**
- 医嘱开立：80次，平均5.0分钟，异常率5%
- 病程记录：40次，平均30.0分钟，异常率10%
- 会诊响应：20次，平均45.0分钟，异常率15%
- 出院小结：10次，平均60.0分钟，异常率20%

## 三、异常分析

- **异常评分**：35.0/100（低风险）
- **异常类型**：波动性较大
- **工作模式**：波动型

## 四、评估结论

该医生的整体时延表现处于可控范围，但会诊响应和出院小结环节存在一定波动性。医嘱开立环节表现稳定，平均响应时间优于科室平均水平。建议关注会诊响应环节的流程优化，必要时可与相关科室协调提升会诊效率。

---
*本报告由医生操作响应延迟画像系统自动生成*
```

### 科室报告 (department_DEPT01_report.md)

```markdown
# 科室 DEPT01 绩效汇总报告

## 一、科室概况

- 科室ID：DEPT01
- 在岗医生数：15人
- 统计周期内总操作数：1500次

## 二、汇总指标

| 指标 | 数值 |
|------|------|
| 平均时延均值 | 18.5 分钟 |
| 平均异常率 | 12.00% |

## 三、科室内医生概况

本科室医生整体表现呈分层态势：
- 表现优异（D001）：平均时延12.5分钟，异常率8%
- 表现良好（D002）：平均时延15.0分钟，异常率10%
- 需重点关注（D003）：平均时延28.0分钟，异常率25%

## 四、评估结论

科室整体时延管理处于中等水平，大多数医生表现正常。科室内存在一定差异，建议科室主任关注高异常率医生的工作状态，同时推广优秀医生的高效工作方法，促进科室内经验共享。

---
*本报告由医生操作响应延迟画像系统自动生成*
```

### 全院报告 (hospital_summary_report.md)

```markdown
# 全院绩效概览报告

## 一、全院汇总

| 指标 | 数值 |
|------|------|
| 在岗医生总数 | 200 人 |
| 统计周期内总操作数 | 25000 次 |
| 全院平均时延 | 15.2 分钟 |
| 全院中位数时延 | 12.0 分钟 |
| 全院平均异常率 | 10.00% |
| 覆盖科室数 | 20 个 |

## 二、风险分布

- 高风险医生（异常评分≥50）：15人
- 占总人数比例：7.5%

高风险医生主要集中在以下科室和个人，需重点关注。

## 三、高风险医生名单

1. D005 - 评分72.0（速度偏慢）
2. D015 - 评分65.0（偶发超时）

## 四、评估结论

全院时延管理整体处于可控状态，但存在一定比例的高风险医生（7.5%）。建议医务科建立分级管理机制，对高风险医生开展绩效辅导，对中风险医生进行定期跟踪。同时可组织高效科室分享经验，促进全院整体水平提升。

---
*本报告由医生操作响应延迟画像系统自动生成*
```

---

## 批量分析JSON格式 (batch模式)

```json
{
  "batch_id": "batch_20260327_155634",
  "timestamp": "2026-03-27T15:56:34.123456",
  "total_doctors": 3,
  "latency": {
    "by_doctor": {
      "D001": {
        "doctor_id": "D001",
        "total_operations": 150,
        "overall": {
          "count": 150,
          "mean": 12.5,
          "median": 10.0,
          "p95": 25.0,
          "anomaly_rate": 0.08
        }
      }
    },
    "summary_table": [...]
  },
  "anomaly": {
    "by_doctor": {
      "D001": {
        "doctor_id": "D001",
        "anomaly_score": 35.0,
        "anomaly_type": "volatility_high"
      }
    },
    "summary": {
      "total_doctors": 3,
      "high_risk_count": 0,
      "avg_anomaly_score": 28.5
    }
  }
}
```

---

## 异常类型说明

| 类型 | 值 | 描述 |
|------|-----|------|
| 速度慢 | `speed_slow` | 均值显著高于基准 |
| 波动大 | `volatility_high` | 标准差显著高于基准 |
| 偶发超时 | `occasional_timeout` | P95高但均值正常 |
| 正常 | `normal` | 无明显异常 |

## 聚类标签说明

| 标签 | 值 | 描述 |
|------|-----|------|
| 高效型 | `efficient` | 低均值、低异常率 |
| 波动型 | `volatile` | 高标准差 |
| 缓慢型 | `slow` | 高均值 |
| 正常型 | `normal` | 中均值、中标准差 |

## 风险等级说明

| 等级 | 评分范围 | 说明 |
|------|----------|------|
| 高危 | ≥70 | 需要重点关注和绩效辅导 |
| 中危 | 40-69 | 需要定期跟踪 |
| 低危 | <40 | 整体可控 |
