"""
时延计算引擎单元测试
"""

import pytest
import pandas as pd
import numpy as np
from src.latency_engine import (
    calculate_order_to_billing_delay,
    calculate_progress_note_delay,
    calculate_consult_response_delay,
    calculate_discharge_delay,
    calculate_all_latencies,
    calculate_overall_doctor_latency,
    calculate_department_latency,
    calculate_global_latency,
    get_latency_summary_table,
    calculate_latency_stats,
    LatencyStats,
    OP_ORDER_CREATE,
    OP_PROGRESS_NOTE,
    OP_CONSULT_RESPONSE,
    OP_DISCHARGE_SUMMARY,
    LATENCY_THRESHOLDS,
)


class TestLatencyStats:
    """测试LatencyStats数据类"""

    def test_latency_stats_creation(self):
        """测试LatencyStats对象创建"""
        stats = LatencyStats(
            operation_type='order_create',
            count=100,
            mean=25.5,
            median=20.0,
            p90=40.0,
            p95=50.0,
            std=15.0,
            anomaly_rate=0.1,
            min_val=5.0,
            max_val=100.0
        )

        assert stats.operation_type == 'order_create'
        assert stats.count == 100
        assert stats.mean == 25.5
        assert stats.median == 20.0

    def test_latency_stats_to_dict(self):
        """测试LatencyStats转换为字典"""
        stats = LatencyStats(
            operation_type='order_create',
            count=100,
            mean=25.567,
            median=20.0,
            p90=40.0,
            p95=50.0,
            std=15.123,
            anomaly_rate=0.12345,
            min_val=5.0,
            max_val=100.0
        )

        result = stats.to_dict()

        assert result['operation_type'] == 'order_create'
        assert result['count'] == 100
        assert result['mean'] == 25.57  # 四舍五入
        assert result['anomaly_rate'] == 0.1235  # 四舍五入

    def test_latency_stats_repr(self):
        """测试LatencyStats字符串表示"""
        stats = LatencyStats(
            operation_type='order_create',
            count=100,
            mean=25.5,
            median=20.0,
            p90=40.0,
            p95=50.0,
            std=15.0,
            anomaly_rate=0.1,
            min_val=5.0,
            max_val=100.0
        )

        repr_str = repr(stats)

        assert 'order_create' in repr_str
        assert '100' in repr_str
        assert '25.50min' in repr_str


class TestCalculateLatencyStats:
    """测试calculate_latency_stats函数"""

    def test_calculate_latency_stats_normal(self):
        """测试正常数据计算"""
        series = pd.Series([10, 20, 30, 40, 50])

        stats = calculate_latency_stats(series, OP_ORDER_CREATE)

        assert stats is not None
        assert stats.count == 5
        assert stats.mean == 30.0
        assert stats.median == 30.0
        assert stats.min_val == 10.0
        assert stats.max_val == 50.0

    def test_calculate_latency_stats_empty(self):
        """测试空数据返回None"""
        series = pd.Series([], dtype=float)

        stats = calculate_latency_stats(series, OP_ORDER_CREATE)

        assert stats is None

    def test_calculate_latency_stats_anomaly_rate(self):
        """测试异常率计算"""
        # 大部分值超过30分钟阈值（order_create的阈值）
        series = pd.Series([10, 20, 100, 200, 300])

        stats = calculate_latency_stats(series, OP_ORDER_CREATE)

        assert stats is not None
        assert stats.anomaly_rate == 0.6  # 3/5 超过阈值

    def test_calculate_latency_stats_single_value(self):
        """测试单个数据点的处理"""
        series = pd.Series([25.0])

        stats = calculate_latency_stats(series, OP_ORDER_CREATE)

        assert stats is not None
        assert stats.count == 1
        assert stats.std == 0  # 单个值标准差为0


class TestOperationTypeDelay:
    """测试各类操作时延计算函数"""

    def test_calculate_order_to_billing_delay(self, his_operations_path):
        """测试医嘱开立到计费确认时延计算"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        result = calculate_order_to_billing_delay(df)

        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0
        assert all(result['operation_type'] == OP_ORDER_CREATE)
        assert 'latency_minutes' in result.columns

    def test_calculate_progress_note_delay(self, his_operations_path):
        """测试病程记录时延计算"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        result = calculate_progress_note_delay(df)

        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0
        assert all(result['operation_type'] == OP_PROGRESS_NOTE)

    def test_calculate_consult_response_delay(self, his_operations_path):
        """测试会诊响应时延计算"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        result = calculate_consult_response_delay(df)

        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0
        assert all(result['operation_type'] == OP_CONSULT_RESPONSE)

    def test_calculate_discharge_delay(self, his_operations_path):
        """测试出院小结时延计算"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        result = calculate_discharge_delay(df)

        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0
        assert all(result['operation_type'] == OP_DISCHARGE_SUMMARY)

    def test_calculate_all_latencies(self, his_operations_path):
        """测试计算所有类型时延"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        results = calculate_all_latencies(df)

        assert isinstance(results, dict)
        assert OP_ORDER_CREATE in results
        assert OP_PROGRESS_NOTE in results
        assert OP_CONSULT_RESPONSE in results
        assert OP_DISCHARGE_SUMMARY in results

        for key, result_df in results.items():
            assert isinstance(result_df, pd.DataFrame)
            assert len(result_df) > 0


class TestDoctorLatency:
    """测试医生级别时延计算"""

    def test_calculate_overall_doctor_latency(self, his_operations_path):
        """测试计算单个医生综合时延"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        doctor_ids = df['doctor_id'].unique()

        if len(doctor_ids) > 0:
            result = calculate_overall_doctor_latency(df, doctor_ids[0])

            assert isinstance(result, dict)
            assert 'doctor_id' in result
            assert 'total_operations' in result
            assert 'operation_counts' in result
            assert 'overall' in result

            overall = result['overall']
            assert 'count' in overall
            assert 'mean' in overall
            assert 'median' in overall
            assert 'p90' in overall
            assert 'p95' in overall
            assert 'std' in overall
            assert 'anomaly_rate' in overall

    def test_calculate_overall_doctor_latency_with_breakdown(self, his_operations_path):
        """测试包含breakdown的综合时延计算"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        doctor_ids = df['doctor_id'].unique()

        if len(doctor_ids) > 0:
            result = calculate_overall_doctor_latency(
                df, doctor_ids[0], include_breakdown=True
            )

            assert 'breakdown' in result
            breakdown = result['breakdown']
            assert isinstance(breakdown, dict)

    def test_calculate_overall_doctor_latency_not_found(self, sample_operations_df):
        """测试不存在的医生返回空字典"""
        result = calculate_overall_doctor_latency(sample_operations_df, 'D999')

        assert result == {}

    def test_calculate_department_latency(self, his_operations_path):
        """测试科室综合时延计算"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        dept_ids = df['department'].unique()

        if len(dept_ids) > 0:
            result = calculate_department_latency(df, dept_ids[0])

            assert isinstance(result, dict)
            assert 'department' in result
            assert 'doctor_count' in result
            assert 'total_operations' in result
            assert 'avg_latency_mean' in result
            assert 'avg_anomaly_rate' in result

    def test_calculate_department_latency_not_found(self, sample_operations_df):
        """测试不存在的科室返回空字典"""
        result = calculate_department_latency(sample_operations_df, 'DEPT999')

        assert result == {}


class TestGlobalLatency:
    """测试全院级别时延计算"""

    def test_calculate_global_latency(self, his_operations_path):
        """测试全院综合时延计算"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        result = calculate_global_latency(df)

        assert isinstance(result, dict)
        assert 'total_doctors' in result
        assert 'total_operations' in result
        assert 'overall_mean' in result
        assert 'overall_median' in result
        assert 'avg_anomaly_rate' in result
        assert 'departments' in result

    def test_calculate_global_latency_empty(self):
        """测试空数据返回空字典"""
        empty_df = pd.DataFrame(columns=['doctor_id', 'operation_type', 'latency_minutes'])

        result = calculate_global_latency(empty_df)

        assert result == {}


class TestLatencySummaryTable:
    """测试时延汇总表格"""

    def test_get_latency_summary_table(self, his_operations_path):
        """测试获取时延汇总表格"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        result = get_latency_summary_table(df)

        assert isinstance(result, pd.DataFrame)
        assert 'doctor_id' in result.columns
        assert 'department' in result.columns
        assert len(result) > 0

        # 检查各类型时延列存在
        assert f'{OP_ORDER_CREATE}_mean' in result.columns
        assert f'{OP_PROGRESS_NOTE}_mean' in result.columns
        assert f'{OP_CONSULT_RESPONSE}_mean' in result.columns
        assert f'{OP_DISCHARGE_SUMMARY}_mean' in result.columns
        assert 'overall_mean' in result.columns

    def test_get_latency_summary_table_all_doctors(self, his_operations_path):
        """测试汇总表格包含所有医生"""
        from src.data_loader import load_operations

        df = load_operations(his_operations_path)
        doctor_ids = df['doctor_id'].unique()
        result = get_latency_summary_table(df)

        assert len(result) == len(doctor_ids)


class TestLatencyThresholds:
    """测试时延阈值常量"""

    def test_latency_thresholds_values(self):
        """测试各操作类型的阈值"""
        assert LATENCY_THRESHOLDS[OP_ORDER_CREATE] == 30  # 30分钟
        assert LATENCY_THRESHOLDS[OP_PROGRESS_NOTE] == 480  # 8小时
        assert LATENCY_THRESHOLDS[OP_CONSULT_RESPONSE] == 120  # 2小时
        assert LATENCY_THRESHOLDS[OP_DISCHARGE_SUMMARY] == 1440  # 24小时

    def test_latency_thresholds_count(self):
        """测试阈值数量与操作类型数量一致"""
        assert len(LATENCY_THRESHOLDS) == 4
