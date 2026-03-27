# 算法说明

## 概述

本文档详细介绍医生操作响应延迟画像系统中使用的核心算法，包括时延计算、异常检测、聚类分析和质量关联分析的具体方法和实现细节。

---

## 1. 时延计算算法

### 1.1 基本概念

时延（Latency）是指医生执行某项医疗操作所需的时间。系统追踪以下四种关键操作的时延：

| 操作类型 | 英文标识 | 开始事件 | 结束事件 | 正常阈值 |
|----------|----------|----------|----------|----------|
| 医嘱开立 | order_create | 医嘱创建时间 | 计费确认时间 | 30分钟 |
| 病程记录 | progress_note | 患者入院时间 | 病程记录完成时间 | 480分钟（8小时） |
| 会诊响应 | consult_response | 会诊请求发出时间 | 会诊响应完成时间 | 120分钟（2小时） |
| 出院小结 | discharge_summary | 患者实际出院时间 | 出院小结完成时间 | 1440分钟（24小时） |

### 1.2 时延计算公式

对于每条操作记录，时延计算公式为：

```
latency_minutes = (related_time - operation_time).total_seconds() / 60
```

### 1.3 时延统计指标

对每个医生的时延数据，计算以下统计指标：

| 指标 | 计算方法 | 说明 |
|------|----------|------|
| count | 数据条数 | 有效操作记录数 |
| mean | Σ(latency) / count | 平均时延 |
| median | 中位数 | 50%分位数 |
| p90 | quantile(0.90) | 90%分位数 |
| p95 | quantile(0.95) | 95%分位数 |
| std | sqrt(Σ(latency - mean)² / (n-1)) | 标准差 |
| anomaly_rate | count(latency > threshold) / count | 异常率 |
| min | min(latency) | 最小值 |
| max | max(latency) | 最大值 |

### 1.4 向量化优化

系统使用pandas向量化操作进行时延计算，避免Python循环，提升大数据量处理性能：

```python
# 向量化计算示例
latency_df['latency_minutes'] = (
    pd.to_datetime(latency_df['related_time']) -
    pd.to_datetime(latency_df['operation_time'])
).dt.total_seconds() / 60

# 分组统计
grouped = latency_df.groupby(['doctor_id', 'operation_type'])['latency_minutes']
stats = grouped.agg(['mean', 'count', 'std', 'median', lambda x: x.quantile(0.95)])
```

---

## 2. 异常检测算法

### 2.1 Z-Score 异常检测

Z-Score方法基于正态分布假设，识别偏离均值过远的数据点。

**公式：**

```
z_score = (x - mean) / std
```

**判定规则：**
- |z_score| > threshold（默认2.0）→ 异常
- threshold=2.0 时，约95%的数据落在正常范围
- threshold=3.0 时，约99.7%的数据落在正常范围

**优点：** 计算简单，适用于近似正态分布的数据
**缺点：** 对极端值敏感，不适用于严重偏态分布

### 2.2 IQR（四分位距）异常检测

IQR方法基于数据的分布特征，不依赖正态分布假设。

**公式：**

```
Q1 = 25%分位数
Q3 = 75%分位数
IQR = Q3 - Q1
lower_bound = Q1 - k * IQR
upper_bound = Q3 + k * IQR
```

**判定规则：**
- value < lower_bound 或 value > upper_bound → 异常
- k=1.5 时，识别"内围值"边界（较为宽松）
- k=3.0 时，识别"外围值"边界（较为严格）

**优点：** 对极端值和偏态分布鲁棒
**缺点：** 在数据量较少时不够稳定

### 2.3 综合异常评分

系统结合多个维度计算综合异常评分（0-100分）：

**评分维度与权重：**

| 维度 | 权重 | 计算方法 |
|------|------|----------|
| 均值偏离度 | 35% | min(mean / benchmark, 2.0) * 50 |
| 标准差/波动度 | 25% | min(std / benchmark, 2.0) * 50 |
| 异常率 | 25% | min(anomaly_rate / benchmark, 2.0) * 50 |
| P95分位数 | 15% | min(p95 / benchmark, 2.0) * 50 |

**基准值：**

| 指标 | 基准值 |
|------|--------|
| mean | 60.0 分钟 |
| std | 45.0 分钟 |
| anomaly_rate | 15% |
| p95 | 150.0 分钟 |

**最终评分：**

```
anomaly_score = Σ(dimension_score * weight)
anomaly_score = max(0, min(100, anomaly_score))  # 截断到[0, 100]
```

### 2.4 异常类型判定

根据各维度偏离程度，判定异常类型：

| 条件 | 异常类型 | 说明 |
|------|----------|------|
| mean_ratio ≥ 1.3 且 std_ratio < 1.3 | speed_slow | 速度慢 |
| std_ratio ≥ 1.3 且 mean_ratio < 1.3 | volatility_high | 波动大 |
| std_ratio ≥ 1.3 且 mean_ratio ≥ 1.3 | speed_slow | 速度慢（主要问题） |
| p95_ratio ≥ 1.3 且 mean_ratio < 1.3 | occasional_timeout | 偶发超时 |
| skewness ≥ 1.5 且 anomaly_rate > 0.1 | occasional_timeout | 偏态分布 |

其中：
- mean_ratio = mean / 60.0
- std_ratio = std / 45.0
- p95_ratio = p95 / 150.0
- skewness = p95 / mean

---

## 3. 聚类分析算法

### 3.1 特征提取

系统从时延数据中提取多维特征向量用于聚类：

**特征列表：**

| 特征名 | 说明 | 计算方式 |
|--------|------|----------|
| order_create_mean | 医嘱开立平均时延 | 分组均值 |
| progress_note_mean | 病程记录平均时延 | 分组均值 |
| consult_response_mean | 会诊响应平均时延 | 分组均值 |
| discharge_summary_mean | 出院小结平均时延 | 分组均值 |
| overall_mean | 总体平均时延 | 全局均值 |
| overall_std | 总体标准差 | 全局标准差 |
| overall_anomaly_rate | 总体异常率 | 异常记录比例 |
| total_operations | 总操作数 | 计数 |

### 3.2 特征标准化

使用Min-Max标准化将特征缩放到[0, 1]范围：

```
normalized_value = (value - min) / (max - min)
```

处理步骤：
1. 对每个数值特征，计算min和max
2. 如果max=min（所有值相同），设为1避免除零
3. 向量化计算所有特征

### 3.3 K-Means聚类

使用scikit-learn实现的K-Means算法：

**参数：**
- n_clusters: 聚类数量（默认4）
- n_init: 初始化次数（默认10）
- max_iter: 最大迭代次数（默认300）
- random_state: 随机种子（默认42）

**算法流程：**

```
1. 随机选择K个点作为初始质心
2. 重复直到收敛或达到最大迭代：
   a. 计算每个样本到各质心的距离
   b. 将样本分配给最近的质心
   c. 重新计算各聚类的质心
3. 返回聚类标签和质心
```

**距离计算：** 欧氏距离

```
distance(x, y) = sqrt(Σ(xi - yi)²)
```

### 3.4 聚类标签生成

根据各聚类中心的特征值，自动生成中文标签：

**判定规则（基于标准化后的特征值，阈值0.4-0.6）：**

| 条件 | 标签 | 说明 |
|------|------|------|
| mean < 0.4 且 anomaly_rate < 0.4 | 高效型 (efficient) | 低时延、低异常率 |
| std > 0.6 | 波动型 (volatile) | 时延波动大 |
| mean > 0.6 | 缓慢型 (slow) | 整体时延高 |
| 其他 | 正常型 (normal) | 无明显特征 |

### 3.5 缺失值处理

使用sklearn的SimpleImputer用均值填充缺失值：

```python
from sklearn.impute import SimpleImputer
imputer = SimpleImputer(strategy='mean')
features_imputed = imputer.fit_transform(numeric_features)
```

---

## 4. 质量关联分析算法

### 4.1 Pearson相关系数

计算时延指标与质量指标的线性相关程度：

**公式：**

```
r = Σ[(xi - x̄)(yi - ȳ)] / sqrt(Σ(xi - x̄)² * Σ(yi - ȳ)²)
```

**相关系数解读：**

| |r| 范围 | 相关强度 |
|---|---------|------|
| 0.00 - 0.19 | 极弱相关 |
| 0.20 - 0.39 | 弱相关 |
| 0.40 - 0.59 | 中等相关 |
| 0.60 - 0.79 | 强相关 |
| 0.80 - 1.00 | 极强相关 |

**显著性检验：** 使用scipy.stats.pearsonr计算p值，p<0.05视为显著

### 4.2 风险医生识别

综合时延和质量指标，识别双重风险医生：

**风险因素与评分：**

| 风险因素 | 评分加成 | 条件 |
|----------|----------|------|
| 时延偏高 | +30 | 综合时延 > P75 |
| 感染率偏高 | +25 | infection_rate > 2.5% |
| 投诉率偏高 | +20 | complaint_rate > 2% |
| 平均住院日偏高 | +15 | avg_length_of_stay > 8天 |
| 双重异常 | +20 | 时延高 + 质量指标异常 |

**风险等级：**

| 风险评分 | 风险等级 |
|----------|----------|
| ≥70 | 高危 |
| 40-69 | 中危 |
| <40 | 低危 |

### 4.3 数据合并

关联分析前，需将时延数据与质量数据进行合并：

```python
merged = latency_df.merge(quality_df, on='doctor_id', how='inner')
# inner join确保只分析同时有时延和质量数据的医生
```

---

## 5. LLM报告生成算法

### 5.1 Prompt构建

报告生成使用结构化Prompt，包含：

1. **系统提示：** 角色设定为医院管理数据分析专家
2. **Few-shot示例：** 2个示例（高效医生和低效医生）
3. **数据输入：** 待分析医生的统计数据
4. **输出要求：** 报告结构、长度、风格要求

### 5.2 分级报告

| 级别 | 标识 | 长度 | 用途 |
|------|------|------|------|
| 简洁版 | concise | 150-200字 | 快速浏览 |
| 详细版 | detailed | 300-500字 | 常规分析 |
| 提交版 | submission | 500-800字 | 正式提交 |

### 5.3 报告结构

医生报告结构：
1. 基本情况
2. 时延统计（综合指标 + 分类指标）
3. 异常分析
4. 评估结论

科室报告结构：
1. 科室概况
2. 汇总指标
3. 科室内医生概况
4. 评估结论

全院报告结构：
1. 全院汇总
2. 风险分布
3. 高风险医生名单
4. 评估结论

### 5.4 Mock报告生成

当LLM API不可用时，系统自动生成结构化Mock报告，包含所有关键统计数据。

---

## 6. 性能优化算法

### 6.1 自动数据采样

当数据量超过阈值（50000条）时，自动进行分层采样：

**采样策略：**
1. 按医生ID和操作类型分组
2. 在每组内按比例采样
3. 合并各组样本
4. 随机打乱顺序

**参数：**
- large_dataset_threshold: 50000（触发采样的阈值）
- max_sample_size: 20000（采样后最大数据量）

```python
sample_fraction = min(max_sample_size / n_records, 1.0)
sampled = group.sample(n=max(1, int(group_size * sample_fraction)))
```

### 6.2 向量化计算

全程使用pandas/numpy向量化操作，避免Python循环：

```python
# 好：向量化操作
df['latency_minutes'] = (df['related_time'] - df['operation_time']).dt.total_seconds() / 60
stats = df.groupby('doctor_id')['latency_minutes'].agg(['mean', 'std', 'count'])

# 避免：Python循环
for doctor_id in doctor_ids:
    doctor_df = df[df['doctor_id'] == doctor_id]
    ...
```

---

## 7. 数据验证算法

### 7.1 必需字段验证

检查数据框是否包含所有必需字段：

```python
REQUIRED_FIELDS = ['doctor_id', 'operation_type', 'operation_time']
missing = [f for f in REQUIRED_FIELDS if f not in df.columns]
if missing:
    raise DataValidationError(f"缺少必需字段: {', '.join(missing)}")
```

### 7.2 空值率检验

检查关键字段的空值比例，超过50%视为数据质量问题：

```python
null_rate = df[field].isna().sum() / len(df)
if null_rate > 0.5:
    raise DataValidationError(f"字段 {field} 空值率过高 ({null_rate:.1%})")
```

### 7.3 时间戳解析

自动解析多种时间格式，解析失败率超过50%时警告：

```python
df[col] = pd.to_datetime(df[col], errors='coerce')
nat_rate = df[col].isna().sum() / len(df)
if nat_rate > 0.5:
    logger.warning(f"时间戳解析失败率过高: {nat_rate:.1%}")
```

---

## 8. 可视化算法

### 8.1 时延柱状图

使用matplotlib生成医生各操作类型的时延对比柱状图：
- X轴：操作类型
- Y轴：时延（分钟）
- 三组柱子：均值、中位数、P95

### 8.2 箱线图

展示全体医生各操作类型的时延分布：
- 显示中位数、Q1、Q3、须和异常点
- 用于识别整体分布特征和离群点

### 8.3 热力图

使用红黄绿渐变色（RdYlGn_r）展示科室-操作类型时延矩阵：
- 红色：高时延（需关注）
- 绿色：低时延（表现好）

### 8.4 时间线图

展示单个医生时延随时间的变化：
- 散点图标记每次操作
- 红色X标记异常点
- 橙色线显示移动平均趋势

---

## 9. 配置参数参考

| 模块 | 参数 | 默认值 | 说明 |
|------|------|--------|------|
| 异常检测 | zscore_threshold | 2.0 | Z-score阈值 |
| 异常检测 | iqr_k | 1.5 | IQR倍数 |
| 聚类 | n_clusters | 4 | 聚类数量 |
| LLM | model | gpt-4o-mini | 模型名称 |
| LLM | temperature | 0.3 | 随机性参数 |
| LLM | max_tokens | 2000 | 最大token数 |
| 性能 | auto_sample | True | 自动采样开关 |
| 性能 | max_sample_size | 20000 | 最大采样量 |
| 性能 | large_dataset_threshold | 50000 | 采样触发阈值 |
