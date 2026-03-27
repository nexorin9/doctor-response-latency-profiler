"""
医生行为聚类分析模块
用K-means聚类分析医生工作模式，识别不同类型的工作负荷特征（高效型、波动型、缓慢型等）
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

# 聚类数量默认值
DEFAULT_N_CLUSTERS = 4

# 聚类标签常量
CLUSTER_LABEL_EFFICIENT = 'efficient'          # 高效型
CLUSTER_LABEL_VOLATILE = 'volatile'            # 波动型
CLUSTER_LABEL_SLOW = 'slow'                    # 缓慢型
CLUSTER_LABEL_NORMAL = 'normal'                 # 正常型

# 聚类中心特征描述（用于标签判定）
# 高效型：低均值、低标准差、低异常率
# 波动型：低/中均值、高标准差
# 缓慢型：高均值
# 正常型：中均值、中标准差


@dataclass
class ClusteringResult:
    """聚类结果数据类"""
    doctor_id: str
    cluster_id: int
    cluster_label: str
    distances: Dict[int, float]  # 到各聚类中心的距离
    features: Dict[str, float]  # 原始特征

    def to_dict(self) -> Dict[str, Any]:
        return {
            'doctor_id': self.doctor_id,
            'cluster_id': self.cluster_id,
            'cluster_label': self.cluster_label,
            'distances': {k: round(v, 4) for k, v in self.distances.items()},
            'features': {k: (round(v, 4) if isinstance(v, (int, float)) else v) for k, v in self.features.items()}
        }


def extract_features(latency_df: pd.DataFrame) -> pd.DataFrame:
    """
    从时延数据提取聚类特征向量（向量化优化版本）

    特征向量包含：
    - order_create_mean: 医嘱开立平均时延
    - progress_note_mean: 病程记录平均时延
    - consult_response_mean: 会诊响应平均时延
    - discharge_summary_mean: 出院小结平均时延
    - overall_mean: 总体平均时延
    - overall_std: 总体标准差
    - overall_anomaly_rate: 总体异常率
    - total_operations: 总操作数

    Args:
        latency_df: 操作日志 DataFrame，需包含 doctor_id, operation_type, latency_minutes

    Returns:
        包含每个医生特征向量的 DataFrame，index 为 doctor_id
    """
    from .latency_engine import (
        OP_ORDER_CREATE, OP_PROGRESS_NOTE,
        OP_CONSULT_RESPONSE, OP_DISCHARGE_SUMMARY
    )

    op_types = [OP_ORDER_CREATE, OP_PROGRESS_NOTE, OP_CONSULT_RESPONSE, OP_DISCHARGE_SUMMARY]

    # 向量化：一次性计算各医生各操作类型的统计量
    grouped = latency_df.groupby(['doctor_id', 'operation_type'])['latency_minutes']

    # 使用 agg 一次性计算多个统计量
    stats_df = grouped.agg(['mean', 'count', 'std', 'median', lambda x: x.quantile(0.95)]).reset_index()
    stats_df.columns = ['doctor_id', 'operation_type', 'mean', 'count', 'std', 'median', 'p95']

    # 透视表：将操作类型作为列
    mean_pivot = stats_df.pivot(index='doctor_id', columns='operation_type', values='mean')
    count_pivot = stats_df.pivot(index='doctor_id', columns='operation_type', values='count')

    # 构建特征 DataFrame
    features = pd.DataFrame(index=mean_pivot.index)
    features.index.name = 'doctor_id'

    # 添加各操作类型的均值和计数
    for op_type in op_types:
        if op_type in mean_pivot.columns:
            features[f'{op_type}_mean'] = mean_pivot[op_type]
        else:
            features[f'{op_type}_mean'] = np.nan

        if op_type in count_pivot.columns:
            features[f'{op_type}_count'] = count_pivot[op_type]
        else:
            features[f'{op_type}_count'] = 0

    # 向量化计算总体统计
    overall_stats = latency_df.groupby('doctor_id')['latency_minutes'].agg(
        overall_mean='mean',
        overall_std='std',
        overall_median='median',
        overall_p95=lambda x: x.quantile(0.95),
        total_operations='count'
    ).reset_index()

    # 计算异常率（向量化）
    threshold = 120
    # 按医生分组计算异常数量和总数
    anomaly_grouped = latency_df.groupby('doctor_id')['latency_minutes'].apply(
        lambda x: (x > threshold).sum() / len(x)
    )
    overall_stats['overall_anomaly_rate'] = overall_stats['doctor_id'].map(anomaly_grouped)

    # 合并到 features
    features = features.reset_index()
    features = features.merge(overall_stats, on='doctor_id', how='left')

    # 获取科室信息
    dept_info = latency_df.groupby('doctor_id')['department'].first().reset_index()
    features = features.merge(dept_info, on='doctor_id', how='left')

    # 设置 doctor_id 为索引
    features.set_index('doctor_id', inplace=True)

    logger.info(f"特征提取完成: {len(features)} 名医生, {len(features.columns)} 个特征")

    return features


def normalize_features(features: pd.DataFrame) -> pd.DataFrame:
    """
    对特征进行 min-max 标准化（向量化优化版本）

    将所有数值特征缩放到 [0, 1] 范围，避免不同量纲的影响

    Args:
        features: 特征 DataFrame

    Returns:
        标准化后的特征 DataFrame
    """
    # 选择需要标准化的数值列（排除 doctor_id 和 department）
    numeric_cols = features.select_dtypes(include=[np.number]).columns

    normalized = features.copy()

    if len(numeric_cols) == 0:
        return normalized

    # 向量化：使用 pandas 的广播机制一次性标准化所有列
    # 获取数值数据
    numeric_data = normalized[numeric_cols]

    # 计算每列的 min 和 max（忽略 NaN）
    mins = numeric_data.min()
    maxs = numeric_data.max()

    # 计算范围，避免除零
    ranges = maxs - mins
    ranges = ranges.replace(0, 1)  # 如果所有值相同，设为1避免除零

    # 向量化标准化
    normalized[numeric_cols] = (numeric_data - mins) / ranges

    logger.debug(f"特征标准化完成: {len(numeric_cols)} 个数值特征")

    return normalized


def cluster_doctors(
    features: pd.DataFrame,
    n_clusters: int = DEFAULT_N_CLUSTERS,
    random_state: int = 42
) -> Tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    """
    对医生进行 K-means 聚类

    Args:
        features: 标准化后的特征 DataFrame
        n_clusters: 聚类数量，默认4
        random_state: 随机种子，默认42

    Returns:
        (labels, centroids, feature_names)
        - labels: 每个医生的聚类标签
        - centroids: 聚类中心坐标
        - feature_names: 特征名称列表
    """
    try:
        from sklearn.cluster import KMeans
        from sklearn.impute import SimpleImputer
    except ImportError:
        logger.error("scikit-learn 未安装，请运行: pip install scikit-learn")
        raise ImportError("scikit-learn is required for clustering. Install with: pip install scikit-learn")

    # 选择用于聚类的数值特征列
    numeric_features = features.select_dtypes(include=[np.number])

    # 处理缺失值：使用 sklearn 的 SimpleImputer 用均值填充
    imputer = SimpleImputer(strategy='mean')
    numeric_features_imputed = imputer.fit_transform(numeric_features)

    # 确保有足够的样本
    if len(numeric_features_imputed) < n_clusters:
        logger.warning(f"样本数量 ({len(numeric_features_imputed)}) 少于聚类数量 ({n_clusters})，调整聚类数")
        n_clusters = max(1, len(numeric_features_imputed))

    feature_names = numeric_features.columns.tolist()
    X = numeric_features_imputed

    # K-means 聚类
    kmeans = KMeans(
        n_clusters=n_clusters,
        random_state=random_state,
        n_init=10,
        max_iter=300
    )

    labels = kmeans.fit_predict(X)
    centroids = kmeans.cluster_centers_

    logger.info(f"K-means 聚类完成: {n_clusters} 个聚类, {len(labels)} 个样本")

    return labels, centroids, feature_names


def label_clusters(
    labels: np.ndarray,
    centroids: np.ndarray,
    feature_names: List[str]
) -> Dict[int, str]:
    """
    为每个聚类生成标签（如高效型、波动型、缓慢型、正常型）

    根据聚类中心的特征值判定：
    - 高效型 (efficient): 低均值、低异常率
    - 波动型 (volatile): 高标准差
    - 缓慢型 (slow): 高均值
    - 正常型 (normal): 其他

    Args:
        labels: 聚类标签
        centroids: 聚类中心坐标
        feature_names: 特征名称列表

    Returns:
        {cluster_id: cluster_label} 字典
    """
    n_clusters = len(centroids)

    # 找到特征索引
    feature_to_idx = {name: idx for idx, name in enumerate(feature_names)}

    # 获取关键特征的列索引
    overall_mean_idx = feature_to_idx.get('overall_mean', None)
    overall_std_idx = feature_to_idx.get('overall_std', None)
    overall_anomaly_rate_idx = feature_to_idx.get('overall_anomaly_rate', None)

    cluster_labels = {}

    for cluster_id in range(n_clusters):
        centroid = centroids[cluster_id]

        # 获取该聚类中心的特征值
        mean_val = centroid[overall_mean_idx] if overall_mean_idx is not None else 0.5
        std_val = centroid[overall_std_idx] if overall_std_idx is not None else 0.5
        anomaly_rate = centroid[overall_anomaly_rate_idx] if overall_anomaly_rate_idx is not None else 0.5

        # 判定逻辑
        # 使用标准化后的值，阈值设定在0.4-0.6之间
        LOW_THRESHOLD = 0.4
        HIGH_THRESHOLD = 0.6

        if mean_val < LOW_THRESHOLD and anomaly_rate < LOW_THRESHOLD:
            # 低均值、低异常率 -> 高效型
            label = CLUSTER_LABEL_EFFICIENT
        elif std_val > HIGH_THRESHOLD:
            # 高标准差 -> 波动型
            label = CLUSTER_LABEL_VOLATILE
        elif mean_val > HIGH_THRESHOLD:
            # 高均值 -> 缓慢型
            label = CLUSTER_LABEL_SLOW
        else:
            # 其他 -> 正常型
            label = CLUSTER_LABEL_NORMAL

        cluster_labels[cluster_id] = label

        logger.debug(f"聚类 {cluster_id}: label={label}, "
                    f"mean={mean_val:.3f}, std={std_val:.3f}, anomaly_rate={anomaly_rate:.3f}")

    return cluster_labels


def calculate_cluster_distances(
    features: pd.DataFrame,
    centroids: np.ndarray,
    feature_names: List[str]
) -> np.ndarray:
    """
    计算每个样本到各聚类中心的距离（向量化优化版本）

    Args:
        features: 标准化后的特征 DataFrame
        centroids: 聚类中心坐标
        feature_names: 特征名称列表

    Returns:
        距离矩阵 (n_samples, n_clusters)
    """
    from sklearn.metrics import pairwise_distances

    numeric_features = features.select_dtypes(include=[np.number]).fillna(0)
    X = numeric_features.values

    # 使用 sklearn 的 pairwise_distances 向量化计算欧氏距离
    distances = pairwise_distances(X, centroids, metric='euclidean')

    return distances


def cluster_analysis(
    latency_df: pd.DataFrame,
    n_clusters: int = DEFAULT_N_CLUSTERS
) -> Dict[str, Any]:
    """
    执行完整的聚类分析流程

    Args:
        latency_df: 操作日志 DataFrame
        n_clusters: 聚类数量

    Returns:
        包含聚类结果的字典
    """
    # 1. 提取特征
    features = extract_features(latency_df)

    # 2. 标准化特征
    normalized_features = normalize_features(features)

    # 3. K-means 聚类
    labels, centroids, feature_names = cluster_doctors(normalized_features, n_clusters)

    # 4. 为聚类生成标签
    cluster_label_map = label_clusters(labels, centroids, feature_names)

    # 5. 计算距离
    distances = calculate_cluster_distances(normalized_features, centroids, feature_names)

    # 6. 构建结果
    results = []
    for i, doctor_id in enumerate(features.index):
        cluster_id = int(labels[i])
        result = ClusteringResult(
            doctor_id=doctor_id,
            cluster_id=cluster_id,
            cluster_label=cluster_label_map[cluster_id],
            distances={j: float(distances[i, j]) for j in range(len(centroids))},
            features=features.iloc[i].to_dict()
        )
        results.append(result)

    # 7. 统计各聚类的医生数量
    cluster_counts = {}
    for result in results:
        label = result.cluster_label
        if label not in cluster_counts:
            cluster_counts[label] = 0
        cluster_counts[label] += 1

    logger.info(f"聚类分析完成: {len(results)} 名医生分为 {n_clusters} 个聚类")
    logger.info(f"聚类分布: {cluster_counts}")

    return {
        'results': results,
        'n_clusters': n_clusters,
        'cluster_labels': cluster_label_map,
        'cluster_counts': cluster_counts,
        'centroids': centroids.tolist(),
        'feature_names': feature_names
    }


def get_cluster_summary(
    cluster_results: List[ClusteringResult],
    features: pd.DataFrame
) -> Dict[int, Dict[str, Any]]:
    """
    获取各聚类的汇总统计信息

    Args:
        cluster_results: 聚类结果列表
        features: 原始特征 DataFrame

    Returns:
        {cluster_id: {label, count, avg_features}} 字典
    """
    from collections import defaultdict

    cluster_data = defaultdict(list)
    cluster_label_map = {}

    for result in cluster_results:
        cluster_data[result.cluster_id].append(result)
        cluster_label_map[result.cluster_id] = result.cluster_label

    summary = {}

    for cluster_id, results in cluster_data.items():
        # 计算该聚类的特征均值
        feature_cols = ['overall_mean', 'overall_std', 'overall_anomaly_rate']
        feature_means = {}

        for col in feature_cols:
            if col in features.columns:
                values = [r.features.get(col) for r in results if r.features.get(col) is not None]
                if values:
                    feature_means[col] = np.mean(values)

        summary[cluster_id] = {
            'cluster_id': cluster_id,
            'label': cluster_label_map[cluster_id],
            'count': len(results),
            'doctor_ids': [r.doctor_id for r in results],
            'avg_features': feature_means
        }

    return summary
