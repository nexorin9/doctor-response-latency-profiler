"""
统计异常检测模块
使用Z-score和IQR方法检测医生时延异常，支持多指标综合异常评分
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

# 异常类型常量
ANOMALY_TYPE_SPEED_SLOW = 'speed_slow'           # 速度慢
ANOMALY_TYPE_VOLATILITY_HIGH = 'volatility_high' # 波动大
ANOMALY_TYPE_OCCASIONAL_TIMEOUT = 'occasional_timeout'  # 偶发超时
ANOMALY_TYPE_NORMAL = 'normal'                    # 正常

# 异常评分权重
WEIGHT_MEAN = 0.35        # 均值权重
WEIGHT_STD = 0.25        # 标准差权重
WEIGHT_ANOMALY_RATE = 0.25  # 异常率权重
WEIGHT_P95 = 0.15        # P95权重


@dataclass
class AnomalyResult:
    """异常检测结果数据类"""
    doctor_id: str
    anomaly_score: float          # 综合异常评分 (0-100)
    anomaly_type: str             # 异常类型
    zscore_flags: List[int]       # Z-score标记的异常索引
    iqr_flags: List[int]          # IQR标记的异常索引
    details: Dict[str, Any]        # 详细结果

    def to_dict(self) -> Dict[str, Any]:
        return {
            'doctor_id': self.doctor_id,
            'anomaly_score': round(self.anomaly_score, 2),
            'anomaly_type': self.anomaly_type,
            'zscore_anomaly_count': len(self.zscore_flags),
            'iqr_anomaly_count': len(self.iqr_flags),
            'details': self.details
        }


def detect_zscore_anomaly(
    series: pd.Series,
    threshold: float = 2.0
) -> Tuple[List[int], pd.Series]:
    """
    使用Z-score方法检测异常值

    Z-score = (x - mean) / std
    绝对值大于threshold的视为异常

    Args:
        series: 时延数据序列
        threshold: Z-score阈值，默认2.0（约95%置信区间）

    Returns:
        (异常索引列表, Z-score序列)
    """
    if len(series) < 3:
        # 数据点太少，无法计算有意义的Z-score
        return [], pd.Series(dtype=float)

    latencies = series.dropna()
    if len(latencies) < 3:
        return [], pd.Series(dtype=float)

    mean = latencies.mean()
    std = latencies.std()

    if std == 0:
        # 标准差为0，所有值相等，没有异常
        return [], pd.Series([0.0] * len(latencies), index=latencies.index)

    zscores = (latencies - mean) / std
    anomaly_mask = np.abs(zscores) > threshold
    anomaly_indices = latencies[anomaly_mask].index.tolist()

    logger.debug(f"Z-score异常检测: {len(anomaly_indices)}/{len(latencies)} 个异常点, "
                 f"阈值={threshold}")

    return anomaly_indices, zscores


def detect_iqr_anomaly(
    series: pd.Series,
    k: float = 1.5
) -> Tuple[List[int], pd.Series]:
    """
    使用IQR (四分位距) 方法检测异常值

    异常定义: 值 < Q1 - k*IQR 或 值 > Q3 + k*IQR
    k=1.5 时为"内围值"边界，k=3 时为"外围值"边界

    Args:
        series: 时延数据序列
        k: IQR倍数，默认1.5

    Returns:
        (异常索引列表, 标记序列)
    """
    latencies = series.dropna()
    if len(latencies) < 4:
        # 数据点太少，无法计算有意义的IQR
        return [], pd.Series([False] * len(latencies) if len(latencies) > 0 else [],
                            index=latencies.index if len(latencies) > 0 else [])

    Q1 = latencies.quantile(0.25)
    Q3 = latencies.quantile(0.75)
    IQR = Q3 - Q1

    if IQR == 0:
        # 四分位距为0，检查是否有相等的极端值
        median = latencies.median()
        anomaly_mask = latencies != median
        anomaly_indices = latencies[anomaly_mask].index.tolist()
        flag_series = anomaly_mask
        logger.debug(f"IQR异常检测: {len(anomaly_indices)}/{len(latencies)} 个异常点, "
                     f"IQR=0, 中位数={median:.2f}")
    else:
        lower_bound = Q1 - k * IQR
        upper_bound = Q3 + k * IQR
        anomaly_mask = (latencies < lower_bound) | (latencies > upper_bound)
        anomaly_indices = latencies[anomaly_mask].index.tolist()
        flag_series = anomaly_mask
        logger.debug(f"IQR异常检测: {len(anomaly_indices)}/{len(latencies)} 个异常点, "
                     f"k={k}, 范围=[{lower_bound:.2f}, {upper_bound:.2f}]")

    return anomaly_indices, flag_series


def compute_anomaly_score(latency_dict: Dict[str, Any]) -> float:
    """
    对多个时延指标计算综合异常评分 (0-100)

    评分维度:
    - 均值偏离度 (35%): 与全局均值相比
    - 标准差/变异度 (25%): 数据波动程度
    - 异常率 (25%): 超过阈值的记录比例
    - P95分位数 (15%): 极端延迟程度

    Args:
        latency_dict: 医生时延数据，来自 calculate_overall_doctor_latency

    Returns:
        综合异常评分 (0-100)
    """
    if 'overall' not in latency_dict:
        return 0.0

    overall = latency_dict['overall']

    # 获取全局基准值（这里使用经验值作为参考）
    # 在实际应用中，这些值应该从全局统计中获取
    GLOBAL_BENCHMARKS = {
        'mean': 60.0,      # 全局平均时延基准 60分钟
        'std': 45.0,       # 全局标准差基准 45分钟
        'anomaly_rate': 0.15,  # 全局异常率基准 15%
        'p95': 150.0      # 全局P95基准 150分钟
    }

    scores = []

    # 1. 均值评分 (35%)
    mean = overall.get('mean', 0)
    mean_score = min(mean / GLOBAL_BENCHMARKS['mean'], 2.0) * 50  # 归一化到0-100
    scores.append(('mean', mean_score, WEIGHT_MEAN))

    # 2. 标准差评分 (25%) - 衡量波动性
    std = overall.get('std', 0)
    std_score = min(std / GLOBAL_BENCHMARKS['std'], 2.0) * 50
    scores.append(('std', std_score, WEIGHT_STD))

    # 3. 异常率评分 (25%)
    anomaly_rate = overall.get('anomaly_rate', 0)
    anomaly_rate_score = min(anomaly_rate / GLOBAL_BENCHMARKS['anomaly_rate'], 2.0) * 50
    scores.append(('anomaly_rate', anomaly_rate_score, WEIGHT_ANOMALY_RATE))

    # 4. P95评分 (15%) - 极端延迟
    p95 = overall.get('p95', 0)
    p95_score = min(p95 / GLOBAL_BENCHMARKS['p95'], 2.0) * 50
    scores.append(('p95', p95_score, WEIGHT_P95))

    # 计算加权总分
    total_score = sum(score * weight for _, score, weight in scores)

    # 确保分数在0-100范围内
    final_score = max(0.0, min(100.0, total_score))

    logger.debug(f"综合异常评分: {final_score:.2f} "
                 f"(mean={mean:.2f}, std={std:.2f}, "
                 f"anomaly_rate={anomaly_rate:.2%}, p95={p95:.2f})")

    return round(final_score, 2)


def get_anomaly_type(latency_dict: Dict[str, Any]) -> str:
    """
    判断主要异常类型

    异常类型:
    - speed_slow (速度慢): 均值显著高于基准
    - volatility_high (波动大): 标准差显著高于基准
    - occasional_timeout (偶发超时): P95高但均值正常（偏态分布）
    - normal (正常): 无明显异常

    判断逻辑:
    1. 计算各维度相对于基准的偏离程度
    2. 找出偏离最大的维度
    3. 根据主要偏离维度确定异常类型

    Args:
        latency_dict: 医生时延数据，来自 calculate_overall_doctor_latency

    Returns:
        异常类型字符串
    """
    if 'overall' not in latency_dict:
        return ANOMALY_TYPE_NORMAL

    overall = latency_dict['overall']

    GLOBAL_BENCHMARKS = {
        'mean': 60.0,
        'std': 45.0,
        'p95': 150.0
    }

    mean = overall.get('mean', 0)
    std = overall.get('std', 0)
    p95 = overall.get('p95', 0)
    anomaly_rate = overall.get('anomaly_rate', 0)

    # 计算各维度偏离分数
    mean_ratio = mean / GLOBAL_BENCHMARKS['mean'] if GLOBAL_BENCHMARKS['mean'] > 0 else 0
    std_ratio = std / GLOBAL_BENCHMARKS['std'] if GLOBAL_BENCHMARKS['std'] > 0 else 0
    p95_ratio = p95 / GLOBAL_BENCHMARKS['p95'] if GLOBAL_BENCHMARKS['p95'] > 0 else 0

    # 判断阈值
    HIGH_RATIO_THRESHOLD = 1.3   # 偏离超过30%视为高
    SKEWNESS_THRESHOLD = 1.5    # P95/均值比例，用于判断偏态

    # 判断逻辑
    if mean_ratio >= HIGH_RATIO_THRESHOLD and std_ratio < HIGH_RATIO_THRESHOLD:
        # 均值高但波动不大 -> 速度慢
        logger.debug(f"异常类型判定: 速度慢 (mean_ratio={mean_ratio:.2f})")
        return ANOMALY_TYPE_SPEED_SLOW

    if std_ratio >= HIGH_RATIO_THRESHOLD and mean_ratio < HIGH_RATIO_THRESHOLD:
        # 波动大但均值不高 -> 波动大
        logger.debug(f"异常类型判定: 波动大 (std_ratio={std_ratio:.2f})")
        return ANOMALY_TYPE_VOLATILITY_HIGH

    if std_ratio >= HIGH_RATIO_THRESHOLD and mean_ratio >= HIGH_RATIO_THRESHOLD:
        # 两者都高 -> 速度慢（主要问题）
        logger.debug(f"异常类型判定: 速度慢 (mean_ratio={mean_ratio:.2f}, std_ratio={std_ratio:.2f})")
        return ANOMALY_TYPE_SPEED_SLOW

    # 检查偶发超时（偏态分布）：P95明显高于均值
    if mean > 0:
        skewness_indicator = p95 / mean
        if skewness_indicator >= SKEWNESS_THRESHOLD and anomaly_rate > 0.1:
            logger.debug(f"异常类型判定: 偶发超时 (skewness={skewness_indicator:.2f})")
            return ANOMALY_TYPE_OCCASIONAL_TIMEOUT

    # 检查偶发超时（高P95但均值正常）
    if p95_ratio >= HIGH_RATIO_THRESHOLD and mean_ratio < HIGH_RATIO_THRESHOLD:
        logger.debug(f"异常类型判定: 偶发超时 (p95_ratio={p95_ratio:.2f})")
        return ANOMALY_TYPE_OCCASIONAL_TIMEOUT

    # 默认为正常
    logger.debug(f"异常类型判定: 正常")
    return ANOMALY_TYPE_NORMAL


def detect_doctor_anomaly(
    df: pd.DataFrame,
    doctor_id: str,
    zscore_threshold: float = 2.0,
    iqr_k: float = 1.5
) -> AnomalyResult:
    """
    检测单个医生的时延异常

    综合使用Z-score和IQR两种方法，结合多指标评分

    Args:
        df: 操作日志DataFrame
        doctor_id: 医生ID
        zscore_threshold: Z-score阈值，默认2.0
        iqr_k: IQR倍数，默认1.5

    Returns:
        AnomalyResult 对象
    """
    from .latency_engine import calculate_overall_doctor_latency

    # 获取该医生的时延数据
    doctor_df = df[df['doctor_id'] == doctor_id]

    if len(doctor_df) == 0:
        logger.warning(f"未找到医生 {doctor_id} 的操作记录")
        return AnomalyResult(
            doctor_id=doctor_id,
            anomaly_score=0.0,
            anomaly_type=ANOMALY_TYPE_NORMAL,
            zscore_flags=[],
            iqr_flags=[],
            details={'error': 'no_data'}
        )

    latency_dict = calculate_overall_doctor_latency(doctor_df, doctor_id, include_breakdown=True)

    if 'overall' not in latency_dict or latency_dict['overall']['count'] < 3:
        logger.warning(f"医生 {doctor_id} 数据点不足，无法进行异常检测")
        return AnomalyResult(
            doctor_id=doctor_id,
            anomaly_score=0.0,
            anomaly_type=ANOMALY_TYPE_NORMAL,
            zscore_flags=[],
            iqr_flags=[],
            details={'error': 'insufficient_data'}
        )

    # 获取原始时延数据
    latencies = doctor_df['latency_minutes'].dropna()

    # Z-score异常检测
    zscore_indices, _ = detect_zscore_anomaly(latencies, zscore_threshold)

    # IQR异常检测
    iqr_indices, _ = detect_iqr_anomaly(latencies, iqr_k)

    # 计算综合异常评分
    anomaly_score = compute_anomaly_score(latency_dict)

    # 判断异常类型
    anomaly_type = get_anomaly_type(latency_dict)

    # 构建详细结果
    details = {
        'total_operations': latency_dict.get('total_operations', 0),
        'operation_counts': latency_dict.get('operation_counts', {}),
        'overall_stats': latency_dict.get('overall', {}),
        'zscore_threshold': zscore_threshold,
        'iqr_k': iqr_k,
        'breakdown': latency_dict.get('breakdown', {})
    }

    result = AnomalyResult(
        doctor_id=doctor_id,
        anomaly_score=anomaly_score,
        anomaly_type=anomaly_type,
        zscore_flags=zscore_indices,
        iqr_flags=iqr_indices,
        details=details
    )

    logger.info(f"医生 {doctor_id} 异常检测完成: "
                f"评分={anomaly_score:.2f}, 类型={anomaly_type}, "
                f"Z-score异常={len(zscore_indices)}, IQR异常={len(iqr_indices)}")

    return result


def detect_batch_anomalies(
    df: pd.DataFrame,
    doctor_ids: Optional[List[str]] = None,
    zscore_threshold: float = 2.0,
    iqr_k: float = 1.5
) -> List[AnomalyResult]:
    """
    批量检测多个医生的异常

    Args:
        df: 操作日志DataFrame
        doctor_ids: 医生ID列表，若为None则检测所有医生
        zscore_threshold: Z-score阈值
        iqr_k: IQR倍数

    Returns:
        异常检测结果列表
    """
    if doctor_ids is None:
        doctor_ids = df['doctor_id'].unique().tolist()

    results = []

    for doctor_id in doctor_ids:
        result = detect_doctor_anomaly(
            df, doctor_id,
            zscore_threshold=zscore_threshold,
            iqr_k=iqr_k
        )
        results.append(result)

    # 按异常评分降序排列
    results.sort(key=lambda x: x.anomaly_score, reverse=True)

    logger.info(f"批量异常检测完成: {len(results)} 名医生")

    return results


def get_high_risk_doctors(
    results: List[AnomalyResult],
    score_threshold: float = 50.0
) -> List[AnomalyResult]:
    """
    获取高风险医生列表（异常评分超过阈值）

    Args:
        results: 异常检测结果列表
        score_threshold: 评分阈值，默认50.0

    Returns:
        高风险医生列表
    """
    high_risk = [r for r in results if r.anomaly_score >= score_threshold]
    high_risk.sort(key=lambda x: x.anomaly_score, reverse=True)

    logger.info(f"高风险医生 ({score_threshold}分以上): {len(high_risk)} 人")

    return high_risk


def summarize_anomaly_detection(results: List[AnomalyResult]) -> Dict[str, Any]:
    """
    生成异常检测汇总报告

    Args:
        results: 异常检测结果列表

    Returns:
        汇总报告字典
    """
    if not results:
        return {
            'total_doctors': 0,
            'high_risk_count': 0,
            'avg_anomaly_score': 0.0,
            'anomaly_type_distribution': {}
        }

    anomaly_scores = [r.anomaly_score for r in results]
    anomaly_types = [r.anomaly_type for r in results]

    type_distribution = {}
    for atype in set(anomaly_types):
        type_distribution[atype] = sum(1 for t in anomaly_types if t == atype)

    high_risk = [r for r in results if r.anomaly_score >= 50.0]

    summary = {
        'total_doctors': len(results),
        'high_risk_count': len(high_risk),
        'avg_anomaly_score': round(sum(anomaly_scores) / len(anomaly_scores), 2),
        'max_anomaly_score': max(anomaly_scores),
        'min_anomaly_score': min(anomaly_scores),
        'anomaly_type_distribution': type_distribution,
        'high_risk_doctors': [
            {
                'doctor_id': r.doctor_id,
                'anomaly_score': r.anomaly_score,
                'anomaly_type': r.anomaly_type
            }
            for r in high_risk[:10]  # 只返回前10个
        ]
    }

    return summary
