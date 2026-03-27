"""
配置管理模块
从 YAML 配置文件加载分析参数，支持自定义配置文件路径
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

import yaml

from .report_generator import ReportConfig
from .data_loader import LARGE_DATASET_THRESHOLD, MAX_SAMPLE_SIZE

logger = logging.getLogger(__name__)

# 默认配置文件名
DEFAULT_CONFIG_FILE = 'config.yaml'


@dataclass
class DataConfig:
    """数据文件配置"""
    operations_csv: str = "data/his_operations.csv"
    doctor_info_csv: str = "data/doctor_info.csv"
    quality_csv: str = "data/quality_indicators.csv"


@dataclass
class AnomalyConfig:
    """异常检测配置"""
    zscore_threshold: float = 2.0
    iqr_k: float = 1.5


@dataclass
class ClusteringConfig:
    """聚类分析配置"""
    n_clusters: int = 4
    feature_names: List[str] = field(default_factory=lambda: [
        "mean_latency", "std_latency", "anomaly_rate"
    ])


@dataclass
class LLMConfig:
    """LLM报告生成配置"""
    provider: str = "openai"
    model: str = "gpt-4o-mini"
    temperature: float = 0.3
    max_tokens: int = 2000


@dataclass
class PerformanceConfig:
    """性能优化配置"""
    auto_sample: bool = True
    max_sample_size: int = MAX_SAMPLE_SIZE
    large_dataset_threshold: int = LARGE_DATASET_THRESHOLD


@dataclass
class OutputConfig:
    """输出配置"""
    output_dir: str = "reports"
    save_json: bool = True
    save_csv: bool = True
    save_markdown: bool = True


@dataclass
class VisualizationConfig:
    """可视化配置"""
    enabled: bool = True
    dpi: int = 150
    figure_size: List[float] = field(default_factory=lambda: [10, 6])
    chart_types: List[str] = field(default_factory=lambda: [
        "latency_bar", "boxplot", "heatmap", "timeline"
    ])


@dataclass
class ProfilerSettings:
    """完整分析引擎配置"""
    data: DataConfig = field(default_factory=DataConfig)
    anomaly: AnomalyConfig = field(default_factory=AnomalyConfig)
    clustering: ClusteringConfig = field(default_factory=ClusteringConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    performance: PerformanceConfig = field(default_factory=PerformanceConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    visualization: VisualizationConfig = field(default_factory=VisualizationConfig)


def load_config(config_path: Optional[str] = None) -> ProfilerSettings:
    """
    从 YAML 文件加载配置

    Args:
        config_path: 配置文件路径，None 则使用默认路径 config.yaml

    Returns:
        ProfilerSettings 配置对象

    Raises:
        FileNotFoundError: 配置文件不存在
        yaml.YAMLError: YAML 解析错误
    """
    if config_path is None:
        # 尝试从多个位置查找配置文件
        possible_paths = [
            Path.cwd() / DEFAULT_CONFIG_FILE,
            Path(__file__).parent.parent / DEFAULT_CONFIG_FILE,
        ]

        # 检查环境变量指定的路径
        env_config_path = os.environ.get('DR_LATEN_CONFIG')
        if env_config_path:
            possible_paths.insert(0, Path(env_config_path))

        found_path = None
        for p in possible_paths:
            if p.exists():
                found_path = p
                break

        if found_path is None:
            logger.warning(f"未找到配置文件，使用默认配置")
            return ProfilerSettings()

        config_path = str(found_path)

    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    logger.info(f"加载配置文件: {config_path}")

    with open(config_file, 'r', encoding='utf-8') as f:
        raw_config = yaml.safe_load(f)

    if raw_config is None:
        logger.warning(f"配置文件为空，使用默认配置")
        return ProfilerSettings()

    # 解析各部分配置
    settings = ProfilerSettings()

    # 数据配置
    if 'data' in raw_config:
        data_cfg = raw_config['data']
        settings.data = DataConfig(
            operations_csv=data_cfg.get('operations_csv', settings.data.operations_csv),
            doctor_info_csv=data_cfg.get('doctor_info_csv', settings.data.doctor_info_csv),
            quality_csv=data_cfg.get('quality_csv', settings.data.quality_csv),
        )

    # 异常检测配置
    if 'anomaly' in raw_config:
        anomaly_cfg = raw_config['anomaly']
        settings.anomaly = AnomalyConfig(
            zscore_threshold=anomaly_cfg.get('zscore_threshold', settings.anomaly.zscore_threshold),
            iqr_k=anomaly_cfg.get('iqr_k', settings.anomaly.iqr_k),
        )

    # 聚类配置
    if 'clustering' in raw_config:
        cluster_cfg = raw_config['clustering']
        settings.clustering = ClusteringConfig(
            n_clusters=cluster_cfg.get('n_clusters', settings.clustering.n_clusters),
            feature_names=cluster_cfg.get('feature_names', settings.clustering.feature_names),
        )

    # LLM配置
    if 'llm' in raw_config:
        llm_cfg = raw_config['llm']
        settings.llm = LLMConfig(
            provider=llm_cfg.get('provider', settings.llm.provider),
            model=llm_cfg.get('model', settings.llm.model),
            temperature=llm_cfg.get('temperature', settings.llm.temperature),
            max_tokens=llm_cfg.get('max_tokens', settings.llm.max_tokens),
        )

    # 性能配置
    if 'performance' in raw_config:
        perf_cfg = raw_config['performance']
        settings.performance = PerformanceConfig(
            auto_sample=perf_cfg.get('auto_sample', settings.performance.auto_sample),
            max_sample_size=perf_cfg.get('max_sample_size', settings.performance.max_sample_size),
            large_dataset_threshold=perf_cfg.get('large_dataset_threshold', settings.performance.large_dataset_threshold),
        )

    # 输出配置
    if 'output' in raw_config:
        out_cfg = raw_config['output']
        settings.output = OutputConfig(
            output_dir=out_cfg.get('output_dir', settings.output.output_dir),
            save_json=out_cfg.get('save_json', settings.output.save_json),
            save_csv=out_cfg.get('save_csv', settings.output.save_csv),
            save_markdown=out_cfg.get('save_markdown', settings.output.save_markdown),
        )

    # 可视化配置
    if 'visualization' in raw_config:
        viz_cfg = raw_config['visualization']
        settings.visualization = VisualizationConfig(
            enabled=viz_cfg.get('enabled', settings.visualization.enabled),
            dpi=viz_cfg.get('dpi', settings.visualization.dpi),
            figure_size=viz_cfg.get('figure_size', settings.visualization.figure_size),
            chart_types=viz_cfg.get('chart_types', settings.visualization.chart_types),
        )

    logger.info(f"配置加载完成")
    return settings


def config_to_profiler_config(settings: ProfilerSettings) -> Dict[str, Any]:
    """
    将 ProfilerSettings 转换为 DoctorLatencyProfiler 使用的配置字典

    Args:
        settings: ProfilerSettings 配置对象

    Returns:
        可用于 DoctorLatencyProfiler 的配置字典
    """
    # 构建 ReportConfig
    report_config = ReportConfig(
        model=settings.llm.model,
        temperature=settings.llm.temperature,
        max_tokens=settings.llm.max_tokens,
        provider=settings.llm.provider,
    )

    return {
        'operations_csv': settings.data.operations_csv,
        'doctor_info_csv': settings.data.doctor_info_csv,
        'quality_csv': settings.data.quality_csv,
        'zscore_threshold': settings.anomaly.zscore_threshold,
        'iqr_k': settings.anomaly.iqr_k,
        'n_clusters': settings.clustering.n_clusters,
        'report_config': report_config,
        'output_dir': settings.output.output_dir,
        'auto_sample': settings.performance.auto_sample,
        'max_sample_size': settings.performance.max_sample_size,
        'large_dataset_threshold': settings.performance.large_dataset_threshold,
    }


def validate_config(settings: ProfilerSettings) -> List[str]:
    """
    验证配置参数的有效性

    Args:
        settings: ProfilerSettings 配置对象

    Returns:
        警告信息列表（空列表表示配置有效）
    """
    warnings = []

    # 检查 Z-score 阈值
    if settings.anomaly.zscore_threshold <= 0:
        warnings.append("zscore_threshold 必须大于 0")

    # 检查 IQR 系数
    if settings.anomaly.iqr_k <= 0:
        warnings.append("iqr_k 必须大于 0")

    # 检查聚类数量
    if settings.clustering.n_clusters < 2:
        warnings.append("n_clusters 必须 >= 2")

    # 检查 LLM 温度
    if not 0 <= settings.llm.temperature <= 2:
        warnings.append("llm.temperature 应该在 0-2 范围内")

    # 检查 max_tokens
    if settings.llm.max_tokens <= 0:
        warnings.append("llm.max_tokens 必须大于 0")

    # 检查性能参数
    if settings.performance.max_sample_size <= 0:
        warnings.append("max_sample_size 必须大于 0")

    if settings.performance.large_dataset_threshold <= 0:
        warnings.append("large_dataset_threshold 必须大于 0")

    return warnings


def print_config(settings: ProfilerSettings) -> None:
    """
    打印配置信息（用于调试）

    Args:
        settings: ProfilerSettings 配置对象
    """
    print("=" * 50)
    print("当前配置:")
    print("=" * 50)
    print(f"\n[数据文件]")
    print(f"  operations_csv: {settings.data.operations_csv}")
    print(f"  doctor_info_csv: {settings.data.doctor_info_csv}")
    print(f"  quality_csv: {settings.data.quality_csv}")

    print(f"\n[异常检测]")
    print(f"  zscore_threshold: {settings.anomaly.zscore_threshold}")
    print(f"  iqr_k: {settings.anomaly.iqr_k}")

    print(f"\n[聚类分析]")
    print(f"  n_clusters: {settings.clustering.n_clusters}")
    print(f"  feature_names: {settings.clustering.feature_names}")

    print(f"\n[LLM]")
    print(f"  provider: {settings.llm.provider}")
    print(f"  model: {settings.llm.model}")
    print(f"  temperature: {settings.llm.temperature}")
    print(f"  max_tokens: {settings.llm.max_tokens}")

    print(f"\n[性能优化]")
    print(f"  auto_sample: {settings.performance.auto_sample}")
    print(f"  max_sample_size: {settings.performance.max_sample_size}")
    print(f"  large_dataset_threshold: {settings.performance.large_dataset_threshold}")

    print(f"\n[输出]")
    print(f"  output_dir: {settings.output.output_dir}")
    print(f"  save_json: {settings.output.save_json}")
    print(f"  save_csv: {settings.output.save_csv}")
    print(f"  save_markdown: {settings.output.save_markdown}")

    print(f"\n[可视化]")
    print(f"  enabled: {settings.visualization.enabled}")
    print(f"  dpi: {settings.visualization.dpi}")
    print(f"  figure_size: {settings.visualization.figure_size}")
    print(f"  chart_types: {settings.visualization.chart_types}")
    print("=" * 50)