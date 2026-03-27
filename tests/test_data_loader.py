"""
数据加载模块单元测试
"""

import pytest
import pandas as pd
from src.data_loader import (
    load_operations,
    load_doctor_info,
    filter_operations_by_doctor,
    filter_operations_by_type,
    filter_operations_by_date_range,
    get_operation_types,
    get_doctor_ids,
    DataValidationError,
    validate_operations_data,
    validate_doctor_info,
)


class TestLoadOperations:
    """测试load_operations函数"""

    def test_load_operations_success(self, his_operations_path):
        """测试成功加载操作日志"""
        df = load_operations(his_operations_path)

        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0
        assert 'doctor_id' in df.columns
        assert 'operation_type' in df.columns
        assert 'operation_time' in df.columns

    def test_load_operations_file_not_found(self):
        """测试文件不存在时抛出FileNotFoundError"""
        with pytest.raises(FileNotFoundError):
            load_operations('nonexistent_file.csv')

    def test_load_operations_timestamp_parsing(self, his_operations_path):
        """测试时间戳正确解析为datetime类型"""
        df = load_operations(his_operations_path)

        assert pd.api.types.is_datetime64_any_dtype(df['operation_time'])
        if 'related_time' in df.columns:
            assert pd.api.types.is_datetime64_any_dtype(df['related_time'])

    def test_load_operations_data_validation(self):
        """测试数据验证功能"""
        # 缺少必需字段的DataFrame
        invalid_df = pd.DataFrame({
            'doctor_id': ['D001'],
            'operation_type': ['order_create']
            # 缺少 operation_time
        })

        with pytest.raises(DataValidationError) as exc_info:
            validate_operations_data(invalid_df)

        assert 'operation_time' in str(exc_info.value)


class TestLoadDoctorInfo:
    """测试load_doctor_info函数"""

    def test_load_doctor_info_success(self, doctor_info_path):
        """测试成功加载医生信息"""
        df = load_doctor_info(doctor_info_path)

        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0
        assert 'doctor_id' in df.columns
        assert 'department' in df.columns

    def test_load_doctor_info_file_not_found(self):
        """测试文件不存在时抛出FileNotFoundError"""
        with pytest.raises(FileNotFoundError):
            load_doctor_info('nonexistent_file.csv')

    def test_load_doctor_info_validation(self):
        """测试医生信息数据验证功能"""
        # 缺少必需字段的DataFrame
        invalid_df = pd.DataFrame({
            'doctor_id': ['D001']
            # 缺少 department
        })

        with pytest.raises(DataValidationError) as exc_info:
            validate_doctor_info(invalid_df)

        assert 'department' in str(exc_info.value)


class TestFilterOperations:
    """测试过滤操作相关函数"""

    def test_filter_operations_by_doctor(self, sample_operations_df):
        """测试按医生ID筛选"""
        result = filter_operations_by_doctor(sample_operations_df, 'D001')

        assert len(result) == 2
        assert all(result['doctor_id'] == 'D001')

    def test_filter_operations_by_doctor_not_found(self, sample_operations_df):
        """测试筛选不存在的医生返回空DataFrame"""
        result = filter_operations_by_doctor(sample_operations_df, 'D999')

        assert len(result) == 0

    def test_filter_operations_by_type(self, sample_operations_df):
        """测试按操作类型筛选"""
        result = filter_operations_by_type(sample_operations_df, 'order_create')

        assert len(result) == 2
        assert all(result['operation_type'] == 'order_create')

    def test_filter_operations_by_type_not_found(self, sample_operations_df):
        """测试筛选不存在的操作类型返回空DataFrame"""
        result = filter_operations_by_type(sample_operations_df, 'nonexistent_type')

        assert len(result) == 0

    def test_filter_operations_by_date_range(self, sample_operations_df):
        """测试按日期范围筛选"""
        start_date = '2026-01-01 10:00:00'
        end_date = '2026-01-01 15:00:00'

        result = filter_operations_by_date_range(
            sample_operations_df,
            start_date=start_date,
            end_date=end_date
        )

        assert len(result) == 3  # R002, R003, R004

    def test_filter_operations_by_date_range_start_only(self, sample_operations_df):
        """测试只指定开始日期"""
        start_date = '2026-01-01 12:00:00'

        result = filter_operations_by_date_range(
            sample_operations_df,
            start_date=start_date
        )

        # R001(09:00), R002(10:00), R003(11:00) < 12:00; R004(14:00), R005(16:00) >= 12:00
        assert len(result) == 2  # R004, R005

    def test_filter_operations_by_date_range_end_only(self, sample_operations_df):
        """测试只指定结束日期"""
        end_date = '2026-01-01 12:00:00'

        result = filter_operations_by_date_range(
            sample_operations_df,
            end_date=end_date
        )

        # R001(09:00), R002(10:00), R003(11:00) <= 12:00; R004(14:00), R005(16:00) > 12:00
        assert len(result) == 3  # R001, R002, R003

    def test_filter_operations_by_date_range_no_filter(self, sample_operations_df):
        """测试不指定日期范围返回所有数据"""
        result = filter_operations_by_date_range(sample_operations_df)

        assert len(result) == len(sample_operations_df)


class TestGetMetadata:
    """测试获取元数据相关函数"""

    def test_get_operation_types(self, his_operations_path):
        """测试获取所有操作类型"""
        df = load_operations(his_operations_path)
        operation_types = get_operation_types(df)

        assert isinstance(operation_types, list)
        assert len(operation_types) > 0
        assert 'order_create' in operation_types
        assert 'progress_note' in operation_types
        assert 'consult_response' in operation_types
        assert 'discharge_summary' in operation_types

    def test_get_doctor_ids(self, his_operations_path):
        """测试获取所有医生ID"""
        df = load_operations(his_operations_path)
        doctor_ids = get_doctor_ids(df)

        assert isinstance(doctor_ids, list)
        assert len(doctor_ids) > 0
        # 检查是否有正确的格式
        for doctor_id in doctor_ids:
            assert doctor_id.startswith('D')
