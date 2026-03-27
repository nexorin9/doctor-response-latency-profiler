"""
pytest配置文件和共享fixture
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"


@pytest.fixture
def data_dir():
    """返回data目录路径"""
    return DATA_DIR


@pytest.fixture
def his_operations_path(data_dir):
    """返回HIS操作日志CSV文件路径"""
    return str(data_dir / "his_operations.csv")


@pytest.fixture
def doctor_info_path(data_dir):
    """返回医生信息CSV文件路径"""
    return str(data_dir / "doctor_info.csv")


@pytest.fixture
def quality_indicators_path(data_dir):
    """返回质量指标CSV文件路径"""
    return str(data_dir / "quality_indicators.csv")


@pytest.fixture
def sample_operations_df():
    """创建样本操作数据DataFrame用于单元测试"""
    data = {
        'record_id': ['R001', 'R002', 'R003', 'R004', 'R005'],
        'patient_id': ['P001', 'P002', 'P003', 'P004', 'P005'],
        'doctor_id': ['D001', 'D001', 'D002', 'D002', 'D003'],
        'department': ['DEPT01', 'DEPT01', 'DEPT02', 'DEPT02', 'DEPT03'],
        'operation_type': ['order_create', 'order_create', 'progress_note', 'consult_response', 'discharge_summary'],
        'operation_time': pd.to_datetime([
            '2026-01-01 09:00:00',
            '2026-01-01 10:00:00',
            '2026-01-01 11:00:00',
            '2026-01-01 14:00:00',
            '2026-01-01 16:00:00'
        ]),
        'related_time': pd.to_datetime([
            '2026-01-01 09:20:00',
            '2026-01-01 10:30:00',
            '2026-01-01 18:00:00',
            '2026-01-01 15:00:00',
            '2026-01-01 20:00:00'
        ]),
        'latency_minutes': [20.0, 30.0, 420.0, 60.0, 240.0],
        'is_abnormal': [False, False, False, False, False]
    }
    return pd.DataFrame(data)


@pytest.fixture
def sample_latency_series():
    """创建样本时延数据Series用于单元测试"""
    return pd.Series([10, 20, 30, 40, 50, 100, 200])


@pytest.fixture
def sample_latency_dict():
    """创建样本时延统计字典用于单元测试"""
    return {
        'overall': {
            'count': 100,
            'mean': 80.0,
            'median': 50.0,
            'p90': 150.0,
            'p95': 180.0,
            'std': 45.0,
            'anomaly_rate': 0.20
        }
    }


@pytest.fixture
def sample_features_df():
    """创建样本特征数据DataFrame用于聚类测试"""
    data = {
        'doctor_id': ['D001', 'D002', 'D003', 'D004'],
        'department': ['DEPT01', 'DEPT02', 'DEPT03', 'DEPT04'],
        'order_create_mean': [15.0, 25.0, 35.0, 45.0],
        'progress_note_mean': [200.0, 300.0, 400.0, 500.0],
        'consult_response_mean': [45.0, 60.0, 80.0, 100.0],
        'discharge_summary_mean': [180.0, 240.0, 300.0, 360.0],
        'overall_mean': [60.0, 100.0, 150.0, 200.0],
        'overall_std': [20.0, 40.0, 60.0, 80.0],
        'overall_anomaly_rate': [0.05, 0.15, 0.25, 0.35],
        'overall_median': [50.0, 80.0, 120.0, 160.0],
        'overall_p95': [100.0, 180.0, 250.0, 350.0],
        'total_operations': [100, 150, 200, 250]
    }
    df = pd.DataFrame(data)
    df.set_index('doctor_id', inplace=True)
    return df


@pytest.fixture
def mock_anomaly_results():
    """创建模拟异常检测结果列表"""
    from src.anomaly_detector import AnomalyResult, ANOMALY_TYPE_SPEED_SLOW, ANOMALY_TYPE_VOLATILITY_HIGH

    return [
        AnomalyResult(
            doctor_id='D001',
            anomaly_score=85.0,
            anomaly_type=ANOMALY_TYPE_SPEED_SLOW,
            zscore_flags=[1, 5],
            iqr_flags=[2, 6],
            details={'total_operations': 100}
        ),
        AnomalyResult(
            doctor_id='D002',
            anomaly_score=65.0,
            anomaly_type=ANOMALY_TYPE_VOLATILITY_HIGH,
            zscore_flags=[3],
            iqr_flags=[4],
            details={'total_operations': 80}
        ),
    ]
