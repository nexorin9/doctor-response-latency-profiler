"""
医生操作响应延迟画像系统 - CLI 入口脚本
提供命令行界面调用分析引擎

Usage:
    python -m src.main --operations data/his_operations.csv --doctor-info data/doctor_info.csv
    python -m src.main --operations data/his_operations.csv --doctor-id D001 --report-type doctor
    python -m src.main --operations data/his_operations.csv --all --output-dir reports/
    python -m src.main --config config.yaml  # 使用配置文件
"""

import argparse
import logging
import sys
from pathlib import Path

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        description='医生操作响应延迟画像系统 - CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m src.main --operations data/his_operations.csv --doctor-id D001
  python -m src.main --operations data/his_operations.csv --dept-id DEPT01 --report-type department
  python -m src.main --operations data/his_operations.csv --all --output-dir reports/
        """
    )

    # 数据文件参数
    data_group = parser.add_argument_group('数据文件')
    data_group.add_argument(
        '--operations', '-ops',
        type=str,
        default='data/his_operations.csv',
        help='HIS操作日志CSV文件路径 (默认: data/his_operations.csv)'
    )
    data_group.add_argument(
        '--doctor-info', '-di',
        type=str,
        default='data/doctor_info.csv',
        help='医生信息CSV文件路径 (默认: data/doctor_info.csv)'
    )
    data_group.add_argument(
        '--quality', '-q',
        type=str,
        default='data/quality_indicators.csv',
        help='医疗质量指标CSV文件路径 (默认: data/quality_indicators.csv)'
    )

    # 分析目标参数
    target_group = parser.add_argument_group('分析目标')
    target_group.add_argument(
        '--doctor-id', '-d',
        type=str,
        help='指定医生ID进行分析'
    )
    target_group.add_argument(
        '--dept-id',
        type=str,
        help='指定科室ID进行分析'
    )
    target_group.add_argument(
        '--all', '-a',
        action='store_true',
        help='分析所有医生（默认行为）'
    )
    target_group.add_argument(
        '--start-date',
        type=str,
        help='分析开始日期（格式：YYYY-MM-DD）'
    )
    target_group.add_argument(
        '--end-date',
        type=str,
        help='分析结束日期（格式：YYYY-MM-DD）'
    )

    # 分析选项
    analysis_group = parser.add_argument_group('分析选项')
    analysis_group.add_argument(
        '--zscore-threshold', '-z',
        type=float,
        default=2.0,
        help='Z-score异常检测阈值 (默认: 2.0)'
    )
    analysis_group.add_argument(
        '--iqr-k', '-k',
        type=float,
        default=1.5,
        help='IQR异常检测k值 (默认: 1.5)'
    )
    analysis_group.add_argument(
        '--n-clusters', '-n',
        type=int,
        default=4,
        help='聚类数量 (默认: 4)'
    )

    # 报告参数
    report_group = parser.add_argument_group('报告选项')
    report_group.add_argument(
        '--report-type', '-r',
        type=str,
        choices=['doctor', 'department', 'summary', 'all'],
        default='all',
        help='报告类型 (默认: all)'
    )
    report_group.add_argument(
        '--output', '-o',
        type=str,
        default='reports',
        help='输出目录 (默认: reports)'
    )
    report_group.add_argument(
        '--format', '-f',
        type=str,
        choices=['markdown', 'json', 'txt'],
        default='markdown',
        help='报告输出格式 (默认: markdown)'
    )
    report_group.add_argument(
        '--no-report',
        action='store_true',
        help='不生成文字报告（仅保存结构化数据）'
    )
    report_group.add_argument(
        '--report-only',
        action='store_true',
        help='仅生成报告，不保存结构化数据'
    )
    report_group.add_argument(
        '--visualize',
        action='store_true',
        help='生成可视化图表'
    )

    # 批量分析选项
    parser.add_argument(
        '--batch',
        action='store_true',
        help='批量分析模式（输出结构化JSON）'
    )
    parser.add_argument(
        '--batch-file',
        type=str,
        help='批量分析医生ID列表文件路径'
    )

    # LLM 配置
    llm_group = parser.add_argument_group('LLM配置')
    llm_group.add_argument(
        '--llm-provider',
        type=str,
        choices=['openai', 'anthropic'],
        default='openai',
        help='LLM服务提供者 (默认: openai)'
    )
    llm_group.add_argument(
        '--llm-model',
        type=str,
        default='gpt-4o-mini',
        help='LLM模型名称 (默认: gpt-4o-mini)'
    )
    llm_group.add_argument(
        '--llm-temperature',
        type=float,
        default=0.3,
        help='LLM温度参数 (默认: 0.3)'
    )

    # 其他选项
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='显示详细日志'
    )
    parser.add_argument(
        '--config', '-c',
        type=str,
        help='配置文件路径（YAML格式），将覆盖命令行参数'
    )

    return parser


def main():
    """CLI 主入口"""
    parser = build_parser()
    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 检查数据文件
    ops_path = Path(args.operations)
    if not ops_path.exists():
        logger.error(f"操作日志文件不存在: {args.operations}")
        logger.error("请使用 --operations 指定正确的文件路径，或确保 data/his_operations.csv 存在")
        sys.exit(1)

    # 延迟导入避免循环依赖
    from .profiler import DoctorLatencyProfiler, ProfilerConfig
    from .report_generator import ReportConfig as RGReportConfig

    # 如果指定了配置文件，则从配置文件加载参数
    if args.config:
        from .config import load_config, config_to_profiler_config, print_config, validate_config

        try:
            settings = load_config(args.config)
            warnings = validate_config(settings)
            for warning in warnings:
                logger.warning(f"配置警告: {warning}")

            if args.verbose:
                print_config(settings)

            # 将配置转换为 ProfilerConfig
            config_dict = config_to_profiler_config(settings)
            config = ProfilerConfig(**config_dict)

            # 如果命令行也指定了参数，命令行参数优先
            # （这里可以进一步处理参数合并逻辑）
        except FileNotFoundError as e:
            logger.error(f"配置文件未找到: {e}")
            sys.exit(1)
        except Exception as e:
            logger.error(f"配置文件加载失败: {e}")
            sys.exit(1)
    else:
        # 构建配置（使用命令行参数）
        report_config = RGReportConfig(
            model=args.llm_model,
            temperature=args.llm_temperature,
            provider=args.llm_provider
        )

        config = ProfilerConfig(
            operations_csv=args.operations,
            doctor_info_csv=args.doctor_info,
            quality_csv=args.quality,
            zscore_threshold=args.zscore_threshold,
            iqr_k=args.iqr_k,
            n_clusters=args.n_clusters,
            report_config=report_config,
            output_dir=args.output,
        )

    # 初始化分析引擎
    logger.info("初始化分析引擎...")
    profiler = DoctorLatencyProfiler(config=config)

    # 加载数据
    logger.info(f"加载数据: {args.operations}")
    try:
        profiler.load_data(
            operations_csv=args.operations,
            doctor_info_csv=args.doctor_info,
            quality_csv=args.quality,
        )
    except FileNotFoundError as e:
        logger.error(f"数据文件未找到: {e}")
        logger.error("请确保所有数据文件路径正确")
        sys.exit(1)
    except Exception as e:
        logger.error(f"数据加载失败: {e}")
        sys.exit(1)

    # 应用日期范围过滤
    if args.start_date or args.end_date:
        from .data_loader import filter_operations_by_date_range
        logger.info(f"应用日期过滤: {args.start_date or '无'} 至 {args.end_date or '无'}")
        try:
            profiler.operations_df = filter_operations_by_date_range(
                profiler.operations_df,
                start_date=args.start_date,
                end_date=args.end_date
            )
            logger.info(f"过滤后数据量: {len(profiler.operations_df)} 条记录")
        except ValueError as e:
            logger.error(f"日期范围无效: {e}")
            sys.exit(1)

    # 确定分析目标
    doctor_ids = None
    if args.doctor_id:
        doctor_ids = [args.doctor_id]
        logger.info(f"分析目标: 医生 {args.doctor_id}")
    elif args.dept_id:
        # 获取科室医生列表
        if profiler.operations_df is not None:
            dept_df = profiler.operations_df[profiler.operations_df['department'] == args.dept_id]
            doctor_ids = dept_df['doctor_id'].unique().tolist()
            logger.info(f"分析目标: 科室 {args.dept_id}, {len(doctor_ids)} 名医生")
    elif args.batch and args.batch_file:
        # 从文件读取医生ID列表
        batch_file = Path(args.batch_file)
        if not batch_file.exists():
            logger.error(f"批量分析文件不存在: {args.batch_file}")
            sys.exit(1)
        with open(batch_file, 'r', encoding='utf-8') as f:
            doctor_ids = [line.strip() for line in f if line.strip() and not line.strip().startswith('#')]
        logger.info(f"分析目标: 批量分析 {len(doctor_ids)} 名医生")
    else:
        logger.info("分析目标: 全院所有医生")

    # 确定报告类型
    report_types = []
    if args.report_type == 'all':
        report_types = ['doctor', 'department', 'summary']
    else:
        report_types = [args.report_type]

    # 运行分析
    include_reports = not args.no_report

    # 处理 batch 模式（输出结构化 JSON 到 stdout）
    if args.batch and args.batch_file and doctor_ids:
        logger.info(f"批量分析模式: {len(doctor_ids)} 名医生")
        try:
            # 运行批量分析
            batch_results = profiler.batch_analyze(doctor_ids=doctor_ids)

            # 递归转换 numpy/pandas 类型为 Python 原生类型
            def convert_to_native(obj):
                """将 numpy/pandas 类型转换为 Python 原生类型"""
                import numpy as np
                if isinstance(obj, dict):
                    return {k: convert_to_native(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [convert_to_native(item) for item in obj]
                elif isinstance(obj, (np.integer,)):
                    return int(obj)
                elif isinstance(obj, (np.floating,)):
                    return float(obj)
                elif isinstance(obj, (np.ndarray,)):
                    return obj.tolist()
                elif hasattr(obj, 'item'):  # numpy scalar
                    return obj.item()
                elif hasattr(obj, 'to_dict'):
                    return obj.to_dict()
                else:
                    return obj

            # 输出结构化 JSON 到 stdout（供 CLI 解析）
            import json
            output = {
                'batch_id': batch_results.get('batch_id'),
                'timestamp': batch_results.get('timestamp'),
                'total_doctors': len(doctor_ids),
                'latency': {
                    'by_doctor': {},
                    'summary_table': None
                },
                'anomaly': {
                    'by_doctor': {},
                    'summary': convert_to_native(batch_results.get('anomaly', {}).get('summary', {}))
                }
            }

            # 提取每个医生的汇总数据
            for doctor_id in doctor_ids:
                latency = batch_results.get('latency', {}).get('by_doctor', {}).get(doctor_id, {})
                anomaly = batch_results.get('anomaly', {}).get('by_doctor', {}).get(doctor_id, {})

                output['latency']['by_doctor'][doctor_id] = convert_to_native(latency)
                output['anomaly']['by_doctor'][doctor_id] = convert_to_native(anomaly)

            # JSON 输出到 stdout
            print(json.dumps(output, ensure_ascii=False, indent=2))
            logger.info(f"批量分析完成: {len(doctor_ids)} 名医生")
        except Exception as e:
            logger.error(f"批量分析失败: {e}")
            if args.verbose:
                import traceback
                traceback.print_exc()
            sys.exit(1)
        return

    # 处理 report-only 模式（仅生成单个医生报告）
    if args.report_only and args.doctor_id:
        logger.info("报告生成模式...")
        try:
            profiler.compute_latencies(doctor_ids=[args.doctor_id])
            profiler.detect_anomalies(doctor_ids=[args.doctor_id])
            reports = profiler.generate_report(
                doctor_ids=[args.doctor_id],
                report_type='doctor',
                output_format=args.format
            )
            if reports and args.doctor_id in reports:
                report_content = reports[args.doctor_id]
                if isinstance(report_content, dict):
                    report_content = report_content.get('content', str(report_content))
                print(report_content)
            logger.info(f"报告已生成")
        except Exception as e:
            logger.error(f"报告生成失败: {e}")
            if args.verbose:
                import traceback
                traceback.print_exc()
            sys.exit(1)
        return

    try:
        results = profiler.run_full_analysis(
            doctor_ids=doctor_ids,
            output_dir=args.output,
            include_reports=include_reports,
            visualize=args.visualize,
        )
    except Exception as e:
        logger.error(f"分析流程执行失败: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)

    # 输出摘要
    logger.info("=" * 50)
    logger.info("分析完成 - 结果摘要")
    logger.info("=" * 50)

    if 'anomaly' in results:
        summary = results['anomaly'].get('summary', {})
        logger.info(f"总医生数: {summary.get('total_doctors', 0)}")
        logger.info(f"高风险医生: {summary.get('high_risk_count', 0)}")
        logger.info(f"平均异常评分: {summary.get('avg_anomaly_score', 0)}")

        type_dist = summary.get('anomaly_type_distribution', {})
        for atype, count in type_dist.items():
            logger.info(f"  - {atype}: {count}")

    if 'clustering' in results:
        cluster_counts = results['clustering'].get('cluster_counts', {})
        logger.info(f"聚类分布: {cluster_counts}")

    logger.info(f"结果已保存至: {args.output}/")
    logger.info("=" * 50)


if __name__ == '__main__':
    main()
