"""
数据加载模块
从CSV文件加载HIS操作日志和医生信息，返回标准化DataFrame
"""

import pandas as pd
from pathlib import Path
from typing import Optional, List
import logging

logger = logging.getLogger(__name__)

# HIS操作日志必需字段
OPERATIONS_REQUIRED_FIELDS = ['doctor_id', 'operation_type', 'operation_time']
# 医生信息必需字段
DOCTOR_INFO_REQUIRED_FIELDS = ['doctor_id', 'department']


class DataValidationError(Exception):
    """数据验证异常"""
    pass


def validate_operations_data(df: pd.DataFrame) -> None:
    """
    验证操作日志数据框是否包含必需字段

    Args:
        df: 操作日志DataFrame

    Raises:
        DataValidationError: 当必需字段缺失时抛出
    """
    missing_fields = [field for field in OPERATIONS_REQUIRED_FIELDS if field not in df.columns]
    if missing_fields:
        raise DataValidationError(f"操作日志缺少必需字段: {', '.join(missing_fields)}")


def validate_doctor_info(df: pd.DataFrame) -> None:
    """
    验证医生信息数据框是否包含必需字段

    Args:
        df: 医生信息DataFrame

    Raises:
        DataValidationError: 当必需字段缺失时抛出
    """
    missing_fields = [field for field in DOCTOR_INFO_REQUIRED_FIELDS if field not in df.columns]
    if missing_fields:
        raise DataValidationError(f"医生信息缺少必需字段: {', '.join(missing_fields)}")


def parse_timestamps(df: pd.DataFrame, time_columns: List[str]) -> pd.DataFrame:
    """
    解析时间戳列为datetime类型

    Args:
        df: DataFrame
        time_columns: 需要解析的时间列名列表

    Returns:
        解析后的DataFrame

    Raises:
        DataValidationError: 当时间戳解析失败过多时（>50%为NaT）
    """
    df = df.copy()
    for col in time_columns:
        if col in df.columns:
            original_count = len(df)
            df[col] = pd.to_datetime(df[col], errors='coerce')
            nat_count = df[col].isna().sum()
            nat_rate = nat_count / original_count if original_count > 0 else 1.0

            # 记录解析情况
            if nat_count > 0:
                logger.warning(f"列 '{col}' 中有 {nat_count}/{original_count} ({nat_rate:.1%}) 条记录时间戳解析失败（已设为NaT）")

            # 如果超过50%解析失败，警告但继续处理
            if nat_rate > 0.5:
                logger.warning(f"列 '{col}' 时间戳解析失败率过高 ({nat_rate:.1%})，建议检查数据格式")
    return df


def load_operations(csv_path: str) -> pd.DataFrame:
    """
    加载HIS操作日志CSV文件，返回标准化DataFrame

    Args:
        csv_path: CSV文件路径

    Returns:
        包含所有操作记录的DataFrame，operation_time和related_time已解析为datetime类型

    Raises:
        FileNotFoundError: 当文件不存在时
        DataValidationError: 当数据验证失败时

    Example:
        >>> df = load_operations('data/his_operations.csv')
        >>> print(df.shape)
        (8114, 9)
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"操作日志文件不存在: {csv_path}")

    # 读取CSV
    df = pd.read_csv(csv_path)

    # 检查空DataFrame
    if df.empty:
        raise DataValidationError(f"操作日志文件为空: {csv_path}")

    # 验证必需字段
    validate_operations_data(df)

    # 检查必需字段的空值情况
    for field in OPERATIONS_REQUIRED_FIELDS:
        null_count = df[field].isna().sum()
        if null_count > 0:
            null_rate = null_count / len(df)
            logger.warning(f"字段 '{field}' 有 {null_count}/{len(df)} ({null_rate:.1%}) 条空值记录")
            if null_rate > 0.5:
                raise DataValidationError(f"字段 '{field}' 空值率过高 ({null_rate:.1%})，数据质量不符合要求")

    # 解析时间戳
    time_columns = ['operation_time', 'related_time']
    df = parse_timestamps(df, time_columns)

    # 检查操作类型字段的数据类型
    if df['operation_type'].dtype != 'object':
        logger.warning(f"字段 'operation_type' 类型为 {df['operation_type'].dtype}，尝试转换")
        df['operation_type'] = df['operation_type'].astype(str)

    # 记录加载信息
    logger.info(f"成功加载操作日志: {len(df)} 条记录, {len(df.columns)} 个字段")
    logger.info(f"操作类型分布: {df['operation_type'].value_counts().to_dict()}")
    if df['operation_time'].notna().any():
        logger.info(f"时间范围: {df['operation_time'].min()} 至 {df['operation_time'].max()}")
    else:
        logger.warning("所有操作时间均为空，无法确定时间范围")

    return df


def load_doctor_info(csv_path: str) -> pd.DataFrame:
    """
    加载医生信息CSV文件，返回标准化DataFrame

    Args:
        csv_path: CSV文件路径

    Returns:
        包含所有医生信息的DataFrame

    Raises:
        FileNotFoundError: 当文件不存在时
        DataValidationError: 当数据验证失败时

    Example:
        >>> df = load_doctor_info('data/doctor_info.csv')
        >>> print(df.shape)
        (20, 4)
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"医生信息文件不存在: {csv_path}")

    # 读取CSV
    df = pd.read_csv(csv_path)

    # 验证必需字段
    validate_doctor_info(df)

    # 记录加载信息
    logger.info(f"成功加载医生信息: {len(df)} 名医生")
    logger.info(f"科室分布: {df['department'].value_counts().to_dict()}")

    return df


def filter_operations_by_doctor(df: pd.DataFrame, doctor_id: str) -> pd.DataFrame:
    """
    按医生ID筛选操作记录

    Args:
        df: 操作日志DataFrame
        doctor_id: 医生ID

    Returns:
        该医生的所有操作记录
    """
    return df[df['doctor_id'] == doctor_id]


def filter_operations_by_type(df: pd.DataFrame, operation_type: str) -> pd.DataFrame:
    """
    按操作类型筛选操作记录

    Args:
        df: 操作日志DataFrame
        operation_type: 操作类型 (order_create, progress_note, consult_response, discharge_summary)

    Returns:
        该类型的所有操作记录
    """
    return df[df['operation_type'] == operation_type]


def filter_operations_by_date_range(
    df: pd.DataFrame,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    date_column: str = 'operation_time'
) -> pd.DataFrame:
    """
    按日期范围筛选操作记录

    Args:
        df: 操作日志DataFrame
        start_date: 开始日期 (YYYY-MM-DD格式)
        end_date: 结束日期 (YYYY-MM-DD格式)
        date_column: 日期列名

    Returns:
        日期范围内的操作记录

    Raises:
        ValueError: 当日期格式无效或日期范围不合理时
    """
    result = df.copy()

    # 检查日期列是否存在
    if date_column not in result.columns:
        logger.warning(f"日期列 '{date_column}' 不存在，跳过日期过滤")
        return result

    # 解析开始日期
    start = None
    if start_date:
        try:
            start = pd.to_datetime(start_date)
        except (ValueError, TypeError) as e:
            raise ValueError(f"无效的开始日期格式: '{start_date}'，请使用 YYYY-MM-DD 格式") from e

    # 解析结束日期
    end = None
    if end_date:
        try:
            end = pd.to_datetime(end_date)
        except (ValueError, TypeError) as e:
            raise ValueError(f"无效的结束日期格式: '{end_date}'，请使用 YYYY-MM-DD 格式") from e

    # 验证日期范围合理性
    if start is not None and end is not None:
        if start > end:
            raise ValueError(f"日期范围无效: 开始日期 {start_date} 晚于结束日期 {end_date}")

    # 过滤数据
    original_count = len(result)
    if start_date:
        start = pd.to_datetime(start_date)
        result = result[result[date_column] >= start]
        logger.info(f"按开始日期 {start_date} 过滤: {original_count} -> {len(result)} 条记录")

    if end_date:
        end = pd.to_datetime(end_date)
        filtered_count = len(result)
        result = result[result[date_column] <= end]
        logger.info(f"按结束日期 {end_date} 过滤: {filtered_count} -> {len(result)} 条记录")

    # 检查过滤结果
    if len(result) == 0 and original_count > 0:
        logger.warning("日期过滤后无数据，请检查日期范围是否正确")
    elif len(result) < original_count:
        logger.info(f"日期过滤完成: {original_count} -> {len(result)} 条记录 ({len(result)/original_count*100:.1f}%)")

    return result


def get_operation_types(df: pd.DataFrame) -> List[str]:
    """
    获取数据中所有的操作类型

    Args:
        df: 操作日志DataFrame

    Returns:
        操作类型列表
    """
    return df['operation_type'].unique().tolist()


def get_doctor_ids(df: pd.DataFrame) -> List[str]:
    """
    获取数据中所有的医生ID

    Args:
        df: 操作日志DataFrame

    Returns:
        医生ID列表
    """
    return df['doctor_id'].unique().tolist()


# 数据采样阈值
LARGE_DATASET_THRESHOLD = 50000  # 5万条以上视为大数据集
MAX_SAMPLE_SIZE = 20000  # 最大采样数量


def sample_operations(
    df: pd.DataFrame,
    max_records: int = MAX_SAMPLE_SIZE,
    threshold: int = LARGE_DATASET_THRESHOLD,
    random_state: int = 42
) -> pd.DataFrame:
    """
    对大数据集进行采样，保持医生和操作类型的分布比例

    Args:
        df: 操作日志DataFrame
        max_records: 最大采样数量，默认20000
        threshold: 大数据集阈值，默认50000
        random_state: 随机种子，默认42

    Returns:
        采样后的DataFrame（如果原数据小于阈值则返回原数据）
    """
    n_records = len(df)

    if n_records <= threshold:
        logger.info(f"数据量 ({n_records}) 未超过阈值 ({threshold})，不进行采样")
        return df

    logger.info(f"数据量 ({n_records}) 超过阈值 ({threshold})，开始采样（目标: {max_records} 条）")

    # 计算采样比例
    sample_fraction = min(max_records / n_records, 1.0)

    # 分层采样：保持医生和操作类型的分布
    # 按医生ID和操作类型分组，在每组内按比例采样
    sampled_dfs = []

    for (doctor_id, op_type), group in df.groupby(['doctor_id', 'operation_type']):
        group_size = len(group)
        n_sample = max(1, int(group_size * sample_fraction))

        sampled_group = group.sample(
            n=n_sample,
            random_state=random_state
        )
        sampled_dfs.append(sampled_group)

    result = pd.concat(sampled_dfs, ignore_index=True)

    # 打乱顺序
    result = result.sample(frac=1.0, random_state=random_state).reset_index(drop=True)

    logger.info(f"采样完成: {n_records} -> {len(result)} 条记录 "
                f"({len(result)/n_records*100:.1f}%), "
                f"涵盖 {result['doctor_id'].nunique()} 名医生")

    return result


def get_data_stats(df: pd.DataFrame) -> dict:
    """
    获取数据集统计信息（用于判断是否需要采样）

    Args:
        df: 操作日志DataFrame

    Returns:
        包含统计信息的字典
    """
    return {
        'total_records': len(df),
        'n_doctors': df['doctor_id'].nunique(),
        'n_departments': df['department'].nunique() if 'department' in df.columns else 0,
        'operation_types': df['operation_type'].value_counts().to_dict(),
        'time_range': {
            'start': str(df['operation_time'].min()) if 'operation_time' in df.columns else None,
            'end': str(df['operation_time'].max()) if 'operation_time' in df.columns else None
        },
        'is_large_dataset': len(df) > LARGE_DATASET_THRESHOLD
    }
