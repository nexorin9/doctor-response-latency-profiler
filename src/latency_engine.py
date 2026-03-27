"""
时延计算引擎
根据操作类型计算各类响应时延，支持多种计算规则：
- 医嘱创建→计费确认
- 病程记录定时性
- 会诊响应时间
- 出院记录完成时间
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# 操作类型常量
OP_ORDER_CREATE = 'order_create'
OP_PROGRESS_NOTE = 'progress_note'
OP_CONSULT_RESPONSE = 'consult_response'
OP_DISCHARGE_SUMMARY = 'discharge_summary'

# 时延阈值（分钟）- 用于判断异常
LATENCY_THRESHOLDS = {
    OP_ORDER_CREATE: 30,           # 医嘱到计费：30分钟内正常
    OP_PROGRESS_NOTE: 480,          # 入院到病程：8小时（工作日内）正常
    OP_CONSULT_RESPONSE: 120,       # 会诊响应：2小时内正常
    OP_DISCHARGE_SUMMARY: 1440,     # 出院到小结：24小时内正常
}


class LatencyStats:
    """时延统计数据类"""

    def __init__(
        self,
        operation_type: str,
        count: int,
        mean: float,
        median: float,
        p90: float,
        p95: float,
        std: float,
        anomaly_rate: float,
        min_val: float,
        max_val: float
    ):
        self.operation_type = operation_type
        self.count = count
        self.mean = mean
        self.median = median
        self.p90 = p90
        self.p95 = p95
        self.std = std
        self.anomaly_rate = anomaly_rate
        self.min_val = min_val
        self.max_val = max_val

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'operation_type': self.operation_type,
            'count': self.count,
            'mean': round(self.mean, 2),
            'median': round(self.median, 2),
            'p90': round(self.p90, 2),
            'p95': round(self.p95, 2),
            'std': round(self.std, 2),
            'anomaly_rate': round(self.anomaly_rate, 4),
            'min': round(self.min_val, 2),
            'max': round(self.max_val, 2)
        }

    def __repr__(self) -> str:
        return (f"LatencyStats(type={self.operation_type}, count={self.count}, "
                f"mean={self.mean:.2f}min, anomaly_rate={self.anomaly_rate:.2%})")


def calculate_latency_stats(series: pd.Series, operation_type: str) -> Optional[LatencyStats]:
    """
    计算时延统计摘要

    Args:
        series: 时延数据序列（分钟）
        operation_type: 操作类型

    Returns:
        LatencyStats 对象，若数据为空则返回 None
    """
    if len(series) == 0:
        return None

    # 使用已有的 latency_minutes 字段
    latencies = series.dropna()

    if len(latencies) == 0:
        return None

    threshold = LATENCY_THRESHOLDS.get(operation_type, 60)

    # 计算统计指标
    count = len(latencies)
    mean = latencies.mean()
    median = latencies.median()
    p90 = latencies.quantile(0.90)
    p95 = latencies.quantile(0.95)
    std = latencies.std() if len(latencies) > 1 else 0
    min_val = latencies.min()
    max_val = latencies.max()

    # 计算异常率（超过阈值的比例）
    anomaly_rate = (latencies > threshold).sum() / count

    return LatencyStats(
        operation_type=operation_type,
        count=count,
        mean=mean,
        median=median,
        p90=p90,
        p95=p95,
        std=std,
        anomaly_rate=anomaly_rate,
        min_val=min_val,
        max_val=max_val
    )


def calculate_order_to_billing_delay(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算医嘱创建到计费确认的延迟

    operation_type: order_create
    operation_time: 医嘱创建时间
    related_time: 计费确认时间
    latency_minutes: 两者时间差

    Args:
        df: 操作日志 DataFrame

    Returns:
        仅包含 order_create 类型且有时延数据的 DataFrame
    """
    order_df = df[df['operation_type'] == OP_ORDER_CREATE].copy()

    if 'latency_minutes' not in order_df.columns:
        # 如果没有预计算的latency字段，手动计算
        order_df['latency_minutes'] = (
            pd.to_datetime(order_df['related_time']) -
            pd.to_datetime(order_df['operation_time'])
        ).dt.total_seconds() / 60

    # 过滤有效数据
    result = order_df[order_df['latency_minutes'].notna() & (order_df['latency_minutes'] >= 0)]

    logger.info(f"医嘱开立记录: {len(result)} 条, 平均延迟: {result['latency_minutes'].mean():.2f}分钟")

    return result


def calculate_progress_note_delay(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算病程记录及时性（从患者入院到病程记录的时间）

    operation_type: progress_note
    operation_time: 病程记录创建时间
    related_time: 关联的患者入院时间（用于计算及时性）

    注意：这里我们使用 operation_time 作为病程记录时间，
    假设 related_time 记录了入院时间或上次病程记录时间
    如果 related_time 为空，则使用全局统计

    Args:
        df: 操作日志 DataFrame

    Returns:
        仅包含 progress_note 类型且有时延数据的 DataFrame
    """
    progress_df = df[df['operation_type'] == OP_PROGRESS_NOTE].copy()

    if 'latency_minutes' not in progress_df.columns:
        progress_df['latency_minutes'] = (
            pd.to_datetime(progress_df['related_time']) -
            pd.to_datetime(progress_df['operation_time'])
        ).dt.total_seconds() / 60

    result = progress_df[progress_df['latency_minutes'].notna() & (progress_df['latency_minutes'] >= 0)]

    logger.info(f"病程记录记录: {len(result)} 条, 平均延迟: {result['latency_minutes'].mean():.2f}分钟")

    return result


def calculate_consult_response_delay(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算会诊响应时间

    operation_type: consult_response
    operation_time: 会诊请求时间
    related_time: 会诊响应时间
    latency_minutes: 两者时间差

    Args:
        df: 操作日志 DataFrame

    Returns:
        仅包含 consult_response 类型且有时延数据的 DataFrame
    """
    consult_df = df[df['operation_type'] == OP_CONSULT_RESPONSE].copy()

    if 'latency_minutes' not in consult_df.columns:
        consult_df['latency_minutes'] = (
            pd.to_datetime(consult_df['related_time']) -
            pd.to_datetime(consult_df['operation_time'])
        ).dt.total_seconds() / 60

    result = consult_df[consult_df['latency_minutes'].notna() & (consult_df['latency_minutes'] >= 0)]

    logger.info(f"会诊响应记录: {len(result)} 条, 平均响应时间: {result['latency_minutes'].mean():.2f}分钟")

    return result


def calculate_discharge_delay(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算出院记录完成时间（从出院到出院小结完成的时间）

    operation_type: discharge_summary
    operation_time: 出院时间
    related_time: 出院小结完成时间
    latency_minutes: 两者时间差

    Args:
        df: 操作日志 DataFrame

    Returns:
        仅包含 discharge_summary 类型且有时延数据的 DataFrame
    """
    discharge_df = df[df['operation_type'] == OP_DISCHARGE_SUMMARY].copy()

    if 'latency_minutes' not in discharge_df.columns:
        discharge_df['latency_minutes'] = (
            pd.to_datetime(discharge_df['related_time']) -
            pd.to_datetime(discharge_df['operation_time'])
        ).dt.total_seconds() / 60

    result = discharge_df[discharge_df['latency_minutes'].notna() & (discharge_df['latency_minutes'] >= 0)]

    logger.info(f"出院小结记录: {len(result)} 条, 平均完成时间: {result['latency_minutes'].mean():.2f}分钟")

    return result


def calculate_all_latencies(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """
    计算所有类型的时延

    Args:
        df: 操作日志 DataFrame

    Returns:
        包含各类型时延 DataFrame 的字典
    """
    # 检查是否存在未知的操作类型
    valid_op_types = {OP_ORDER_CREATE, OP_PROGRESS_NOTE, OP_CONSULT_RESPONSE, OP_DISCHARGE_SUMMARY}
    actual_op_types = set(df['operation_type'].unique()) if 'operation_type' in df.columns else set()

    unknown_types = actual_op_types - valid_op_types
    if unknown_types:
        logger.warning(f"发现未知操作类型: {sorted(unknown_types)}，系统仅支持: {sorted(valid_op_types)}")

    return {
        OP_ORDER_CREATE: calculate_order_to_billing_delay(df),
        OP_PROGRESS_NOTE: calculate_progress_note_delay(df),
        OP_CONSULT_RESPONSE: calculate_consult_response_delay(df),
        OP_DISCHARGE_SUMMARY: calculate_discharge_delay(df)
    }


def calculate_overall_doctor_latency(
    df: pd.DataFrame,
    doctor_id: str,
    include_breakdown: bool = True
) -> Dict[str, Any]:
    """
    计算单个医生的综合延迟指标（向量化优化版本）

    Args:
        df: 操作日志 DataFrame
        doctor_id: 医生ID
        include_breakdown: 是否包含各类型详细统计

    Returns:
        包含综合和分类时延统计的字典
    """
    doctor_df = df[df['doctor_id'] == doctor_id]

    if len(doctor_df) == 0:
        logger.warning(f"未找到医生 {doctor_id} 的操作记录")
        return {}

    # 检查操作类型分布
    valid_op_types = {OP_ORDER_CREATE, OP_PROGRESS_NOTE, OP_CONSULT_RESPONSE, OP_DISCHARGE_SUMMARY}
    actual_op_types = set(doctor_df['operation_type'].unique())
    unknown_types = actual_op_types - valid_op_types
    if unknown_types:
        logger.warning(f"医生 {doctor_id} 存在未知操作类型: {sorted(unknown_types)}")

    # 检查是否有缺失操作类型
    missing_types = valid_op_types - actual_op_types
    if missing_types:
        logger.info(f"医生 {doctor_id} 没有以下类型的操作记录: {sorted(missing_types)}")

    # 向量化计算各操作类型计数
    op_counts = doctor_df['operation_type'].value_counts().to_dict()

    result = {
        'doctor_id': doctor_id,
        'total_operations': len(doctor_df),
        'operation_counts': op_counts
    }

    # 计算各类型的时延统计（向量化）
    op_types = [OP_ORDER_CREATE, OP_PROGRESS_NOTE, OP_CONSULT_RESPONSE, OP_DISCHARGE_SUMMARY]
    latency_dict = {}

    # 一次性过滤出该医生的所有有效时延数据
    valid_df = doctor_df[doctor_df['latency_minutes'].notna() & (doctor_df['latency_minutes'] >= 0)]

    if len(valid_df) > 0:
        # 按操作类型分组计算统计量（向量化）
        grouped = valid_df.groupby('operation_type')['latency_minutes']

        for op_type in op_types:
            if op_type not in grouped.groups:
                continue

            op_series = grouped.get_group(op_type)
            stats = calculate_latency_stats(op_series, op_type)
            if stats:
                latency_dict[op_type] = stats.to_dict()

        # 向量化计算总体统计
        all_latencies = valid_df['latency_minutes']
        threshold = 120  # 综合阈值 2小时

        result['overall'] = {
            'count': len(all_latencies),
            'mean': round(all_latencies.mean(), 2),
            'median': round(all_latencies.median(), 2),
            'p90': round(all_latencies.quantile(0.90), 2),
            'p95': round(all_latencies.quantile(0.95), 2),
            'std': round(all_latencies.std(), 2) if len(all_latencies) > 1 else 0,
            'anomaly_rate': round((all_latencies > threshold).sum() / len(all_latencies), 4)
        }

        if include_breakdown:
            result['breakdown'] = latency_dict

    logger.info(f"医生 {doctor_id} 综合时延计算完成: {result.get('total_operations', 0)} 条操作")

    return result


def calculate_department_latency(df: pd.DataFrame, dept_id: str) -> Dict[str, Any]:
    """
    计算科室综合延迟指标

    Args:
        df: 操作日志 DataFrame
        dept_id: 科室ID

    Returns:
        科室时延统计字典
    """
    dept_df = df[df['department'] == dept_id]

    if len(dept_df) == 0:
        logger.warning(f"未找到科室 {dept_id} 的操作记录")
        return {}

    doctor_ids = dept_df['doctor_id'].unique()

    # 汇总所有医生的时延
    all_latencies = []
    breakdown = {}

    for doctor_id in doctor_ids:
        doctor_latency = calculate_overall_doctor_latency(
            dept_df,
            doctor_id,
            include_breakdown=True
        )

        if 'overall' in doctor_latency:
            all_latencies.append(doctor_latency['overall'])
            breakdown[doctor_id] = doctor_latency

    if not all_latencies:
        return {}

    # 计算科室总体统计
    mean_series = pd.Series([d['mean'] for d in all_latencies])
    anomaly_series = pd.Series([d['anomaly_rate'] for d in all_latencies])

    return {
        'department': dept_id,
        'doctor_count': len(doctor_ids),
        'total_operations': dept_df.shape[0],
        'avg_latency_mean': round(mean_series.mean(), 2),
        'avg_latency_median': round(pd.Series([d['median'] for d in all_latencies]).median(), 2),
        'avg_anomaly_rate': round(anomaly_series.mean(), 4),
        'by_doctor': breakdown
    }


def calculate_global_latency(df: pd.DataFrame) -> Dict[str, Any]:
    """
    计算全院综合延迟指标

    Args:
        df: 操作日志 DataFrame

    Returns:
        全院时延统计字典
    """
    doctor_ids = df['doctor_id'].unique()

    all_doctor_stats = []
    dept_stats = {}

    for doctor_id in doctor_ids:
        doctor_latency = calculate_overall_doctor_latency(df, doctor_id)
        if 'overall' in doctor_latency:
            all_doctor_stats.append(doctor_latency)

        # 按科室汇总
        doctor_info = df[df['doctor_id'] == doctor_id]['department'].iloc[0] if len(df[df['doctor_id'] == doctor_id]) > 0 else None
        if doctor_info and doctor_info not in dept_stats:
            dept_stats[doctor_info] = []

    # 计算全院统计
    if not all_doctor_stats:
        return {}

    all_means = [d['overall']['mean'] for d in all_doctor_stats]
    all_medians = [d['overall']['median'] for d in all_doctor_stats]
    all_anomaly_rates = [d['overall']['anomaly_rate'] for d in all_doctor_stats]

    result = {
        'total_doctors': len(doctor_ids),
        'total_operations': df.shape[0],
        'operation_types': df['operation_type'].value_counts().to_dict(),
        'overall_mean': round(np.mean(all_means), 2),
        'overall_median': round(np.median(all_medians), 2),
        'avg_anomaly_rate': round(np.mean(all_anomaly_rates), 4),
        'departments': list(dept_stats.keys())
    }

    return result


def get_latency_summary_table(df: pd.DataFrame) -> pd.DataFrame:
    """
    获取所有医生的时延汇总表格（向量化优化版本）

    Args:
        df: 操作日志 DataFrame

    Returns:
        包含各医生各类型时延均值的 DataFrame
    """
    # 向量化计算：使用 groupby 一次性计算各医生各操作类型的统计量
    op_types = [OP_ORDER_CREATE, OP_PROGRESS_NOTE, OP_CONSULT_RESPONSE, OP_DISCHARGE_SUMMARY]

    # 计算各医生各操作类型的统计量
    grouped = df.groupby(['doctor_id', 'operation_type'])['latency_minutes']

    # 使用 agg 一次性计算多个统计量（使用列表形式避免命名冲突）
    stats_df = grouped.agg(['mean', 'count', 'std', 'median']).reset_index()

    # 透视表：将操作类型作为列
    mean_pivot = stats_df.pivot(index='doctor_id', columns='operation_type', values='mean')
    count_pivot = stats_df.pivot(index='doctor_id', columns='operation_type', values='count')

    # 构建结果 DataFrame
    result = pd.DataFrame(index=mean_pivot.index)
    result.index.name = 'doctor_id'

    # 添加各操作类型的均值和计数
    for op_type in op_types:
        if op_type in mean_pivot.columns:
            result[f'{op_type}_mean'] = mean_pivot[op_type].round(2)
        else:
            result[f'{op_type}_mean'] = None

        if op_type in count_pivot.columns:
            result[f'{op_type}_count'] = count_pivot[op_type].astype(int)
        else:
            result[f'{op_type}_count'] = 0

    # 计算总体均值（向量化）
    overall_stats = df.groupby('doctor_id')['latency_minutes'].agg(['mean', 'count']).reset_index()
    result['overall_mean'] = overall_stats['mean'].round(2).values

    # 获取科室信息（取每个医生的第一个科室）
    dept_info = df.groupby('doctor_id')['department'].first().reset_index()
    result = result.reset_index()
    result = result.merge(dept_info, on='doctor_id', how='left')
    result['department'] = result['department'].fillna('UNKNOWN')

    # 重新排列列顺序
    cols = ['doctor_id', 'department'] + [f'{op}_mean' for op in op_types] + \
           [f'{op}_count' for op in op_types] + ['overall_mean']
    result = result[cols]

    return result
