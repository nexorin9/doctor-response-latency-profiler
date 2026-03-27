"""
医生操作响应延迟画像系统 - 分析引擎主类
整合所有分析模块，提供统一的分析入口
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from datetime import datetime

import pandas as pd

from .data_loader import (
    load_operations,
    load_doctor_info,
    filter_operations_by_doctor,
    filter_operations_by_date_range,
    get_doctor_ids,
    DataValidationError,
    sample_operations,
    get_data_stats,
    LARGE_DATASET_THRESHOLD,
    MAX_SAMPLE_SIZE,
)
from .latency_engine import (
    calculate_overall_doctor_latency,
    calculate_department_latency,
    calculate_global_latency,
    get_latency_summary_table,
)
from .anomaly_detector import (
    detect_doctor_anomaly,
    detect_batch_anomalies,
    get_high_risk_doctors,
    summarize_anomaly_detection,
)
from .clustering import cluster_analysis, extract_features, normalize_features
from .quality_correlator import (
    load_quality_data,
    correlate_latency_quality,
    identify_risk_doctors,
    generate_correlation_report,
)
from .report_generator import (
    generate_doctor_report,
    generate_department_report,
    generate_summary_report,
    save_report,
    ReportConfig,
)
from .visualizer import generate_all_visualizations

logger = logging.getLogger(__name__)


class ProfilerConfig:
    """分析引擎配置类"""

    def __init__(
        self,
        operations_csv: Optional[str] = None,
        doctor_info_csv: Optional[str] = None,
        quality_csv: Optional[str] = None,
        zscore_threshold: float = 2.0,
        iqr_k: float = 1.5,
        n_clusters: int = 4,
        report_config: Optional[ReportConfig] = None,
        output_dir: str = 'reports',
        auto_sample: bool = True,
        max_sample_size: int = MAX_SAMPLE_SIZE,
        large_dataset_threshold: int = LARGE_DATASET_THRESHOLD,
    ):
        self.operations_csv = operations_csv
        self.doctor_info_csv = doctor_info_csv
        self.quality_csv = quality_csv
        self.zscore_threshold = zscore_threshold
        self.iqr_k = iqr_k
        self.n_clusters = n_clusters
        self.report_config = report_config or ReportConfig()
        self.output_dir = output_dir
        self.auto_sample = auto_sample
        self.max_sample_size = max_sample_size
        self.large_dataset_threshold = large_dataset_threshold


class DoctorLatencyProfiler:
    """
    医生操作响应延迟画像分析引擎主类

    提供统一的分析入口，整合数据加载、时延计算、异常检测、
    聚类分析、质量关联和报告生成全流程。

    Example:
        >>> profiler = DoctorLatencyProfiler(
        ...     operations_csv='data/his_operations.csv',
        ...     doctor_info_csv='data/doctor_info.csv',
        ...     quality_csv='data/quality_indicators.csv'
        ... )
        >>> profiler.load_data()
        >>> results = profiler.run_full_analysis()
        >>> profiler.save_results(results, 'output/')
    """

    def __init__(self, config: Optional[ProfilerConfig] = None, **kwargs):
        """
        初始化分析引擎

        Args:
            config: ProfilerConfig 配置对象
            **kwargs: ProfilerConfig 的关键字参数（用于直接传参构造配置）
        """
        if config is None:
            config = ProfilerConfig(**kwargs)

        self.config = config
        self.operations_df: Optional[pd.DataFrame] = None
        self.doctor_info_df: Optional[pd.DataFrame] = None
        self.quality_df: Optional[pd.DataFrame] = None
        self.latency_summary: Optional[pd.DataFrame] = None
        self._results_cache: Dict[str, Any] = {}

        logger.info("DoctorLatencyProfiler 初始化完成")

    def load_data(
        self,
        operations_csv: Optional[str] = None,
        doctor_info_csv: Optional[str] = None,
        quality_csv: Optional[str] = None,
    ) -> 'DoctorLatencyProfiler':
        """
        加载数据文件

        Args:
            operations_csv: 操作日志 CSV 路径（覆盖 config 中的设置）
            doctor_info_csv: 医生信息 CSV 路径
            quality_csv: 质量指标 CSV 路径

        Returns:
            self（支持链式调用）
        """
        ops_path = operations_csv or self.config.operations_csv
        doc_path = doctor_info_csv or self.config.doctor_info_csv
        qual_path = quality_csv or self.config.quality_csv

        if ops_path:
            self.operations_df = load_operations(ops_path)
            original_size = len(self.operations_df)

            # 自动采样：如果启用且数据量超过阈值
            if self.config.auto_sample and original_size > self.config.large_dataset_threshold:
                logger.info(f"数据量 ({original_size}) 超过阈值 ({self.config.large_dataset_threshold})，启用自动采样")
                self.operations_df = sample_operations(
                    self.operations_df,
                    max_records=self.config.max_sample_size,
                    threshold=0,  # 已经检查过了
                )
                logger.info(f"自动采样完成: {original_size} -> {len(self.operations_df)} 条记录")

                # 如果采样后数据仍然太大，记录警告
                if len(self.operations_df) > self.config.max_sample_size:
                    logger.warning(f"采样后仍有 {len(self.operations_df)} 条记录，可能需要更大采样比例")
            else:
                logger.info(f"操作日志加载完成: {len(self.operations_df)} 条记录")

            # 记录数据统计信息
            data_stats = get_data_stats(self.operations_df)
            logger.info(f"数据统计: {data_stats['n_doctors']} 名医生, "
                       f"{data_stats['n_departments']} 个科室")

        if doc_path:
            self.doctor_info_df = load_doctor_info(doc_path)
            logger.info(f"医生信息加载完成: {len(self.doctor_info_df)} 名医生")

        if qual_path:
            self.quality_df = load_quality_data(qual_path)
            logger.info(f"质量指标加载完成: {len(self.quality_df)} 条记录")

        return self

    def compute_latencies(
        self,
        doctor_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        计算时延指标

        Args:
            doctor_ids: 指定医生 ID 列表，None 表示全量医生

        Returns:
            包含各医生时延统计的字典

        Raises:
            ValueError: 当数据未加载或指定的医生ID不存在时
        """
        if self.operations_df is None:
            raise ValueError("数据未加载，请先调用 load_data()")

        if doctor_ids is None:
            doctor_ids = get_doctor_ids(self.operations_df)
        else:
            # 检查医生ID是否存在
            available_doctor_ids = set(get_doctor_ids(self.operations_df))
            requested_doctor_ids = set(doctor_ids)
            not_found_ids = requested_doctor_ids - available_doctor_ids

            if not_found_ids:
                logger.warning(f"以下医生ID在数据中不存在: {sorted(not_found_ids)}")
                # 过滤掉不存在的医生ID，只处理存在的
                doctor_ids = [did for did in doctor_ids if did in available_doctor_ids]
                if not doctor_ids:
                    raise ValueError(f"所有请求的医生ID均不存在于数据中: {sorted(not_found_ids)}")

        latency_results = {}

        for doctor_id in doctor_ids:
            doctor_latency = calculate_overall_doctor_latency(
                self.operations_df,
                doctor_id,
                include_breakdown=True
            )
            if doctor_latency:
                latency_results[doctor_id] = doctor_latency

        # 计算科室和全院汇总
        global_latency = calculate_global_latency(self.operations_df)
        self.latency_summary = get_latency_summary_table(self.operations_df)

        self._results_cache['latency'] = latency_results
        self._results_cache['global_latency'] = global_latency

        logger.info(f"时延计算完成: {len(latency_results)} 名医生")

        return {
            'by_doctor': latency_results,
            'global': global_latency,
            'summary_table': self.latency_summary
        }

    def detect_anomalies(
        self,
        doctor_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        检测时延异常

        Args:
            doctor_ids: 指定医生 ID 列表，None 表示全量医生

        Returns:
            包含异常检测结果的字典

        Raises:
            ValueError: 当数据未加载或指定的医生ID不存在时
        """
        if self.operations_df is None:
            raise ValueError("数据未加载，请先调用 load_data()")

        if doctor_ids is None:
            doctor_ids = get_doctor_ids(self.operations_df)
        else:
            # 检查医生ID是否存在
            available_doctor_ids = set(get_doctor_ids(self.operations_df))
            requested_doctor_ids = set(doctor_ids)
            not_found_ids = requested_doctor_ids - available_doctor_ids

            if not_found_ids:
                logger.warning(f"以下医生ID在数据中不存在: {sorted(not_found_ids)}")
                # 过滤掉不存在的医生ID
                doctor_ids = [did for did in doctor_ids if did in available_doctor_ids]
                if not doctor_ids:
                    raise ValueError(f"所有请求的医生ID均不存在于数据中: {sorted(not_found_ids)}")

        anomaly_results = detect_batch_anomalies(
            self.operations_df,
            doctor_ids=doctor_ids,
            zscore_threshold=self.config.zscore_threshold,
            iqr_k=self.config.iqr_k
        )

        # 转换为可序列化格式
        anomaly_dict = {
            r.doctor_id: r.to_dict() for r in anomaly_results
        }

        # 高风险医生
        high_risk = get_high_risk_doctors(anomaly_results)

        # 汇总报告
        summary = summarize_anomaly_detection(anomaly_results)

        self._results_cache['anomalies'] = anomaly_dict
        self._results_cache['anomaly_summary'] = summary

        logger.info(f"异常检测完成: {len(anomaly_results)} 名医生, {len(high_risk)} 名高风险")

        return {
            'by_doctor': anomaly_dict,
            'high_risk': [r.to_dict() for r in high_risk],
            'summary': summary
        }

    def cluster_doctors(
        self,
        n_clusters: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        对医生进行聚类分析

        Args:
            n_clusters: 聚类数量，None 使用 config 中的默认值

        Returns:
            包含聚类结果的字典

        Raises:
            ValueError: 当数据未加载时
        """
        if self.operations_df is None:
            raise ValueError("数据未加载，请先调用 load_data()")

        if self.latency_summary is None:
            # 确保有时延数据
            self.compute_latencies()

        n = n_clusters or self.config.n_clusters

        cluster_result = cluster_analysis(self.operations_df, n_clusters=n)

        # 整理结果
        cluster_dict = {}
        for r in cluster_result['results']:
            cluster_dict[r.doctor_id] = r.to_dict()

        self._results_cache['clustering'] = cluster_dict

        logger.info(f"聚类分析完成: {cluster_result['n_clusters']} 个聚类")

        return {
            'by_doctor': cluster_dict,
            'n_clusters': cluster_result['n_clusters'],
            'cluster_labels': cluster_result['cluster_labels'],
            'cluster_counts': cluster_result['cluster_counts'],
            'centroids': cluster_result['centroids'],
            'feature_names': cluster_result['feature_names'],
        }

    def correlate_quality(
        self,
        quality_csv: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        质量指标关联分析

        Args:
            quality_csv: 质量指标 CSV 路径，None 使用已加载数据

        Returns:
            包含关联分析结果的字典
        """
        if self.operations_df is None:
            raise ValueError("数据未加载，请先调用 load_data()")

        if self.latency_summary is None:
            self.compute_latencies()

        if quality_csv:
            self.quality_df = load_quality_data(quality_csv)

        if self.quality_df is None:
            logger.warning("质量指标数据未提供，跳过关联分析")
            return {}

        # 计算相关性
        correlation_result = correlate_latency_quality(
            self.latency_summary,
            self.quality_df
        )

        # 识别风险医生
        risk_doctors = identify_risk_doctors(
            self.latency_summary,
            self.quality_df
        )

        # 完整报告
        full_report = generate_correlation_report(
            self.latency_summary,
            self.quality_df
        )

        self._results_cache['quality_correlation'] = correlation_result
        self._results_cache['risk_doctors'] = risk_doctors

        logger.info(f"质量关联分析完成: {len(risk_doctors)} 名风险医生")

        return {
            'correlation': correlation_result,
            'risk_doctors': risk_doctors,
            'report': full_report
        }

    def generate_report(
        self,
        doctor_ids: Optional[List[str]] = None,
        report_type: str = 'doctor',
        dept_id: Optional[str] = None,
        output_format: str = 'markdown',
    ) -> Dict[str, Any]:
        """
        生成分析报告

        Args:
            doctor_ids: 医生 ID 列表（用于医生报告或全院报告）
            report_type: 报告类型 ('doctor' | 'department' | 'summary')
            dept_id: 科室 ID（用于科室报告）
            output_format: 输出格式 ('markdown' | 'json' | 'txt')

        Returns:
            包含报告内容的字典
        """
        latency_data = self._results_cache.get('latency', {})
        anomaly_data = self._results_cache.get('anomalies', {})
        cluster_data = self._results_cache.get('clustering', {})
        risk_data = self._results_cache.get('risk_doctors', [])

        reports = {}

        if report_type == 'doctor':
            if doctor_ids is None:
                doctor_ids = list(latency_data.keys())

            for doctor_id in doctor_ids:
                if doctor_id not in latency_data:
                    continue

                latency_stats = latency_data[doctor_id]
                anomaly = anomaly_data.get(doctor_id, {})
                cluster = cluster_data.get(doctor_id, {})

                # 构建质量关联数据
                quality_corr = None
                for risk in risk_data:
                    if risk.get('doctor_id') == doctor_id:
                        quality_corr = {
                            'risk_level': risk.get('risk_level'),
                            'risk_score': risk.get('risk_score')
                        }
                        break

                report = generate_doctor_report(
                    doctor_id=doctor_id,
                    latency_stats=latency_stats,
                    anomaly_score=anomaly.get('anomaly_score', 0),
                    anomaly_type=anomaly.get('anomaly_type', 'normal'),
                    cluster_label=cluster.get('cluster_label'),
                    quality_correlation=quality_corr,
                    config=self.config.report_config
                )

                reports[doctor_id] = report

        elif report_type == 'department':
            if dept_id is None:
                return {'error': 'dept_id is required for department report'}

            # 获取科室医生列表
            if self.operations_df is None:
                return {'error': 'data not loaded'}

            dept_df = self.operations_df[self.operations_df['department'] == dept_id]
            dept_doctor_ids = dept_df['doctor_id'].unique().tolist()

            doctor_list = []
            for doctor_id in dept_doctor_ids:
                if doctor_id in latency_data:
                    doctor_list.append({
                        'doctor_id': doctor_id,
                        **latency_data[doctor_id],
                        'anomaly_score': anomaly_data.get(doctor_id, {}).get('anomaly_score', 0),
                        'anomaly_type': anomaly_data.get(doctor_id, {}).get('anomaly_type', 'normal'),
                    })

            dept_latency = calculate_department_latency(self.operations_df, dept_id)

            report = generate_department_report(
                dept_id=dept_id,
                doctor_list=doctor_list,
                dept_stats=dept_latency,
                config=self.config.report_config
            )

            reports[dept_id] = report

        elif report_type == 'summary':
            all_doctors_list = []
            for doctor_id, latency_stats in latency_data.items():
                all_doctors_list.append({
                    'doctor_id': doctor_id,
                    **latency_stats,
                    'anomaly_score': anomaly_data.get(doctor_id, {}).get('anomaly_score', 0),
                    'anomaly_type': anomaly_data.get(doctor_id, {}).get('anomaly_type', 'normal'),
                })

            global_latency = self._results_cache.get('global_latency', {})

            report = generate_summary_report(
                all_doctors=all_doctors_list,
                overall_stats=global_latency,
                config=self.config.report_config
            )

            reports['summary'] = report

        logger.info(f"报告生成完成: {len(reports)} 份")

        return reports

    def run_full_analysis(
        self,
        doctor_ids: Optional[List[str]] = None,
        output_dir: Optional[str] = None,
        include_reports: bool = True,
        visualize: bool = False,
    ) -> Dict[str, Any]:
        """
        运行完整分析流程

        依次执行：数据加载 → 时延计算 → 异常检测 → 聚类分析 → 质量关联 → 报告生成 → 可视化

        Args:
            doctor_ids: 指定分析的医生 ID 列表，None 表示全量
            output_dir: 输出目录，默认使用 config 中的设置
            include_reports: 是否生成文字报告
            visualize: 是否生成可视化图表

        Returns:
            包含完整分析结果的字典
        """
        output_dir = output_dir or self.config.output_dir
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        logger.info("=" * 50)
        logger.info("开始完整分析流程")
        logger.info("=" * 50)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # 1. 时延计算
        logger.info("[1/6] 计算时延指标...")
        latency_results = self.compute_latencies(doctor_ids=doctor_ids)

        # 2. 异常检测
        logger.info("[2/6] 检测时延异常...")
        anomaly_results = self.detect_anomalies(doctor_ids=doctor_ids)

        # 3. 聚类分析
        logger.info("[3/6] 进行聚类分析...")
        cluster_results = self.cluster_doctors()

        # 4. 质量关联
        logger.info("[4/6] 质量指标关联分析...")
        quality_results = {}
        if self.quality_df is not None:
            quality_results = self.correlate_quality()
        else:
            logger.info("质量指标数据未提供，跳过质量关联分析")

        # 5. 报告生成
        report_results = {}
        if include_reports:
            logger.info("[5/6] 生成分析报告...")

            # 医生报告
            if doctor_ids is None:
                doctor_ids = list(latency_results['by_doctor'].keys())

            report_results['doctor'] = self.generate_report(
                doctor_ids=doctor_ids,
                report_type='doctor'
            )

            # 科室报告
            report_results['department'] = self.generate_report(
                report_type='department',
                dept_id=self.operations_df['department'].unique()[0]
            ) if self.operations_df is not None else {}

            # 全院报告
            report_results['summary'] = self.generate_report(
                report_type='summary'
            )

        # 6. 保存结果
        logger.info("[6/6] 保存分析结果...")

        # 7. 生成可视化图表
        visualization_results = {}
        if visualize:
            logger.info("[7/7] 生成可视化图表...")
            try:
                viz_output_dir = str(output_path / 'visualizations')
                visualization_results = generate_all_visualizations(
                    latency_df=self.operations_df,
                    output_dir=viz_output_dir,
                    cluster_results=[r for r in cluster_results.get('by_doctor', {}).values()],
                    quality_df=self.quality_df,
                    doctor_latency_stats=latency_results.get('by_doctor', {})
                )
                logger.info(f"可视化图表已保存至: {viz_output_dir}")
            except Exception as e:
                logger.error(f"生成可视化图表失败: {e}")

        results = {
            'timestamp': timestamp,
            'latency': latency_results,
            'anomaly': anomaly_results,
            'clustering': cluster_results,
            'quality': quality_results,
            'reports': report_results,
            'visualizations': visualization_results,
        }

        self._results_cache['full_analysis'] = results

        # 保存 JSON 格式结果
        self.save_results(results, output_dir)

        logger.info("=" * 50)
        logger.info(f"完整分析流程结束，结果已保存至: {output_dir}")
        logger.info("=" * 50)

        return results

    def save_results(
        self,
        results: Dict[str, Any],
        output_dir: str,
    ) -> None:
        """
        将分析结果保存为 JSON 和 CSV 格式

        Args:
            results: 分析结果字典
            output_dir: 输出目录
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # 保存完整结果（JSON）
        full_json_path = output_path / 'full_analysis_result.json'
        with open(full_json_path, 'w', encoding='utf-8') as f:
            # 过滤不可序列化的对象
            serializable_results = self._make_serializable(results)
            json.dump(serializable_results, f, ensure_ascii=False, indent=2)
        logger.info(f"完整分析结果已保存至: {full_json_path}")

        # 保存时延汇总表（CSV）
        if 'latency' in results and 'summary_table' in results['latency']:
            summary_df = results['latency']['summary_table']
            if summary_df is not None and isinstance(summary_df, pd.DataFrame):
                latency_csv_path = output_path / 'latency_summary.csv'
                summary_df.to_csv(latency_csv_path, index=False, encoding='utf-8')
                logger.info(f"时延汇总表已保存至: {latency_csv_path}")

        # 保存异常检测结果（CSV）
        if 'anomaly' in results and 'by_doctor' in results['anomaly']:
            anomaly_records = []
            for doctor_id, anomaly in results['anomaly']['by_doctor'].items():
                record = {
                    'doctor_id': doctor_id,
                    'anomaly_score': anomaly.get('anomaly_score', 0),
                    'anomaly_type': anomaly.get('anomaly_type', 'normal'),
                }
                if 'details' in anomaly:
                    details = anomaly['details']
                    record.update({
                        'total_operations': details.get('total_operations', 0),
                        'mean_latency': details.get('overall_stats', {}).get('mean', 0),
                        'anomaly_rate': details.get('overall_stats', {}).get('anomaly_rate', 0),
                    })
                anomaly_records.append(record)

            if anomaly_records:
                anomaly_df = pd.DataFrame(anomaly_records)
                anomaly_csv_path = output_path / 'anomaly_results.csv'
                anomaly_df.to_csv(anomaly_csv_path, index=False, encoding='utf-8')
                logger.info(f"异常检测结果已保存至: {anomaly_csv_path}")

        # 保存聚类结果（CSV）
        if 'clustering' in results and 'by_doctor' in results['clustering']:
            cluster_records = []
            for doctor_id, cluster in results['clustering']['by_doctor'].items():
                record = {
                    'doctor_id': doctor_id,
                    'cluster_id': cluster.get('cluster_id', -1),
                    'cluster_label': cluster.get('cluster_label', 'unknown'),
                }
                cluster_records.append(record)

            if cluster_records:
                cluster_df = pd.DataFrame(cluster_records)
                cluster_csv_path = output_path / 'clustering_results.csv'
                cluster_df.to_csv(cluster_csv_path, index=False, encoding='utf-8')
                logger.info(f"聚类结果已保存至: {cluster_csv_path}")

        # 保存报告（Markdown）
        if 'reports' in results:
            reports_dir = output_path / 'reports'
            reports_dir.mkdir(parents=True, exist_ok=True)

            # 保存医生报告
            if 'doctor' in results['reports']:
                doctor_reports_dir = reports_dir / 'doctors'
                doctor_reports_dir.mkdir(parents=True, exist_ok=True)
                for doctor_id, report in results['reports']['doctor'].items():
                    report_path = doctor_reports_dir / f'{doctor_id}_report.md'
                    save_report(report, str(report_path), format='markdown')

            # 保存科室报告
            if 'department' in results['reports']:
                for dept_id, report in results['reports']['department'].items():
                    report_path = reports_dir / f'department_{dept_id}_report.md'
                    save_report(report, str(report_path), format='markdown')

            # 保存全院报告
            if 'summary' in results['reports']:
                summary_path = reports_dir / 'hospital_summary_report.md'
                save_report(results['reports']['summary'], str(summary_path), format='markdown')

            logger.info(f"报告已保存至: {reports_dir}")

    def _make_serializable(self, obj: Any) -> Any:
        """
        将对象转换为可 JSON 序列化的格式

        Args:
            obj: 任意对象

        Returns:
            可序列化的对象
        """
        if isinstance(obj, pd.DataFrame):
            return obj.to_dict(orient='records')
        elif isinstance(obj, pd.Series):
            return obj.to_dict()
        elif isinstance(obj, dict):
            return {k: self._make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._make_serializable(item) for item in obj]
        elif isinstance(obj, (int, float, str, bool, type(None))):
            return obj
        elif hasattr(obj, 'to_dict'):
            return obj.to_dict()
        else:
            return str(obj)

    def batch_analyze(
        self,
        doctor_ids: List[str],
    ) -> Dict[str, Any]:
        """
        批量分析多个医生

        Args:
            doctor_ids: 医生 ID 列表

        Returns:
            批量分析结果（结构化格式，适合系统集成）
        """
        # 计算所有医生的时延
        latency_results = self.compute_latencies(doctor_ids=doctor_ids)

        # 检测所有医生的异常
        anomaly_results = self.detect_anomalies(doctor_ids=doctor_ids)

        # 构建结构化批量输出
        batch_output = {
            'batch_id': f'batch_{datetime.now().strftime("%Y%m%d_%H%M%S")}',
            'timestamp': datetime.now().isoformat(),
            'total_doctors': len(doctor_ids),
            'latency': latency_results,
            'anomaly': anomaly_results,
        }

        return batch_output

    def batch_analyze_summary(
        self,
        doctor_ids: List[str],
    ) -> List[Dict[str, Any]]:
        """
        批量分析并返回汇总数据（适合CLI表格显示）

        Args:
            doctor_ids: 医生 ID 列表

        Returns:
            汇总数据列表，每项包含 doctor_id, total_ops, mean_latency, anomaly_score, anomaly_type
        """
        if self.operations_df is None:
            raise ValueError("数据未加载，请先调用 load_data()")

        latency_results = self.compute_latencies(doctor_ids=doctor_ids)
        anomaly_results = self.detect_anomalies(doctor_ids=doctor_ids)

        summary = []
        for doctor_id in doctor_ids:
            latency = latency_results.get('by_doctor', {}).get(doctor_id, {})
            anomaly = anomaly_results.get('by_doctor', {}).get(doctor_id, {})

            summary.append({
                'doctor_id': doctor_id,
                'total_operations': latency.get('total_operations', 0),
                'mean_latency': latency.get('overall', {}).get('mean', 0),
                'anomaly_score': anomaly.get('anomaly_score', 0),
                'anomaly_type': anomaly.get('anomaly_type', 'unknown')
            })

        return summary

    def analyze_department(
        self,
        dept_id: str,
    ) -> Dict[str, Any]:
        """
        分析整个科室

        Args:
            dept_id: 科室 ID

        Returns:
            科室分析结果
        """
        if self.operations_df is None:
            raise ValueError("数据未加载，请先调用 load_data()")

        dept_df = self.operations_df[self.operations_df['department'] == dept_id]
        doctor_ids = dept_df['doctor_id'].unique().tolist()

        logger.info(f"开始分析科室 {dept_id}: {len(doctor_ids)} 名医生")

        results = {
            'department': dept_id,
            'doctor_count': len(doctor_ids),
            'latency': self.compute_latencies(doctor_ids=doctor_ids),
            'anomaly': self.detect_anomalies(doctor_ids=doctor_ids),
        }

        return results
