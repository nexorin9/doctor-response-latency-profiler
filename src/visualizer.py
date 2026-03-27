"""
数据可视化模块
生成时延分布可视化图表（柱状图、箱线图、热力图），帮助直观理解医生工作负荷
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# 操作类型中文映射
OP_TYPE_NAMES = {
    'order_create': '医嘱开立',
    'progress_note': '病程记录',
    'consult_response': '会诊响应',
    'discharge_summary': '出院小结'
}

# 聚类标签中文映射
CLUSTER_LABEL_NAMES = {
    'efficient': '高效型',
    'volatile': '波动型',
    'slow': '缓慢型',
    'normal': '正常型'
}


def plot_doctor_latency(
    doctor_id: str,
    latency_stats: Dict[str, Any],
    output_path: str
) -> str:
    """
    生成单个医生的时延柱状图

    Args:
        doctor_id: 医生ID
        latency_stats: 包含时延统计的字典，需包含 'breakdown' 键
        output_path: 输出图片路径

    Returns:
        输出图片路径
    """
    try:
        import matplotlib.pyplot as plt
        import matplotlib
        matplotlib.use('Agg')  # 非交互式后端
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
    except ImportError:
        logger.error("matplotlib 未安装，请运行: pip install matplotlib")
        raise ImportError("matplotlib is required for visualization")

    breakdown = latency_stats.get('breakdown', {})

    if not breakdown:
        logger.warning(f"医生 {doctor_id} 无时延统计数据")
        return output_path

    # 准备数据
    op_types = []
    means = []
    medians = []
    p95s = []
    counts = []

    for op_type, stats in breakdown.items():
        op_types.append(OP_TYPE_NAMES.get(op_type, op_type))
        means.append(stats.get('mean', 0))
        medians.append(stats.get('median', 0))
        p95s.append(stats.get('p95', 0))
        counts.append(stats.get('count', 0))

    if not op_types:
        logger.warning(f"医生 {doctor_id} 无有效操作类型数据")
        return output_path

    # 创建图表
    fig, ax = plt.subplots(figsize=(10, 6))

    x = np.arange(len(op_types))
    width = 0.25

    bars1 = ax.bar(x - width, means, width, label='均值', color='#4472C4')
    bars2 = ax.bar(x, medians, width, label='中位数', color='#ED7D31')
    bars3 = ax.bar(x + width, p95s, width, label='P95', color='#A5A5A5')

    ax.set_xlabel('操作类型', fontsize=12)
    ax.set_ylabel('时延（分钟）', fontsize=12)
    ax.set_title(f'医生 {doctor_id} 操作时延分析', fontsize=14, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(op_types)
    ax.legend()
    ax.grid(axis='y', alpha=0.3)

    # 添加数值标签
    for bars in [bars1, bars2, bars3]:
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax.annotate(f'{height:.1f}',
                           xy=(bar.get_x() + bar.get_width() / 2, height),
                           xytext=(0, 3),
                           textcoords="offset points",
                           ha='center', va='bottom', fontsize=8)

    # 添加操作数量标注
    for i, count in enumerate(counts):
        ax.text(i, -ax.get_ylim()[1] * 0.05, f'n={count}',
               ha='center', va='top', fontsize=9, color='#666666')

    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"医生时延柱状图已保存: {output_path}")
    return output_path


def plot_latency_boxplot(
    all_doctors_latency: pd.DataFrame,
    output_path: str
) -> str:
    """
    生成全体医生时延箱线图

    Args:
        all_doctors_latency: 包含所有医生时延数据的 DataFrame
            需包含列: doctor_id, operation_type, latency_minutes
        output_path: 输出图片路径

    Returns:
        输出图片路径
    """
    try:
        import matplotlib.pyplot as plt
        import matplotlib
        matplotlib.use('Agg')
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
    except ImportError:
        logger.error("matplotlib 未安装")
        raise

    if all_doctors_latency.empty:
        logger.warning("无时延数据可绘制")
        return output_path

    # 按操作类型分组
    op_types = all_doctors_latency['operation_type'].unique()
    data_by_type = {}

    for op_type in op_types:
        type_data = all_doctors_latency[
            all_doctors_latency['operation_type'] == op_type
        ]['latency_minutes'].dropna()

        if len(type_data) > 0:
            data_by_type[OP_TYPE_NAMES.get(op_type, op_type)] = type_data.values

    if not data_by_type:
        logger.warning("无有效数据可绘制箱线图")
        return output_path

    # 创建图表
    fig, ax = plt.subplots(figsize=(12, 6))

    labels = list(data_by_type.keys())
    data = [data_by_type[label] for label in labels]

    bp = ax.boxplot(data, labels=labels, patch_artist=True)

    # 设置颜色
    colors = ['#4472C4', '#ED7D31', '#A5A5A5', '#5B9BD5', '#70AD47']
    for patch, color in zip(bp['boxes'], colors[:len(bp['boxes'])]):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)

    ax.set_xlabel('操作类型', fontsize=12)
    ax.set_ylabel('时延（分钟）', fontsize=12)
    ax.set_title('全体医生各操作类型时延分布', fontsize=14, fontweight='bold')
    ax.grid(axis='y', alpha=0.3)

    # 添加统计信息
    stats_text = []
    for label, values in data_by_type.items():
        stats_text.append(f'{label}: 中位数={np.median(values):.1f}min, P95={np.percentile(values, 95):.1f}min')

    ax.text(0.02, 0.98, '\n'.join(stats_text),
            transform=ax.transAxes, fontsize=9,
            verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"全体医生时延箱线图已保存: {output_path}")
    return output_path


def plot_department_heatmap(
    dept_latency: Dict[str, Dict[str, float]],
    output_path: str
) -> str:
    """
    生成科室时延热力图

    Args:
        dept_latency: 科室时延数据，格式为:
            {
                'DEPT01': {
                    'order_create_mean': 15.2,
                    'progress_note_mean': 320.5,
                    ...
                },
                ...
            }
        output_path: 输出图片路径

    Returns:
        输出图片路径
    """
    try:
        import matplotlib.pyplot as plt
        import matplotlib
        matplotlib.use('Agg')
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
    except ImportError:
        logger.error("matplotlib 未安装")
        raise

    if not dept_latency:
        logger.warning("无科室时延数据可绘制热力图")
        return output_path

    # 准备数据矩阵
    op_types = ['order_create_mean', 'progress_note_mean', 'consult_response_mean', 'discharge_summary_mean']
    op_labels = ['医嘱开立', '病程记录', '会诊响应', '出院小结']

    depts = sorted(dept_latency.keys())
    data_matrix = []

    for dept in depts:
        row = []
        for op_type in op_types:
            value = dept_latency.get(dept, {}).get(op_type, np.nan)
            row.append(value)
        data_matrix.append(row)

    data_array = np.array(data_matrix)

    # 创建图表
    fig, ax = plt.subplots(figsize=(10, max(6, len(depts) * 0.5 + 2)))

    # 绘制热力图
    im = ax.imshow(data_array, cmap='RdYlGn_r', aspect='auto')

    # 设置坐标轴
    ax.set_xticks(np.arange(len(op_labels)))
    ax.set_yticks(np.arange(len(depts)))
    ax.set_xticklabels(op_labels)
    ax.set_yticklabels(depts)

    # 添加数值标签
    for i in range(len(depts)):
        for j in range(len(op_labels)):
            value = data_array[i, j]
            if not np.isnan(value):
                text = ax.text(j, i, f'{value:.1f}',
                              ha="center", va="center", color="black", fontsize=9)
            else:
                text = ax.text(j, i, 'N/A',
                              ha="center", va="center", color="gray", fontsize=9)

    ax.set_title('各科室各操作类型平均时延热力图', fontsize=14, fontweight='bold')
    ax.set_xlabel('操作类型', fontsize=12)
    ax.set_ylabel('科室', fontsize=12)

    # 添加颜色条
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label('时延（分钟）', fontsize=10)

    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"科室时延热力图已保存: {output_path}")
    return output_path


def plot_anomaly_timeline(
    latency_df: pd.DataFrame,
    output_path: str,
    doctor_ids: Optional[List[str]] = None,
    anomaly_threshold: float = 120.0
) -> str:
    """
    生成时延异常时间线图

    Args:
        latency_df: 操作日志 DataFrame，需包含:
            doctor_id, operation_type, operation_time, latency_minutes
        output_path: 输出图片路径
        doctor_ids: 要可视化的医生ID列表，默认显示前5个异常医生
        anomaly_threshold: 异常阈值（分钟），默认120分钟

    Returns:
        输出图片路径
    """
    try:
        import matplotlib.pyplot as plt
        import matplotlib
        matplotlib.use('Agg')
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
    except ImportError:
        logger.error("matplotlib 未安装")
        raise

    if latency_df.empty:
        logger.warning("无时延数据可绘制时间线")
        return output_path

    # 确保 operation_time 是日期时间类型
    df = latency_df.copy()
    df['operation_time'] = pd.to_datetime(df['operation_time'], errors='coerce')
    df = df.dropna(subset=['operation_time', 'latency_minutes'])

    if df.empty:
        logger.warning("无有效时延数据可绘制时间线")
        return output_path

    # 选择要可视化的医生
    if doctor_ids is None:
        # 计算每个医生的异常率，选择异常率最高的前5个
        anomaly_rates = df.groupby('doctor_id').apply(
            lambda x: (x['latency_minutes'] > anomaly_threshold).mean()
        ).sort_values(ascending=False)

        doctor_ids = anomaly_rates.head(5).index.tolist()

    if not doctor_ids:
        logger.warning("无医生数据可绘制时间线")
        return output_path

    # 创建图表
    n_doctors = len(doctor_ids)
    fig, axes = plt.subplots(n_doctors, 1, figsize=(14, 3 * n_doctors), sharex=True)

    if n_doctors == 1:
        axes = [axes]

    # 颜色映射
    normal_color = '#5B9BD5'
    anomaly_color = '#C00000'

    for idx, doctor_id in enumerate(doctor_ids):
        ax = axes[idx]
        doctor_df = df[df['doctor_id'] == doctor_id].sort_values('operation_time')

        if doctor_df.empty:
            ax.text(0.5, 0.5, f'医生 {doctor_id} 无数据', transform=ax.transAxes,
                   ha='center', va='center')
            continue

        # 绘制时延线
        times = doctor_df['operation_time']
        latencies = doctor_df['latency_minutes']

        # 区分正常和异常点
        normal_mask = latencies <= anomaly_threshold
        anomaly_mask = ~normal_mask

        # 绘制正常点
        ax.scatter(times[normal_mask], latencies[normal_mask],
                  c=normal_color, s=20, alpha=0.6, label='正常')

        # 绘制异常点
        if anomaly_mask.any():
            ax.scatter(times[anomaly_mask], latencies[anomaly_mask],
                      c=anomaly_color, s=40, alpha=0.8, marker='X', label='异常')

        # 绘制阈值线
        ax.axhline(y=anomaly_threshold, color='red', linestyle='--',
                  linewidth=1, alpha=0.5, label=f'阈值({anomaly_threshold}min)')

        # 绘制趋势线（移动平均）
        if len(doctor_df) >= 7:
            sorted_df = doctor_df.sort_values('operation_time')
            window_size = min(7, len(sorted_df) // 2)
            if window_size >= 2:
                rolling_mean = sorted_df.set_index('operation_time')['latency_minutes'].rolling(
                    window=window_size, min_periods=1
                ).mean()
                ax.plot(rolling_mean.index, rolling_mean.values,
                       color='orange', linewidth=2, alpha=0.7, label='移动平均')

        ax.set_ylabel('时延（分钟）', fontsize=10)
        ax.set_title(f'医生 {doctor_id} 时延异常时间线', fontsize=11, fontweight='bold')
        ax.legend(loc='upper right', fontsize=8)
        ax.grid(axis='y', alpha=0.3)

        # 计算该医生的统计
        anomaly_rate = (doctor_df['latency_minutes'] > anomaly_threshold).mean()
        avg_latency = doctor_df['latency_minutes'].mean()
        ax.text(0.02, 0.95, f'异常率: {anomaly_rate:.1%}, 平均: {avg_latency:.1f}min',
               transform=ax.transAxes, fontsize=9, verticalalignment='top',
               bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))

    axes[-1].set_xlabel('时间', fontsize=12)
    plt.suptitle('医生操作时延异常时间线分析', fontsize=14, fontweight='bold', y=1.02)
    plt.tight_layout()

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"时延异常时间线图已保存: {output_path}")
    return output_path


def plot_cluster_distribution(
    cluster_results: List[Dict[str, Any]],
    output_path: str
) -> str:
    """
    生成聚类分布饼图和柱状图

    Args:
        cluster_results: 聚类结果列表，每个元素包含 cluster_label
        output_path: 输出图片路径

    Returns:
        输出图片路径
    """
    try:
        import matplotlib.pyplot as plt
        import matplotlib
        matplotlib.use('Agg')
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
    except ImportError:
        logger.error("matplotlib 未安装")
        raise

    if not cluster_results:
        logger.warning("无聚类数据可绘制")
        return output_path

    # 统计各聚类数量
    from collections import Counter
    label_counts = Counter(r.get('cluster_label', 'unknown') for r in cluster_results)

    labels = [CLUSTER_LABEL_NAMES.get(k, k) for k in label_counts.keys()]
    counts = list(label_counts.values())

    # 创建图表
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 饼图
    colors = ['#70AD47', '#ED7D31', '#C00000', '#4472C4']
    wedges, texts, autotexts = axes[0].pie(
        counts, labels=labels, autopct='%1.1f%%',
        colors=colors[:len(labels)], startangle=90
    )
    axes[0].set_title('医生聚类分布', fontsize=12, fontweight='bold')

    # 柱状图
    bars = axes[1].bar(labels, counts, color=colors[:len(labels)])
    axes[1].set_xlabel('聚类类型', fontsize=11)
    axes[1].set_ylabel('医生数量', fontsize=11)
    axes[1].set_title('各聚类医生数量', fontsize=12, fontweight='bold')
    axes[1].grid(axis='y', alpha=0.3)

    # 添加数值标签
    for bar, count in zip(bars, counts):
        height = bar.get_height()
        axes[1].annotate(f'{count}',
                         xy=(bar.get_x() + bar.get_width() / 2, height),
                         xytext=(0, 3),
                         textcoords="offset points",
                         ha='center', va='bottom', fontsize=11)

    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"聚类分布图已保存: {output_path}")
    return output_path


def plot_quality_correlation(
    latency_df: pd.DataFrame,
    quality_df: pd.DataFrame,
    output_path: str
) -> str:
    """
    生成时延与质量指标相关性散点图

    Args:
        latency_df: 操作日志 DataFrame
        quality_df: 质量指标 DataFrame，需包含 doctor_id, infection_rate, complaint_rate
        output_path: 输出图片路径

    Returns:
        输出图片路径
    """
    try:
        import matplotlib.pyplot as plt
        import matplotlib
        matplotlib.use('Agg')
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
    except ImportError:
        logger.error("matplotlib 未安装")
        raise

    if latency_df.empty or quality_df.empty:
        logger.warning("无数据可绘制质量相关性图")
        return output_path

    # 计算每个医生的平均时延
    doctor_latency = latency_df.groupby('doctor_id').agg({
        'latency_minutes': 'mean'
    }).reset_index()
    doctor_latency.columns = ['doctor_id', 'avg_latency']

    # 合并数据
    merged = pd.merge(doctor_latency, quality_df, on='doctor_id', how='inner')

    if merged.empty:
        logger.warning("无匹配数据可绘制质量相关性图")
        return output_path

    # 创建图表
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 时延 vs 感染率
    axes[0].scatter(merged['avg_latency'], merged['infection_rate'],
                   c='#C00000', s=60, alpha=0.6)
    axes[0].set_xlabel('平均时延（分钟）', fontsize=11)
    axes[0].set_ylabel('感染率', fontsize=11)
    axes[0].set_title('时延 vs 感染率', fontsize=12, fontweight='bold')
    axes[0].grid(alpha=0.3)

    # 添加趋势线
    if len(merged) >= 2:
        z = np.polyfit(merged['avg_latency'], merged['infection_rate'], 1)
        p = np.poly1d(z)
        x_line = np.linspace(merged['avg_latency'].min(), merged['avg_latency'].max(), 100)
        axes[0].plot(x_line, p(x_line), "r--", alpha=0.8, label='趋势线')
        axes[0].legend()

    # 时延 vs 投诉率
    axes[1].scatter(merged['avg_latency'], merged['complaint_rate'],
                   c='#4472C4', s=60, alpha=0.6)
    axes[1].set_xlabel('平均时延（分钟）', fontsize=11)
    axes[1].set_ylabel('投诉率', fontsize=11)
    axes[1].set_title('时延 vs 投诉率', fontsize=12, fontweight='bold')
    axes[1].grid(alpha=0.3)

    # 添加趋势线
    if len(merged) >= 2:
        z = np.polyfit(merged['avg_latency'], merged['complaint_rate'], 1)
        p = np.poly1d(z)
        x_line = np.linspace(merged['avg_latency'].min(), merged['avg_latency'].max(), 100)
        axes[1].plot(x_line, p(x_line), "b--", alpha=0.8, label='趋势线')
        axes[1].legend()

    plt.suptitle('医生时延与质量指标相关性分析', fontsize=14, fontweight='bold', y=1.02)
    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"质量相关性图已保存: {output_path}")
    return output_path


def generate_all_visualizations(
    latency_df: pd.DataFrame,
    output_dir: str,
    cluster_results: Optional[List[Dict[str, Any]]] = None,
    quality_df: Optional[pd.DataFrame] = None,
    doctor_latency_stats: Optional[Dict[str, Dict[str, Any]]] = None
) -> Dict[str, str]:
    """
    生成所有可视化图表

    Args:
        latency_df: 操作日志 DataFrame
        output_dir: 输出目录
        cluster_results: 聚类结果列表（可选）
        quality_df: 质量指标 DataFrame（可选）
        doctor_latency_stats: 医生时延统计数据字典（可选）

    Returns:
        输出文件路径字典
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results = {}

    # 1. 全体医生箱线图
    if not latency_df.empty:
        try:
            boxplot_path = str(output_dir / 'latency_boxplot.png')
            results['boxplot'] = plot_latency_boxplot(latency_df, boxplot_path)
        except Exception as e:
            logger.error(f"生成箱线图失败: {e}")

    # 2. 科室热力图
    if not latency_df.empty:
        try:
            # 计算科室平均时延
            dept_latency = {}
            for dept in latency_df['department'].unique():
                dept_df = latency_df[latency_df['department'] == dept]
                row = {}
                for op_type in ['order_create', 'progress_note', 'consult_response', 'discharge_summary']:
                    op_df = dept_df[dept_df['operation_type'] == op_type]
                    if len(op_df) > 0:
                        row[f'{op_type}_mean'] = op_df['latency_minutes'].mean()
                if row:
                    dept_latency[dept] = row

            if dept_latency:
                heatmap_path = str(output_dir / 'department_heatmap.png')
                results['heatmap'] = plot_department_heatmap(dept_latency, heatmap_path)
        except Exception as e:
            logger.error(f"生成热力图失败: {e}")

    # 3. 异常时间线
    if not latency_df.empty:
        try:
            timeline_path = str(output_dir / 'anomaly_timeline.png')
            results['timeline'] = plot_anomaly_timeline(latency_df, timeline_path)
        except Exception as e:
            logger.error(f"生成时间线失败: {e}")

    # 4. 聚类分布图
    if cluster_results:
        try:
            cluster_path = str(output_dir / 'cluster_distribution.png')
            results['cluster'] = plot_cluster_distribution(cluster_results, cluster_path)
        except Exception as e:
            logger.error(f"生成聚类图失败: {e}")

    # 5. 质量相关性图
    if quality_df is not None and not latency_df.empty:
        try:
            quality_path = str(output_dir / 'quality_correlation.png')
            results['quality'] = plot_quality_correlation(latency_df, quality_df, quality_path)
        except Exception as e:
            logger.error(f"生成质量相关性图失败: {e}")

    # 6. 单个医生时延柱状图
    if doctor_latency_stats:
        for doctor_id, stats in doctor_latency_stats.items():
            try:
                doctor_chart_path = str(output_dir / f'doctor_{doctor_id}_latency.png')
                results[f'doctor_{doctor_id}'] = plot_doctor_latency(doctor_id, stats, doctor_chart_path)
            except Exception as e:
                logger.error(f"生成医生 {doctor_id} 图表失败: {e}")

    logger.info(f"可视化图表生成完成，共 {len(results)} 个文件")
    return results