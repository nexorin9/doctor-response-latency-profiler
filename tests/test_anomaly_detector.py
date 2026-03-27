"""
统计异常检测模块单元测试
"""

import pytest
import pandas as pd
import numpy as np
from src.anomaly_detector import (
    detect_zscore_anomaly,
    detect_iqr_anomaly,
    compute_anomaly_score,
    get_anomaly_type,
    detect_doctor_anomaly,
    detect_batch_anomalies,
    get_high_risk_doctors,
    summarize_anomaly_detection,
    AnomalyResult,
    ANOMALY_TYPE_SPEED_SLOW,
    ANOMALY_TYPE_VOLATILITY_HIGH,
    ANOMALY_TYPE_OCCASIONAL_TIMEOUT,
    ANOMALY_TYPE_NORMAL,
    WEIGHT_MEAN,
    WEIGHT_STD,
    WEIGHT_ANOMALY_RATE,
    WEIGHT_P95,
)


class TestAnomalyResult:
    """测试AnomalyResult数据类"""

    def test_anomaly_result_creation(self):
        """测试AnomalyResult对象创建"""
        result = AnomalyResult(
            doctor_id='D001',
            anomaly_score=85.0,
            anomaly_type=ANOMALY_TYPE_SPEED_SLOW,
            zscore_flags=[1, 5, 10],
            iqr_flags=[2, 6],
            details={'total_operations': 100}
        )

        assert result.doctor_id == 'D001'
        assert result.anomaly_score == 85.0
        assert result.anomaly_type == ANOMALY_TYPE_SPEED_SLOW
        assert len(result.zscore_flags) == 3
        assert len(result.iqr_flags) == 2

    def test_anomaly_result_to_dict(self):
        """测试AnomalyResult转换为字典"""
        result = AnomalyResult(
            doctor_id='D001',
            anomaly_score=85.567,
            anomaly_type=ANOMALY_TYPE_SPEED_SLOW,
            zscore_flags=[1, 5],
            iqr_flags=[2, 6],
            details={'total_operations': 100}
        )

        result_dict = result.to_dict()

        assert result_dict['doctor_id'] == 'D001'
        assert result_dict['anomaly_score'] == 85.57  # 四舍五入
        assert result_dict['anomaly_type'] == ANOMALY_TYPE_SPEED_SLOW
        assert result_dict['zscore_anomaly_count'] == 2
        assert result_dict['iqr_anomaly_count'] == 2


class TestDetectZscoreAnomaly:
    """测试Z-score异常检测"""

    def test_zscore_anomaly_normal_data(self, sample_latency_series):
        """测试正常数据的Z-score异常检测"""
        indices, zscores = detect_zscore_anomaly(sample_latency_series, threshold=2.0)

        assert isinstance(indices, list)
        assert isinstance(zscores, pd.Series)
        # 正常数据应该没有或只有少量异常点
        assert len(indices) <= len(sample_latency_series)

    def test_zscore_anomaly_with_outliers(self):
        """测试包含异常值的数据"""
        # 大部分值正常，但有几个极端异常值
        series = pd.Series([10, 20, 30, 40, 50, 100, 500, 1000])

        indices, zscores = detect_zscore_anomaly(series, threshold=2.0)

        # 极端值应该被标记为异常
        assert len(indices) > 0

    def test_zscore_anomaly_small_sample(self):
        """测试数据点太少的情况"""
        series = pd.Series([10, 20])

        indices, zscores = detect_zscore_anomaly(series, threshold=2.0)

        # 数据点少于3个应该返回空
        assert len(indices) == 0

    def test_zscore_anomaly_constant_values(self):
        """测试所有值相同的情况"""
        series = pd.Series([50, 50, 50, 50, 50])

        indices, zscores = detect_zscore_anomaly(series, threshold=2.0)

        # 标准差为0，所有值相等，应该没有异常
        assert len(indices) == 0

    def test_zscore_anomaly_empty_series(self):
        """测试空序列"""
        series = pd.Series([], dtype=float)

        indices, zscores = detect_zscore_anomaly(series, threshold=2.0)

        assert len(indices) == 0

    def test_zscore_anomaly_threshold(self):
        """测试不同阈值的影响"""
        # 创建一个有明显异常的数据集
        series = pd.Series([10, 20, 30, 40, 50, 60, 70, 800])

        # 阈值2.0应该能检测到异常
        indices_2, _ = detect_zscore_anomaly(series, threshold=2.0)

        # 阈值3.0可能检测不到
        indices_3, _ = detect_zscore_anomaly(series, threshold=3.0)

        assert len(indices_2) >= len(indices_3)


class TestDetectIqrAnomaly:
    """测试IQR异常检测"""

    def test_iqr_anomaly_normal_data(self, sample_latency_series):
        """测试正常数据的IQR异常检测"""
        indices, flags = detect_iqr_anomaly(sample_latency_series, k=1.5)

        assert isinstance(indices, list)
        assert isinstance(flags, pd.Series)
        assert len(indices) <= len(sample_latency_series)

    def test_iqr_anomaly_with_outliers(self):
        """测试包含异常值的数据"""
        series = pd.Series([10, 20, 30, 40, 50, 100, 500, 1000])

        indices, flags = detect_iqr_anomaly(series, k=1.5)

        assert len(indices) > 0

    def test_iqr_anomaly_small_sample(self):
        """测试数据点太少的情况"""
        series = pd.Series([10, 20, 30])

        indices, flags = detect_iqr_anomaly(series, k=1.5)

        # 数据点少于4个应该返回空
        assert len(indices) == 0

    def test_iqr_anomaly_empty_series(self):
        """测试空序列"""
        series = pd.Series([], dtype=float)

        indices, flags = detect_iqr_anomaly(series, k=1.5)

        assert len(indices) == 0

    def test_iqr_anomaly_zero_iqr(self):
        """测试四分位距为0的情况"""
        # 大部分值相同，只有少数不同
        series = pd.Series([50, 50, 50, 50, 100])

        indices, flags = detect_iqr_anomaly(series, k=1.5)

        # 应该标记出不同的值
        assert len(indices) > 0

    def test_iqr_anomaly_k_parameter(self):
        """测试不同k值的影响"""
        series = pd.Series([10, 20, 30, 40, 50, 60, 70, 200])

        # k=1.5（内围值边界）应该检测到异常
        indices_15, _ = detect_iqr_anomaly(series, k=1.5)

        # k=3.0（外围值边界）可能检测不到
        indices_30, _ = detect_iqr_anomaly(series, k=3.0)

        assert len(indices_15) >= len(indices_30)


class TestComputeAnomalyScore:
    """测试综合异常评分"""

    def test_compute_anomaly_score_normal(self, sample_latency_dict):
        """测试正常数据的异常评分"""
        score = compute_anomaly_score(sample_latency_dict)

        assert isinstance(score, float)
        assert 0 <= score <= 100

    def test_compute_anomaly_score_missing_overall(self):
        """测试缺少overall键的情况"""
        latency_dict = {}

        score = compute_anomaly_score(latency_dict)

        assert score == 0.0

    def test_compute_anomaly_score_high_values(self):
        """测试高异常值数据的评分"""
        latency_dict = {
            'overall': {
                'count': 100,
                'mean': 200.0,  # 高于基准60
                'median': 150.0,
                'p90': 400.0,
                'p95': 500.0,
                'std': 100.0,  # 高于基准45
                'anomaly_rate': 0.5  # 高于基准0.15
            }
        }

        score = compute_anomaly_score(latency_dict)

        # 高异常值应该得到高分
        assert score > 50.0

    def test_compute_anomaly_score_normal_values(self):
        """测试正常值数据的评分"""
        latency_dict = {
            'overall': {
                'count': 100,
                'mean': 50.0,  # 接近基准
                'median': 45.0,
                'p90': 100.0,
                'p95': 120.0,
                'std': 30.0,  # 接近基准
                'anomaly_rate': 0.1  # 接近基准
            }
        }

        score = compute_anomaly_score(latency_dict)

        # 正常值应该得到较低分
        assert score < 50.0

    def test_compute_anomaly_score_weight_sum(self):
        """测试权重总和为1"""
        total_weight = WEIGHT_MEAN + WEIGHT_STD + WEIGHT_ANOMALY_RATE + WEIGHT_P95

        assert abs(total_weight - 1.0) < 0.001


class TestGetAnomalyType:
    """测试异常类型判定"""

    def test_get_anomaly_type_speed_slow(self):
        """测试速度慢类型判定"""
        latency_dict = {
            'overall': {
                'mean': 150.0,  # 远高于基准60
                'std': 30.0,  # 低于基准45
                'p95': 200.0,
                'anomaly_rate': 0.1
            }
        }

        anomaly_type = get_anomaly_type(latency_dict)

        assert anomaly_type == ANOMALY_TYPE_SPEED_SLOW

    def test_get_anomaly_type_volatility_high(self):
        """测试波动大类型判定"""
        latency_dict = {
            'overall': {
                'mean': 50.0,  # 低于基准60
                'std': 100.0,  # 远高于基准45
                'p95': 150.0,
                'anomaly_rate': 0.1
            }
        }

        anomaly_type = get_anomaly_type(latency_dict)

        assert anomaly_type == ANOMALY_TYPE_VOLATILITY_HIGH

    def test_get_anomaly_type_occasional_timeout(self):
        """测试偶发超时类型判定"""
        latency_dict = {
            'overall': {
                'mean': 55.0,  # 接近基准
                'std': 50.0,  # 略高于基准
                'p95': 250.0,  # 远高于基准150
                'anomaly_rate': 0.2  # 高于0.1
            }
        }

        anomaly_type = get_anomaly_type(latency_dict)

        assert anomaly_type == ANOMALY_TYPE_OCCASIONAL_TIMEOUT

    def test_get_anomaly_type_normal(self):
        """测试正常类型判定"""
        latency_dict = {
            'overall': {
                'mean': 55.0,
                'std': 40.0,
                'p95': 140.0,
                'anomaly_rate': 0.1
            }
        }

        anomaly_type = get_anomaly_type(latency_dict)

        assert anomaly_type == ANOMALY_TYPE_NORMAL

    def test_get_anomaly_type_missing_overall(self):
        """测试缺少overall键的情况"""
        latency_dict = {}

        anomaly_type = get_anomaly_type(latency_dict)

        assert anomaly_type == ANOMALY_TYPE_NORMAL


class TestDetectDoctorAnomaly:
    """测试单医生异常检测"""

    def test_detect_doctor_anomaly(self, his_operations_path):
        """测试单医生异常检测"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        doctor_ids = df['doctor_id'].unique()

        if len(doctor_ids) > 0:
            result = detect_doctor_anomaly(df, doctor_ids[0])

            assert isinstance(result, AnomalyResult)
            assert result.doctor_id == doctor_ids[0]
            assert isinstance(result.anomaly_score, float)
            assert result.anomaly_type in [
                ANOMALY_TYPE_SPEED_SLOW,
                ANOMALY_TYPE_VOLATILITY_HIGH,
                ANOMALY_TYPE_OCCASIONAL_TIMEOUT,
                ANOMALY_TYPE_NORMAL
            ]

    def test_detect_doctor_anomaly_not_found(self, sample_operations_df):
        """测试不存在的医生"""
        result = detect_doctor_anomaly(sample_operations_df, 'D999')

        assert result.anomaly_score == 0.0
        assert result.anomaly_type == ANOMALY_TYPE_NORMAL


class TestDetectBatchAnomalies:
    """测试批量异常检测"""

    def test_detect_batch_anomalies(self, his_operations_path):
        """测试批量异常检测"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        doctor_ids = df['doctor_id'].unique()[:3]  # 只取前3个医生

        results = detect_batch_anomalies(df, doctor_ids)

        assert isinstance(results, list)
        assert len(results) == 3

        # 检查结果是否按评分降序排列
        scores = [r.anomaly_score for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_detect_batch_anomalies_none_doctor_ids(self, his_operations_path):
        """测试不指定医生ID时检测所有医生"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)

        results = detect_batch_anomalies(df)

        assert isinstance(results, list)
        assert len(results) == len(df['doctor_id'].unique())


class TestGetHighRiskDoctors:
    """测试高风险医生筛选"""

    def test_get_high_risk_doctors(self, mock_anomaly_results):
        """测试高风险医生筛选"""
        results = get_high_risk_doctors(mock_anomaly_results, score_threshold=50.0)

        assert isinstance(results, list)
        assert len(results) == 2  # 两个结果都高于50

    def test_get_high_risk_doctors_threshold_80(self, mock_anomaly_results):
        """测试更高阈值的高风险医生筛选"""
        results = get_high_risk_doctors(mock_anomaly_results, score_threshold=80.0)

        assert isinstance(results, list)
        assert len(results) == 1  # 只有D001高于80

    def test_get_high_risk_doctors_sorted(self, mock_anomaly_results):
        """测试结果按评分降序排列"""
        results = get_high_risk_doctors(mock_anomaly_results, score_threshold=50.0)

        scores = [r.anomaly_score for r in results]
        assert scores == sorted(scores, reverse=True)


class TestSummarizeAnomalyDetection:
    """测试异常检测汇总"""

    def test_summarize_anomaly_detection(self, mock_anomaly_results):
        """测试异常检测汇总生成"""
        summary = summarize_anomaly_detection(mock_anomaly_results)

        assert isinstance(summary, dict)
        assert summary['total_doctors'] == 2
        assert 'avg_anomaly_score' in summary
        assert 'max_anomaly_score' in summary
        assert 'min_anomaly_score' in summary
        assert 'anomaly_type_distribution' in summary
        assert 'high_risk_count' in summary
        assert 'high_risk_doctors' in summary

    def test_summarize_anomaly_detection_empty(self):
        """测试空结果的汇总"""
        summary = summarize_anomaly_detection([])

        assert summary['total_doctors'] == 0
        assert summary['high_risk_count'] == 0
        assert summary['avg_anomaly_score'] == 0.0

    def test_summarize_anomaly_type_distribution(self, mock_anomaly_results):
        """测试异常类型分布统计"""
        summary = summarize_anomaly_detection(mock_anomaly_results)

        type_dist = summary['anomaly_type_distribution']
        assert ANOMALY_TYPE_SPEED_SLOW in type_dist
        assert ANOMALY_TYPE_VOLATILITY_HIGH in type_dist


class TestAnomalyTypeConstants:
    """测试异常类型常量"""

    def test_anomaly_type_constants(self):
        """测试异常类型常量定义"""
        assert ANOMALY_TYPE_SPEED_SLOW == 'speed_slow'
        assert ANOMALY_TYPE_VOLATILITY_HIGH == 'volatility_high'
        assert ANOMALY_TYPE_OCCASIONAL_TIMEOUT == 'occasional_timeout'
        assert ANOMALY_TYPE_NORMAL == 'normal'
