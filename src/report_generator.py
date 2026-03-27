"""
LLM 报告生成模块
调用 LLM API 生成个性化医生绩效分析报告，将统计数据转化为可读性强的叙述性文本
报告语言：中文，风格：正式、客观、可提交给医务科
"""

from datetime import datetime
import os
import json
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# 加载 .env 文件
load_dotenv()

# LLM 提供者类型
LLM_PROVIDER_OPENAI = 'openai'
LLM_PROVIDER_ANTHROPIC = 'anthropic'


@dataclass
class ReportConfig:
    """报告配置类"""
    model: str = 'gpt-4o-mini'
    temperature: float = 0.3
    max_tokens: int = 2000
    provider: str = LLM_PROVIDER_OPENAI
    # 报告级别: 'concise' (简洁版), 'detailed' (详细版), 'submission' (提交版)
    report_level: str = 'detailed'


# 报告级别枚举
REPORT_LEVEL_CONCISE = 'concise'
REPORT_LEVEL_DETAILED = 'detailed'
REPORT_LEVEL_SUBMISSION = 'submission'


# Few-shot 示例：医生绩效报告
FEW_SHOT_DOCTOR_REPORTS = [
    {
        "input": {
            "doctor_id": "D001",
            "overall": {"count": 150, "mean": 12.5, "median": 10.0, "p90": 20.0, "p95": 25.0, "anomaly_rate": 0.08},
            "breakdown": {
                "order_create": {"count": 80, "mean": 5.0, "median": 4.0, "anomaly_rate": 0.05},
                "progress_note": {"count": 40, "mean": 30.0, "median": 25.0, "anomaly_rate": 0.10},
                "consult_response": {"count": 20, "mean": 45.0, "median": 40.0, "anomaly_rate": 0.15},
                "discharge_summary": {"count": 10, "mean": 60.0, "median": 55.0, "anomaly_rate": 0.20}
            },
            "anomaly_score": 35.0,
            "anomaly_type": "volatility_high",
            "cluster_label": "volatile"
        },
        "output": """# 医生 D001 绩效分析报告

## 一、基本情况

本报告基于统计周期内的操作日志数据，对医生 D001 的关键操作响应时延进行综合分析。共监测到150次关键操作，涉及医嘱开立、病程记录、会诊响应及出院小结等核心环节。

## 二、时延统计

| 指标 | 数值 |
|------|------|
| 总操作数 | 150 次 |
| 平均时延 | 12.5 分钟 |
| 中位数时延 | 10.0 分钟 |
| P90时延 | 20.0 分钟 |
| P95时延 | 25.0 分钟 |
| 异常率 | 8.00% |

**分类指标：**
- 医嘱开立：80次，平均5.0分钟，异常率5%
- 病程记录：40次，平均30.0分钟，异常率10%
- 会诊响应：20次，平均45.0分钟，异常率15%
- 出院小结：10次，平均60.0分钟，异常率20%

## 三、异常分析

- **异常评分**：35.0/100（低风险）
- **异常类型**：波动性较大
- **工作模式**：波动型

## 四、评估结论

该医生的整体时延表现处于可控范围，但会诊响应和出院小结环节存在一定波动性。医嘱开立环节表现稳定，平均响应时间优于科室平均水平。建议关注会诊响应环节的流程优化，必要时可与相关科室协调提升会诊效率。

---
*本报告由医生操作响应延迟画像系统自动生成*"""
    },
    {
        "input": {
            "doctor_id": "D005",
            "overall": {"count": 80, "mean": 35.0, "median": 28.0, "p90": 60.0, "p95": 75.0, "anomaly_rate": 0.25},
            "breakdown": {
                "order_create": {"count": 30, "mean": 15.0, "median": 12.0, "anomaly_rate": 0.15},
                "progress_note": {"count": 25, "mean": 45.0, "median": 40.0, "anomaly_rate": 0.20},
                "consult_response": {"count": 15, "mean": 90.0, "median": 80.0, "anomaly_rate": 0.40},
                "discharge_summary": {"count": 10, "mean": 120.0, "median": 100.0, "anomaly_rate": 0.50}
            },
            "anomaly_score": 72.0,
            "anomaly_type": "speed_slow",
            "cluster_label": "slow"
        },
        "output": """# 医生 D005 绩效分析报告

## 一、基本情况

本报告基于统计周期内的操作日志数据，对医生 D005 的关键操作响应时延进行综合分析。共监测到80次关键操作。该医生多项目标指标明显偏离正常范围，需要重点关注。

## 二、时延统计

| 指标 | 数值 |
|------|------|
| 总操作数 | 80 次 |
| 平均时延 | 35.0 分钟 |
| 中位数时延 | 28.0 分钟 |
| P90时延 | 60.0 分钟 |
| P95时延 | 75.0 分钟 |
| 异常率 | 25.00% |

**分类指标：**
- 医嘱开立：30次，平均15.0分钟，异常率15%
- 病程记录：25次，平均45.0分钟，异常率20%
- 会诊响应：15次，平均90.0分钟，异常率40%
- 出院小结：10次，平均120.0分钟，异常率50%

## 三、异常分析

- **异常评分**：72.0/100（高风险）
- **异常类型**：速度偏慢
- **工作模式**：缓慢型

## 四、评估结论

该医生的各项时延指标均显著高于科室平均水平，尤其是会诊响应和出院小结环节，存在较严重的延迟风险。建议医务科安排专项约谈，了解工作负荷情况，必要时调整排班或增加人手支持。同时建议建立定期跟踪机制，每月评估改善情况。

---
*本报告由医生操作响应延迟画像系统自动生成*"""
    }
]


# Few-shot 示例：科室汇总报告
FEW_SHOT_DEPARTMENT_REPORTS = [
    {
        "input": {
            "dept_id": "DEPT01",
            "doctor_count": 15,
            "total_operations": 1500,
            "avg_latency_mean": 18.5,
            "avg_anomaly_rate": 0.12,
            "doctors": [
                {"doctor_id": "D001", "count": 120, "mean": 12.5, "anomaly_rate": 0.08},
                {"doctor_id": "D002", "count": 100, "mean": 15.0, "anomaly_rate": 0.10},
                {"doctor_id": "D003", "count": 80, "mean": 28.0, "anomaly_rate": 0.25}
            ]
        },
        "output": """# 科室 DEPT01 绩效汇总报告

## 一、科室概况

- 科室ID：DEPT01
- 在岗医生数：15人
- 统计周期内总操作数：1500次

## 二、汇总指标

| 指标 | 数值 |
|------|------|
| 平均时延均值 | 18.5 分钟 |
| 平均异常率 | 12.00% |

## 三、科室内医生概况

本科室医生整体表现呈分层态势：
- 表现优异（D001）：平均时延12.5分钟，异常率8%
- 表现良好（D002）：平均时延15.0分钟，异常率10%
- 需重点关注（D003）：平均时延28.0分钟，异常率25%

## 四、评估结论

科室整体时延管理处于中等水平，大多数医生表现正常。科室内存在一定差异，建议科室主任关注高异常率医生的工作状态，同时推广优秀医生的高效工作方法，促进科室内经验共享。

---
*本报告由医生操作响应延迟画像系统自动生成*"""
    }
]


# Few-shot 示例：全院概览报告
FEW_SHOT_SUMMARY_REPORTS = [
    {
        "input": {
            "total_doctors": 200,
            "total_operations": 25000,
            "overall_mean": 15.2,
            "overall_median": 12.0,
            "avg_anomaly_rate": 0.10,
            "department_count": 20,
            "high_risk_count": 15,
            "high_risk_doctors": [
                {"doctor_id": "D005", "anomaly_score": 72.0, "anomaly_type": "speed_slow"},
                {"doctor_id": "D015", "anomaly_score": 65.0, "anomaly_type": "occasional_timeout"}
            ]
        },
        "output": """# 全院绩效概览报告

## 一、全院汇总

| 指标 | 数值 |
|------|------|
| 在岗医生总数 | 200 人 |
| 统计周期内总操作数 | 25000 次 |
| 全院平均时延 | 15.2 分钟 |
| 全院中位数时延 | 12.0 分钟 |
| 全院平均异常率 | 10.00% |
| 覆盖科室数 | 20 个 |

## 二、风险分布

- 高风险医生（异常评分≥50）：15人
- 占总人数比例：7.5%

高风险医生主要集中在以下科室和个人，需重点关注。

## 三、高风险医生名单

1. D005 - 评分72.0（速度偏慢）
2. D015 - 评分65.0（偶发超时）

## 四、评估结论

全院时延管理整体处于可控状态，但存在一定比例的高风险医生（7.5%）。建议医务科建立分级管理机制，对高风险医生开展绩效辅导，对中风险医生进行定期跟踪。同时可组织高效科室分享经验，促进全院整体水平提升。

---
*本报告由医生操作响应延迟画像系统自动生成*"""
    }
]


@dataclass
class DoctorReportData:
    """医生报告数据类"""
    doctor_id: str
    doctor_name: Optional[str] = None
    department: Optional[str] = None
    latency_stats: Optional[Dict[str, Any]] = None
    anomaly_score: Optional[float] = None
    anomaly_type: Optional[str] = None
    cluster_label: Optional[str] = None
    quality_correlation: Optional[Dict[str, Any]] = None
    risk_level: Optional[str] = None
    risk_score: Optional[float] = None


@dataclass
class DepartmentReportData:
    """科室报告数据类"""
    department: str
    doctor_ids: List[str]
    doctor_names: Optional[List[str]] = None
    dept_stats: Optional[Dict[str, Any]] = None
    latency_summary: Optional[Dict[str, Any]] = None
    anomaly_summary: Optional[Dict[str, Any]] = None
    risk_doctors: Optional[List[Dict[str, Any]]] = None


@dataclass
class SummaryReportData:
    """全院报告数据类"""
    total_doctors: int
    total_operations: int
    global_latency: Optional[Dict[str, Any]] = None
    anomaly_summary: Optional[Dict[str, Any]] = None
    department_summary: Optional[List[Dict[str, Any]]] = None
    high_risk_doctors: Optional[List[Dict[str, Any]]] = None


def get_llm_client(provider: str = LLM_PROVIDER_OPENAI):
    """
    获取 LLM 客户端

    Args:
        provider: LLM 提供者 ('openai' 或 'anthropic')

    Returns:
        LLM 客户端对象
    """
    if provider == LLM_PROVIDER_OPENAI:
        try:
            from openai import OpenAI
            api_key = os.getenv('OPENAI_API_KEY')
            if not api_key:
                logger.warning("OPENAI_API_KEY 未设置，将使用模拟模式")
                return None
            return OpenAI(api_key=api_key)
        except ImportError:
            logger.warning("openai 库未安装，将使用模拟模式")
            return None
    elif provider == LLM_PROVIDER_ANTHROPIC:
        try:
            from anthropic import Anthropic
            api_key = os.getenv('ANTHROPIC_API_KEY')
            if not api_key:
                logger.warning("ANTHROPIC_API_KEY 未设置，将使用模拟模式")
                return None
            return Anthropic(api_key=api_key)
        except ImportError:
            logger.warning("anthropic 库未安装，将使用模拟模式")
            return None
    else:
        logger.warning(f"未知的 LLM 提供者: {provider}，将使用模拟模式")
        return None


def generate_doctor_report(
    doctor_id: str,
    latency_stats: Dict[str, Any],
    anomaly_score: float,
    anomaly_type: str,
    cluster_label: Optional[str] = None,
    quality_correlation: Optional[Dict[str, Any]] = None,
    config: Optional[ReportConfig] = None
) -> str:
    """
    生成单个医生绩效分析报告

    Args:
        doctor_id: 医生ID
        latency_stats: 时延统计数据（来自 calculate_overall_doctor_latency）
        anomaly_score: 异常评分（0-100）
        anomaly_type: 异常类型
        cluster_label: 聚类标签（可选）
        quality_correlation: 质量关联数据（可选）
        config: 报告配置（可选）

    Returns:
        医生绩效分析报告文本（中文）
    """
    if config is None:
        config = ReportConfig()

    client = get_llm_client(config.provider)

    # 构建提示词
    prompt = _build_doctor_report_prompt(
        doctor_id=doctor_id,
        latency_stats=latency_stats,
        anomaly_score=anomaly_score,
        anomaly_type=anomaly_type,
        cluster_label=cluster_label,
        quality_correlation=quality_correlation,
        report_level=config.report_level
    )

    # 调用 LLM 或使用模拟报告
    if client is None:
        report = _generate_mock_doctor_report(
            doctor_id=doctor_id,
            latency_stats=latency_stats,
            anomaly_score=anomaly_score,
            anomaly_type=anomaly_type,
            cluster_label=cluster_label
        )
    else:
        report = _call_llm(client, prompt, config)

    # 验证报告质量
    is_valid, validation_msg = validate_report(report, 'doctor')
    if not is_valid:
        logger.warning(f"医生 {doctor_id} 报告验证警告: {validation_msg}")

    logger.info(f"医生 {doctor_id} 报告生成完成")
    return report


def generate_department_report(
    dept_id: str,
    doctor_list: List[Dict[str, Any]],
    dept_stats: Dict[str, Any],
    config: Optional[ReportConfig] = None
) -> str:
    """
    生成科室汇总报告

    Args:
        dept_id: 科室ID
        doctor_list: 科室医生列表（含统计数据）
        dept_stats: 科室汇总统计
        config: 报告配置（可选）

    Returns:
        科室汇总报告文本（中文）
    """
    if config is None:
        config = ReportConfig()

    client = get_llm_client(config.provider)

    # 构建提示词
    prompt = _build_department_report_prompt(
        dept_id=dept_id,
        doctor_list=doctor_list,
        dept_stats=dept_stats,
        report_level=config.report_level
    )

    # 调用 LLM 或使用模拟报告
    if client is None:
        report = _generate_mock_department_report(
            dept_id=dept_id,
            doctor_list=doctor_list,
            dept_stats=dept_stats
        )
    else:
        report = _call_llm(client, prompt, config)

    # 验证报告质量
    is_valid, validation_msg = validate_report(report, 'department')
    if not is_valid:
        logger.warning(f"科室 {dept_id} 报告验证警告: {validation_msg}")

    logger.info(f"科室 {dept_id} 报告生成完成")
    return report


def generate_summary_report(
    all_doctors: List[Dict[str, Any]],
    overall_stats: Dict[str, Any],
    config: Optional[ReportConfig] = None
) -> str:
    """
    生成全院概览报告

    Args:
        all_doctors: 所有医生统计数据列表
        overall_stats: 全院汇总统计
        config: 报告配置（可选）

    Returns:
        全院概览报告文本（中文）
    """
    if config is None:
        config = ReportConfig()

    client = get_llm_client(config.provider)

    # 构建提示词
    prompt = _build_summary_report_prompt(
        all_doctors=all_doctors,
        overall_stats=overall_stats,
        report_level=config.report_level
    )

    # 调用 LLM 或使用模拟报告
    if client is None:
        report = _generate_mock_summary_report(
            all_doctors=all_doctors,
            overall_stats=overall_stats
        )
    else:
        report = _call_llm(client, prompt, config)

    # 验证报告质量
    is_valid, validation_msg = validate_report(report, 'summary')
    if not is_valid:
        logger.warning(f"全院报告验证警告: {validation_msg}")

    logger.info("全院概览报告生成完成")
    return report


def _build_doctor_report_prompt(
    doctor_id: str,
    latency_stats: Dict[str, Any],
    anomaly_score: float,
    anomaly_type: str,
    cluster_label: Optional[str] = None,
    quality_correlation: Optional[Dict[str, Any]] = None,
    report_level: str = REPORT_LEVEL_DETAILED
) -> str:
    """构建医生报告提示词（带few-shot示例和分级）"""
    # 解析时延数据
    overall = latency_stats.get('overall', {})
    breakdown = latency_stats.get('breakdown', {})

    # 异常类型中文映射
    anomaly_type_cn = {
        'speed_slow': '速度偏慢',
        'volatility_high': '波动性较大',
        'occasional_timeout': '偶发超时',
        'normal': '正常'
    }
    anomaly_type_display = anomaly_type_cn.get(anomaly_type, anomaly_type)

    # 聚类标签中文映射
    cluster_label_cn = {
        'efficient': '高效型',
        'volatile': '波动型',
        'slow': '缓慢型',
        'normal': '正常型'
    }
    cluster_label_display = cluster_label_cn.get(cluster_label, cluster_label) if cluster_label else None

    # 构建操作类型中文名
    op_type_cn = {
        'order_create': '医嘱开立',
        'progress_note': '病程记录',
        'consult_response': '会诊响应',
        'discharge_summary': '出院小结'
    }

    # 根据报告级别设置长度要求
    length_requirements = {
        REPORT_LEVEL_CONCISE: "报告长度约150-200字，简明扼要",
        REPORT_LEVEL_DETAILED: "报告长度约300-500字，详略得当",
        REPORT_LEVEL_SUBMISSION: "报告长度约500-800字，结构完整，适合正式提交"
    }
    length_req = length_requirements.get(report_level, length_requirements[REPORT_LEVEL_DETAILED])

    # 根据报告级别设置语气要求
    tone_requirements = {
        REPORT_LEVEL_CONCISE: "简洁明了，直击要点",
        REPORT_LEVEL_DETAILED: "客观描述，分析有据",
        REPORT_LEVEL_SUBMISSION: "正式严谨，适合归档提交"
    }
    tone_req = tone_requirements.get(report_level, tone_requirements[REPORT_LEVEL_DETAILED])

    # 构建few-shot示例部分
    few_shot_section = _build_few_shot_section('doctor')

    prompt = f"""你是一位医院管理数据分析专家，擅长生成客观、专业的绩效分析报告。

{few_shot_section}

## 报告级别要求
- {length_req}
- 风格：{tone_req}

## 待分析医生数据

### 医生基本信息
- 医生ID：{doctor_id}

### 时延统计数据
#### 综合指标
- 总操作数：{overall.get('count', 'N/A')}
- 平均时延：{overall.get('mean', 'N/A')}分钟
- 中位数时延：{overall.get('median', 'N/A')}分钟
- P90时延：{overall.get('p90', 'N/A')}分钟
- P95时延：{overall.get('p95', 'N/A')}分钟
- 异常率：{overall.get('anomaly_rate', 0):.2%}

#### 分类指标"""

    for op_type, stats in breakdown.items():
        op_name = op_type_cn.get(op_type, op_type)
        prompt += f"""
{op_name}：
- 操作次数：{stats.get('count', 'N/A')}
- 平均时延：{stats.get('mean', 'N/A')}分钟
- 中位数：{stats.get('median', 'N/A')}分钟
- 异常率：{stats.get('anomaly_rate', 0):.2%}"""

    prompt += f"""

### 异常分析
- 异常评分：{anomaly_score:.1f}/100（评分越高表示偏离正常越大）
- 异常类型：{anomaly_type_display}"""

    if cluster_label_display:
        prompt += f"""
- 工作模式聚类：{cluster_label_display}"""

    if quality_correlation:
        risk_level = quality_correlation.get('risk_level', 'N/A')
        risk_score = quality_correlation.get('risk_score', 0)
        prompt += f"""
- 风险等级：{risk_level}（风险评分：{risk_score:.1f}）"""

    prompt += """

## 输出要求
1. 严格遵循上述示例的报告结构和格式
2. 客观描述医生的时延表现，避免主观评价
3. 如有异常，明确指出问题和改进建议
4. 语言正式、简洁，适合医务科阅读
5. 如有数据异常，需说明可能原因（如患者病情复杂度、工作负荷等）
6. """

    prompt += f"\n{length_req}\n\n请生成完整报告："

    return prompt


def _build_few_shot_section(report_type: str) -> str:
    """构建few-shot示例部分"""
    if report_type == 'doctor':
        examples = FEW_SHOT_DOCTOR_REPORTS
    elif report_type == 'department':
        examples = FEW_SHOT_DEPARTMENT_REPORTS
    elif report_type == 'summary':
        examples = FEW_SHOT_SUMMARY_REPORTS
    else:
        return ""

    section = "## 参考示例\n请严格按照以下示例的格式和风格生成报告：\n\n"
    for i, example in enumerate(examples, 1):
        section += f"=== 示例 {i} ===\n"
        section += f"【输入数据】\n```json\n{json.dumps(example['input'], ensure_ascii=False, indent=2)}\n```\n"
        section += f"\n【期望输出】\n{example['output']}\n\n"
    return section


def _build_department_report_prompt(
    dept_id: str,
    doctor_list: List[Dict[str, Any]],
    dept_stats: Dict[str, Any],
    report_level: str = REPORT_LEVEL_DETAILED
) -> str:
    """构建科室报告提示词（带few-shot示例和分级）"""
    # 根据报告级别设置长度要求
    length_requirements = {
        REPORT_LEVEL_CONCISE: "报告长度约200-300字，简明扼要",
        REPORT_LEVEL_DETAILED: "报告长度约400-600字，详略得当",
        REPORT_LEVEL_SUBMISSION: "报告长度约600-900字，结构完整，适合正式提交"
    }
    length_req = length_requirements.get(report_level, length_requirements[REPORT_LEVEL_DETAILED])

    # 构建few-shot示例部分
    few_shot_section = _build_few_shot_section('department')

    prompt = f"""你是一位医院管理数据分析专家，擅长生成科室绩效汇总报告。

{few_shot_section}

## 报告级别要求
- {length_req}
- 风格：客观描述科室整体时延表现，分析科室内差异

## 待分析科室数据

### 科室基本信息
- 科室ID：{dept_id}
- 医生人数：{len(doctor_list)}人

### 科室汇总统计
- 科室总操作数：{dept_stats.get('total_operations', 'N/A')}
- 平均时延均值：{dept_stats.get('avg_latency_mean', 'N/A')}分钟
- 平均异常率：{dept_stats.get('avg_anomaly_rate', 0):.2%}

### 科室医生列表
"""

    for doctor in doctor_list:
        doctor_id = doctor.get('doctor_id', 'N/A')
        overall = doctor.get('overall', {})
        prompt += f"""
- {doctor_id}：
  - 操作数：{overall.get('count', 'N/A')}
  - 平均时延：{overall.get('mean', 'N/A')}分钟
  - 异常率：{overall.get('anomaly_rate', 0):.2%}"""

    prompt += """

## 输出要求
1. 严格遵循上述示例的报告结构和格式
2. 客观描述科室整体时延表现
3. 分析科室内部差异，识别需要关注的医生
4. 语言正式、简洁，适合医务科阅读
5. 突出重点问题和改进建议
6. """

    prompt += f"\n{length_req}\n\n请生成完整报告："

    return prompt


def _build_summary_report_prompt(
    all_doctors: List[Dict[str, Any]],
    overall_stats: Dict[str, Any],
    report_level: str = REPORT_LEVEL_DETAILED
) -> str:
    """构建全院报告提示词（带few-shot示例和分级）"""
    # 按异常评分排序，找出高风险医生
    sorted_doctors = sorted(
        all_doctors,
        key=lambda x: x.get('anomaly_score', 0),
        reverse=True
    )
    high_risk = [d for d in sorted_doctors if d.get('anomaly_score', 0) >= 50]

    # 根据报告级别设置长度要求
    length_requirements = {
        REPORT_LEVEL_CONCISE: "报告长度约300-400字，简明扼要",
        REPORT_LEVEL_DETAILED: "报告长度约500-800字，详略得当",
        REPORT_LEVEL_SUBMISSION: "报告长度约800-1200字，结构完整，适合正式提交"
    }
    length_req = length_requirements.get(report_level, length_requirements[REPORT_LEVEL_DETAILED])

    # 构建few-shot示例部分
    few_shot_section = _build_few_shot_section('summary')

    prompt = f"""你是一位医院管理数据分析专家，擅长生成全院绩效概览报告。

{few_shot_section}

## 报告级别要求
- {length_req}
- 风格：客观描述全院整体时延表现，适合管理层阅读

## 待分析数据

### 全院汇总统计
- 在岗医生总数：{overall_stats.get('total_doctors', 'N/A')}人
- 统计周期内总操作数：{overall_stats.get('total_operations', 'N/A')}次
- 全院平均时延：{overall_stats.get('overall_mean', 'N/A')}分钟
- 全院中位数时延：{overall_stats.get('overall_median', 'N/A')}分钟
- 全院平均异常率：{overall_stats.get('avg_anomaly_rate', 0):.2%}
- 覆盖科室数：{len(overall_stats.get('departments', []))}个

### 高风险医生统计
- 高风险人数（异常评分≥50）：{len(high_risk)}人
"""

    if high_risk:
        prompt += "\n### 高风险医生名单（评分降序，最多前10名）\n"
        for doctor in high_risk[:10]:
            prompt += f"- {doctor.get('doctor_id', 'N/A')}：评分{doctor.get('anomaly_score', 0):.1f}，类型{doctor.get('anomaly_type', 'N/A')}\n"

    prompt += """
## 输出要求
1. 严格遵循上述示例的报告结构和格式
2. 客观描述全院整体时延表现
3. 分析整体趋势和潜在问题
4. 语言正式、简洁，适合管理层阅读
5. 提出系统性改进建议
6. """

    prompt += f"\n{length_req}\n\n请生成完整报告："

    return prompt


def _call_llm(client, prompt: str, config: ReportConfig) -> str:
    """调用 LLM API 生成报告"""
    try:
        if config.provider == LLM_PROVIDER_OPENAI:
            response = client.chat.completions.create(
                model=config.model,
                messages=[
                    {"role": "system", "content": "你是一位医院管理数据分析专家，擅长生成客观、专业的绩效分析报告。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=config.temperature,
                max_tokens=config.max_tokens
            )
            return response.choices[0].message.content
        elif config.provider == LLM_PROVIDER_ANTHROPIC:
            response = client.messages.create(
                model=config.model,
                max_tokens=config.max_tokens,
                temperature=config.temperature,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            return response.content[0].text
    except Exception as e:
        logger.error(f"LLM API 调用失败: {e}")
        return f"[报告生成失败: {str(e)}]"


def validate_report(report: str, report_type: str) -> tuple:
    """
    验证报告质量

    Args:
        report: 报告内容
        report_type: 报告类型 ('doctor', 'department', 'summary')

    Returns:
        (is_valid: bool, message: str)
    """
    if not report or len(report) < 50:
        return False, "报告内容过短或为空"

    # 检查报告长度
    min_lengths = {
        'doctor': 200,
        'department': 300,
        'summary': 400
    }
    min_len = min_lengths.get(report_type, 200)

    if len(report) < min_len:
        return False, f"报告长度({len(report)}字符)低于最小要求({min_len}字符)"

    # 检查必要内容
    required_sections = {
        'doctor': ['时延', '异常', '结论'],
        'department': ['科室', '医生', '结论'],
        'summary': ['全院', '风险', '结论']
    }

    required = required_sections.get(report_type, [])
    missing = [s for s in required if s not in report]

    if missing:
        return False, f"报告缺少必要内容：{', '.join(missing)}"

    # 检查是否包含LLM错误信息
    if '[报告生成失败' in report:
        return False, "LLM报告生成失败"

    # 检查内容完整性（中文句子数量）
    chinese_chars = sum(1 for c in report if '\u4e00' <= c <= '\u9fff')
    if chinese_chars < 100:
        return False, f"报告中文内容过少({chinese_chars}字符)，可能生成不完整"

    return True, "验证通过"


def _generate_mock_doctor_report(
    doctor_id: str,
    latency_stats: Dict[str, Any],
    anomaly_score: float,
    anomaly_type: str,
    cluster_label: Optional[str] = None
) -> str:
    """生成模拟医生报告（当 LLM API 不可用时）"""

    overall = latency_stats.get('overall', {})

    anomaly_type_cn = {
        'speed_slow': '速度偏慢',
        'volatility_high': '波动性较大',
        'occasional_timeout': '偶发超时',
        'normal': '正常'
    }
    anomaly_type_display = anomaly_type_cn.get(anomaly_type, anomaly_type)

    cluster_label_cn = {
        'efficient': '高效型',
        'volatile': '波动型',
        'slow': '缓慢型',
        'normal': '正常型'
    }
    cluster_label_display = cluster_label_cn.get(cluster_label, '未知') if cluster_label else '未知'

    # 判断风险等级
    if anomaly_score >= 70:
        risk_level = "高风险"
    elif anomaly_score >= 40:
        risk_level = "中风险"
    else:
        risk_level = "低风险"

    report = f"""# 医生 {doctor_id} 绩效分析报告

## 一、基本情况

本报告基于统计周期内的操作日志数据，对医生 {doctor_id} 的关键操作响应时延进行综合分析。

## 二、时延统计

| 指标 | 数值 |
|------|------|
| 总操作数 | {overall.get('count', 'N/A')} |
| 平均时延 | {overall.get('mean', 'N/A')} 分钟 |
| 中位数时延 | {overall.get('median', 'N/A')} 分钟 |
| P90时延 | {overall.get('p90', 'N/A')} 分钟 |
| P95时延 | {overall.get('p95', 'N/A')} 分钟 |
| 异常率 | {overall.get('anomaly_rate', 0):.2%} |

## 三、异常分析

- **异常评分**：{anomaly_score:.1f}/100（{risk_level}）
- **异常类型**：{anomaly_type_display}
- **工作模式**：{cluster_label_display}

## 四、评估结论

该医生的时延表现{anomaly_type_display}。结合异常评分分析，建议医务科关注其工作状态，必要时可安排专项辅导或工作负荷调整。

---
*本报告由医生操作响应延迟画像系统自动生成*
*生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""

    return report


def _generate_mock_department_report(
    dept_id: str,
    doctor_list: List[Dict[str, Any]],
    dept_stats: Dict[str, Any]
) -> str:
    """生成模拟科室报告（当 LLM API 不可用时）"""

    report = f"""# 科室 {dept_id} 绩效汇总报告

## 一、科室概况

- 科室ID：{dept_id}
- 在岗医生数：{len(doctor_list)}人
- 统计周期内总操作数：{dept_stats.get('total_operations', 'N/A')}次

## 二、汇总指标

| 指标 | 数值 |
|------|------|
| 平均时延均值 | {dept_stats.get('avg_latency_mean', 'N/A')} 分钟 |
| 平均异常率 | {dept_stats.get('avg_anomaly_rate', 0):.2%} |

## 三、科室内医生概况

"""

    for doctor in doctor_list:
        doctor_id = doctor.get('doctor_id', 'N/A')
        overall = doctor.get('overall', {})
        anomaly_score = doctor.get('anomaly_score', 0)
        anomaly_type = doctor.get('anomaly_type', 'normal')

        anomaly_type_cn = {
            'speed_slow': '速度偏慢',
            'volatility_high': '波动性较大',
            'occasional_timeout': '偶发超时',
            'normal': '正常'
        }

        report += f"""### 医生 {doctor_id}
- 操作数：{overall.get('count', 'N/A')}次
- 平均时延：{overall.get('mean', 'N/A')}分钟
- 异常率：{overall.get('anomaly_rate', 0):.2%}
- 异常评分：{anomaly_score:.1f}（{anomaly_type_cn.get(anomaly_type, anomaly_type)}）

"""

    # 找出需要关注的医生
    high_risk = [d for d in doctor_list if d.get('anomaly_score', 0) >= 50]

    report += f"""## 四、评估结论

本科室共有 {len(high_risk)} 名医生存在较高异常评分，建议重点关注。

---
*本报告由医生操作响应延迟画像系统自动生成*
"""

    return report


def _generate_mock_summary_report(
    all_doctors: List[Dict[str, Any]],
    overall_stats: Dict[str, Any]
) -> str:
    """生成模拟全院报告（当 LLM API 不可用时）"""

    sorted_doctors = sorted(
        all_doctors,
        key=lambda x: x.get('anomaly_score', 0),
        reverse=True
    )
    high_risk = [d for d in sorted_doctors if d.get('anomaly_score', 0) >= 50]

    report = f"""# 全院绩效概览报告

## 一、全院汇总

| 指标 | 数值 |
|------|------|
| 在岗医生总数 | {overall_stats.get('total_doctors', 'N/A')} 人 |
| 统计周期内总操作数 | {overall_stats.get('total_operations', 'N/A')} 次 |
| 全院平均时延 | {overall_stats.get('overall_mean', 'N/A')} 分钟 |
| 全院中位数时延 | {overall_stats.get('overall_median', 'N/A')} 分钟 |
| 全院平均异常率 | {overall_stats.get('avg_anomaly_rate', 0):.2%} |
| 覆盖科室数 | {len(overall_stats.get('departments', []))} 个 |

## 二、风险分布

- 高风险医生（异常评分≥50）：{len(high_risk)} 人
- 占总人数比例：{len(high_risk)/len(all_doctors)*100:.1f}%

## 三、高风险医生名单（评分前10）

"""

    for i, doctor in enumerate(high_risk[:10], 1):
        doctor_id = doctor.get('doctor_id', 'N/A')
        anomaly_score = doctor.get('anomaly_score', 0)
        anomaly_type = doctor.get('anomaly_type', 'normal')

        anomaly_type_cn = {
            'speed_slow': '速度偏慢',
            'volatility_high': '波动性较大',
            'occasional_timeout': '偶发超时',
            'normal': '正常'
        }

        report += f"""{i}. {doctor_id} - 评分{anomaly_score:.1f}（{anomaly_type_cn.get(anomaly_type, anomaly_type)}）
"""

    report += """
## 四、评估结论

全院时延管理整体处于可控状态，但存在一定比例的高风险医生，建议医务科针对性开展绩效辅导工作。

---
*本报告由医生操作响应延迟画像系统自动生成*
"""

    return report


def save_report(report: str, output_path: str, format: str = 'markdown') -> None:
    """
    保存报告到文件

    Args:
        report: 报告内容
        output_path: 输出文件路径
        format: 输出格式 ('markdown', 'json', 'txt')
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Ensure report is a string
    if isinstance(report, dict):
        # If report is a dict with 'content' key, extract it
        if 'content' in report:
            report = report['content']
        else:
            # Convert dict to formatted string
            report = json.dumps(report, ensure_ascii=False, indent=2)
    elif not isinstance(report, str):
        report = str(report)

    if format == 'json':
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump({'report': report}, f, ensure_ascii=False, indent=2)
    else:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report)

    logger.info(f"报告已保存至: {output_path}")
