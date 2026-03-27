"""
质量指标关联分析模块
将医生时延数据与医疗质量指标（院内感染率、投诉率、平均住院日）进行关联分析，
识别时延与质量的隐含关系，发现潜在风险医生
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import logging
from scipy import stats

logger = logging.getLogger(__name__)

# 质量指标必需字段
QUALITY_REQUIRED_FIELDS = ['doctor_id', 'infection_rate', 'complaint_rate', 'avg_length_of_stay']

# 风险阈值
RISK_THRESHOLDS = {
    'infection_rate_high': 0.025,      # 感染率高于2.5%视为高风险
    'complaint_rate_high': 0.020,      # 投诉率高于2%视为高风险
    'avg_length_of_stay_high': 8.0,    # 平均住院日高于8天视为高风险
    'latency_high_percentile': 75,     # 时延高于75分位视为异常
}


class QualityDataValidationError(Exception):
    """质量数据验证异常"""
    pass


def validate_quality_data(df: pd.DataFrame) -> None:
    """
    验证质量指标数据框是否包含必需字段

    Args:
        df: 质量指标DataFrame

    Raises:
        QualityDataValidationError: 当必需字段缺失时抛出
    """
    missing_fields = [field for field in QUALITY_REQUIRED_FIELDS if field not in df.columns]
    if missing_fields:
        raise QualityDataValidationError(f"质量指标数据缺少必需字段: {', '.join(missing_fields)}")


def load_quality_data(csv_path: str) -> pd.DataFrame:
    """
    加载医疗质量指标CSV文件，返回标准化DataFrame

    Args:
        csv_path: CSV文件路径

    Returns:
        包含所有医生质量指标的DataFrame

    Raises:
        FileNotFoundError: 当文件不存在时
        QualityDataValidationError: 当数据验证失败时

    Example:
        >>> df = load_quality_data('data/quality_indicators.csv')
        >>> print(df.shape)
        (20, 4)
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"质量指标文件不存在: {csv_path}")

    # 读取CSV
    df = pd.read_csv(csv_path)

    # 验证必需字段
    validate_quality_data(df)

    # 记录加载信息
    logger.info(f"成功加载质量指标: {len(df)} 名医生")
    logger.info(f"感染率范围: {df['infection_rate'].min():.3f} - {df['infection_rate'].max():.3f}")
    logger.info(f"投诉率范围: {df['complaint_rate'].min():.3f} - {df['complaint_rate'].max():.3f}")
    logger.info(f"平均住院日范围: {df['avg_length_of_stay'].min():.1f} - {df['avg_length_of_stay'].max():.1f} 天")

    return df


def merge_latency_quality_data(
    latency_df: pd.DataFrame,
    quality_df: pd.DataFrame
) -> pd.DataFrame:
    """
    合并时延数据和质量数据

    Args:
        latency_df: 时延汇总DataFrame（来自 get_latency_summary_table）
        quality_df: 质量指标DataFrame

    Returns:
        合并后的DataFrame
    """
    merged = latency_df.merge(quality_df, on='doctor_id', how='inner')
    logger.info(f"合并后数据: {len(merged)} 名医生")
    return merged


def correlate_latency_quality(
    latency_df: pd.DataFrame,
    quality_df: pd.DataFrame
) -> Dict[str, Any]:
    """
    计算时延指标与质量指标的Pearson相关系数

    Args:
        latency_df: 时延汇总DataFrame（来自 get_latency_summary_table）
        quality_df: 质量指标DataFrame

    Returns:
        包含相关系数矩阵和统计显著性的字典

    Example:
        >>> quality_df = load_quality_data('data/quality_indicators.csv')
        >>> latency_df = get_latency_summary_table(operations_df)
        >>> result = correlate_latency_quality(latency_df, quality_df)
        >>> print(result['correlations']['overall_mean']['infection_rate'])
        0.72
    """
    # 合并数据
    merged = merge_latency_quality_data(latency_df, quality_df)

    if len(merged) == 0:
        logger.warning("没有可用的重叠数据用于相关性分析")
        return {}

    # 时延指标列
    latency_columns = ['overall_mean', 'order_create_mean', 'progress_note_mean',
                       'consult_response_mean', 'discharge_summary_mean']

    # 质量指标列
    quality_columns = ['infection_rate', 'complaint_rate', 'avg_length_of_stay']

    # 计算相关系数矩阵
    correlations = {}
    significance = {}

    for latency_col in latency_columns:
        if latency_col not in merged.columns:
            continue

        correlations[latency_col] = {}
        significance[latency_col] = {}

        for quality_col in quality_columns:
            # 过滤有效数据
            valid_mask = (
                merged[latency_col].notna() &
                merged[quality_col].notna() &
                (merged[latency_col] > 0) &
                (merged[quality_col] > 0)
            )
            valid_data = merged[valid_mask]

            if len(valid_data) < 3:
                correlations[latency_col][quality_col] = None
                significance[latency_col][quality_col] = None
                continue

            # 计算Pearson相关系数
            corr, p_value = stats.pearsonr(valid_data[latency_col], valid_data[quality_col])

            correlations[latency_col][quality_col] = round(corr, 4)
            significance[latency_col][quality_col] = round(p_value, 4)

            # 记录有意义的相关性
            if abs(corr) > 0.3 and p_value < 0.05:
                direction = "正相关" if corr > 0 else "负相关"
                strength = "强" if abs(corr) > 0.6 else "中等"
                logger.info(
                    f"发现显著相关性: {latency_col} vs {quality_col}: "
                    f"{strength}{direction} (r={corr:.4f}, p={p_value:.4f})"
                )

    # 构建结果
    result = {
        'doctor_count': len(merged),
        'correlations': correlations,
        'significance': significance,
        'interpretation': _interpret_correlations(correlations, significance)
    }

    return result


def _interpret_correlations(
    correlations: Dict[str, Dict[str, Optional[float]]],
    significance: Dict[str, Dict[str, Optional[float]]]
) -> List[str]:
    """
    解释相关性结果，生成可读性描述

    Args:
        correlations: 相关系数矩阵
        significance: 显著性p值矩阵

    Returns:
        相关性解释列表
    """
    interpretations = []

    for latency_col, quality_corrs in correlations.items():
        for quality_col, corr in quality_corrs.items():
            if corr is None or significance.get(latency_col, {}).get(quality_col) is None:
                continue

            p_value = significance[latency_col][quality_col]

            # 只解释显著的相关性
            if abs(corr) > 0.3 and p_value < 0.05:
                if abs(corr) > 0.6:
                    strength = "强"
                elif abs(corr) > 0.4:
                    strength = "中等"
                else:
                    strength = "弱"

                direction = "正" if corr > 0 else "负"

                latency_name = _get_latency_name(latency_col)
                quality_name = _get_quality_name(quality_col)

                interpretations.append(
                    f"{latency_name}与{quality_name}呈{strength}{direction}相关 "
                    f"(r={corr:.3f}, p={p_value:.4f})"
                )

    return interpretations


def _get_latency_name(col: str) -> str:
    """获取时延指标的中文名称"""
    names = {
        'overall_mean': '综合时延',
        'order_create_mean': '医嘱开立时延',
        'progress_note_mean': '病程记录时延',
        'consult_response_mean': '会诊响应时延',
        'discharge_summary_mean': '出院小结时延'
    }
    return names.get(col, col)


def _get_quality_name(col: str) -> str:
    """获取质量指标的中文名称"""
    names = {
        'infection_rate': '感染率',
        'complaint_rate': '投诉率',
        'avg_length_of_stay': '平均住院日'
    }
    return names.get(col, col)


def identify_risk_doctors(
    latency_df: pd.DataFrame,
    quality_df: pd.DataFrame,
    latency_threshold_percentile: int = 75,
    quality_thresholds: Optional[Dict[str, float]] = None
) -> List[Dict[str, Any]]:
    """
    识别双重风险医生（时延高+质量指标异常）

    Args:
        latency_df: 时延汇总DataFrame（来自 get_latency_summary_table）
        quality_df: 质量指标DataFrame
        latency_threshold_percentile: 时延阈值百分位（默认75，即P75以上视为高时延）
        quality_thresholds: 质量指标阈值字典，若为None则使用默认值

    Returns:
        风险医生列表，每项包含医生ID、风险类型、风险评分、详细原因

    Example:
        >>> risk_doctors = identify_risk_doctors(latency_df, quality_df)
        >>> for doctor in risk_doctors:
        ...     print(f"{doctor['doctor_id']}: {doctor['risk_score']}")
    """
    if quality_thresholds is None:
        quality_thresholds = RISK_THRESHOLDS

    # 合并数据
    merged = merge_latency_quality_data(latency_df, quality_df)

    if len(merged) == 0:
        logger.warning("没有可用的重叠数据用于风险识别")
        return []

    # 计算时延阈值（基于百分位）
    if 'overall_mean' in merged.columns:
        latency_threshold = np.percentile(
            merged['overall_mean'].dropna(),
            latency_threshold_percentile
        )
    else:
        latency_threshold = quality_thresholds.get('latency_high_percentile', 75)

    risk_doctors = []

    for _, row in merged.iterrows():
        doctor_id = row['doctor_id']
        risk_factors = []
        risk_score = 0

        # 检查时延是否异常
        if 'overall_mean' in row and pd.notna(row['overall_mean']):
            if row['overall_mean'] > latency_threshold:
                risk_factors.append(f"综合时延偏高({row['overall_mean']:.1f}min > P{latency_threshold_percentile})")
                risk_score += 30

        # 检查感染率
        if row.get('infection_rate', 0) > quality_thresholds['infection_rate_high']:
            risk_factors.append(f"感染率偏高({row['infection_rate']:.1%})")
            risk_score += 25

        # 检查投诉率
        if row.get('complaint_rate', 0) > quality_thresholds['complaint_rate_high']:
            risk_factors.append(f"投诉率偏高({row['complaint_rate']:.1%})")
            risk_score += 20

        # 检查平均住院日
        if row.get('avg_length_of_stay', 0) > quality_thresholds['avg_length_of_stay_high']:
            risk_factors.append(f"平均住院日偏高({row['avg_length_of_stay']:.1f}天)")
            risk_score += 15

        # 检查时延+质量双重异常
        has_latency_issue = 'overall_mean' in row and pd.notna(row['overall_mean']) and row['overall_mean'] > latency_threshold
        has_quality_issue = (
            row.get('infection_rate', 0) > quality_thresholds['infection_rate_high'] or
            row.get('complaint_rate', 0) > quality_thresholds['complaint_rate_high']
        )

        if has_latency_issue and has_quality_issue:
            risk_factors.append("时延与质量指标双重异常(高危)")
            risk_score += 20

        # 只返回有风险的医生
        if risk_score > 0:
            risk_doctors.append({
                'doctor_id': doctor_id,
                'department': row.get('department', 'UNKNOWN'),
                'risk_score': min(risk_score, 100),
                'risk_factors': risk_factors,
                'latency_mean': row.get('overall_mean'),
                'infection_rate': row.get('infection_rate'),
                'complaint_rate': row.get('complaint_rate'),
                'avg_length_of_stay': row.get('avg_length_of_stay'),
                'risk_level': _get_risk_level(risk_score)
            })

    # 按风险评分排序
    risk_doctors.sort(key=lambda x: x['risk_score'], reverse=True)

    logger.info(f"识别出 {len(risk_doctors)} 名风险医生")

    return risk_doctors


def _get_risk_level(score: int) -> str:
    """
    根据风险评分获取风险等级

    Args:
        score: 风险评分(0-100)

    Returns:
        风险等级: 高危/中危/低危
    """
    if score >= 70:
        return "高危"
    elif score >= 40:
        return "中危"
    else:
        return "低危"


def generate_correlation_report(
    latency_df: pd.DataFrame,
    quality_df: pd.DataFrame
) -> Dict[str, Any]:
    """
    生成完整的关联分析报告

    Args:
        latency_df: 时延汇总DataFrame（来自 get_latency_summary_table）
        quality_df: 质量指标DataFrame

    Returns:
        包含相关性分析、风险识别等完整报告的字典
    """
    # 相关性分析
    correlation_result = correlate_latency_quality(latency_df, quality_df)

    # 风险医生识别
    risk_doctors = identify_risk_doctors(latency_df, quality_df)

    # 统计摘要
    summary = {
        'total_doctors_analyzed': len(merge_latency_quality_data(latency_df, quality_df)),
        'high_risk_count': len([d for d in risk_doctors if d['risk_level'] == '高危']),
        'medium_risk_count': len([d for d in risk_doctors if d['risk_level'] == '中危']),
        'low_risk_count': len([d for d in risk_doctors if d['risk_level'] == '低危']),
        'correlation_findings': correlation_result.get('interpretation', [])
    }

    report = {
        'summary': summary,
        'correlation_analysis': correlation_result,
        'risk_doctors': risk_doctors,
        'recommendations': _generate_recommendations(risk_doctors, correlation_result)
    }

    return report


def _generate_recommendations(
    risk_doctors: List[Dict[str, Any]],
    correlation_result: Dict[str, Any]
) -> List[str]:
    """
    根据分析结果生成改进建议

    Args:
        risk_doctors: 风险医生列表
        correlation_result: 相关性分析结果

    Returns:
        建议列表
    """
    recommendations = []

    # 基于风险医生的建议
    high_risk_count = len([d for d in risk_doctors if d['risk_level'] == '高危'])
    if high_risk_count > 0:
        recommendations.append(
            f"建议对{high_risk_count}名高危医生进行重点关注和绩效辅导"
        )

    # 基于相关性的建议
    interpretations = correlation_result.get('interpretation', [])

    for interp in interpretations:
        if '时延' in interp and '正相关' in interp:
            if '感染率' in interp:
                recommendations.append(
                    "注意：综合时延与感染率存在正相关，建议加强操作规范和感染控制培训"
                )
            elif '投诉率' in interp:
                recommendations.append(
                    "注意：综合时延与投诉率存在正相关，建议优化服务流程减少患者等待"
                )
            elif '住院日' in interp:
                recommendations.append(
                    "注意：综合时延与平均住院日存在正相关，建议提高诊疗效率加快病床周转"
                )

    if not recommendations:
        recommendations.append("整体相关性分析未发现显著异常，建议持续监控")

    return recommendations
