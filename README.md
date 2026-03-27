# 医生操作响应延迟画像系统

从 HIS 操作日志提取医生关键操作时延，构建个人工作负荷画像，关联医疗质量指标，生成医生级绩效预警报告，帮助医务科进行精细化绩效管理。

## 功能列表

- **时延计算引擎**：支持多种操作类型时延计算（开医嘱→计费确认、病程记录及时性、会诊响应时间、出院记录完成时间）
- **统计异常检测**：Z-score 和 IQR 方法检测医生时延异常，计算综合异常评分（0-100）
- **行为聚类分析**：K-means 聚类识别医生工作模式（高效型、波动型、缓慢型、正常型）
- **质量指标关联**：将时延数据与医疗质量指标（院内感染率、投诉率、平均住院日）进行 Pearson 相关系数分析
- **LLM 报告生成**：调用大语言模型生成个性化医生绩效分析报告，支持单个医生报告、科室汇总报告、全院概览报告
- **CLI 交互界面**：TypeScript/Node.js CLI 支持单医生分析、科室分析、全院分析，支持 JSON/CSV/MARKDOWN 输出格式
- **批量分析功能**：支持批量分析多个医生、科室汇总、全院概览
- **数据可视化**：生成时延分布图表（柱状图、箱线图、热力图、时间线、聚类分布、质量相关性图）

## 技术栈

**Python（数据处理与分析）**：
- pandas、numpy（数据处理）
- scikit-learn（聚类分析、标准化）
- matplotlib、plotly（数据可视化）
- openai / anthropic（LLM 报告生成）
- python-dotenv（环境变量管理）

**TypeScript/Node.js（CLI 界面）**：
- TypeScript
- commander（命令行参数处理）
- ora（进度显示）
- cli-table3（表格输出）
- inquirer（交互式模式）
- child_process（调用 Python 分析引擎）

## 项目结构

```
doctor-response-latency-profiler/
├── src/                      # Python 源代码
│   ├── __init__.py           # 模块导出
│   ├── data_loader.py        # 数据加载模块
│   ├── latency_engine.py     # 时延计算引擎
│   ├── anomaly_detector.py   # 异常检测模块
│   ├── clustering.py         # 聚类分析模块
│   ├── quality_correlator.py # 质量指标关联
│   ├── report_generator.py   # LLM 报告生成
│   ├── visualizer.py         # 数据可视化模块
│   ├── profiler.py           # 主分析类
│   └── main.py               # CLI 入口
├── src-cli/                  # TypeScript CLI 源代码
│   └── index.ts              # CLI 入口
├── data/                     # 数据目录
│   ├── README.md             # 数据格式说明
│   ├── generate_mock_his_log.py  # 模拟数据生成器
│   ├── his_operations.csv    # 操作日志数据
│   ├── doctor_info.csv       # 医生信息数据
│   └── quality_indicators.csv # 质量指标数据
├── tests/                    # 单元测试
├── docs/                    # 文档
├── requirements.txt          # Python 依赖
├── package.json              # Node.js 依赖
├── tsconfig.json             # TypeScript 配置
└── README.md                 # 本文档
```

## 安装步骤

### 环境要求

- **Python**: 3.10+
- **Node.js**: 18+

### Python 环境

```bash
# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# 安装依赖
pip install -r requirements.txt
```

### Node.js 环境

```bash
cd doctor-response-latency-profiler
npm install
npm run build
```

### 环境变量配置

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env，填入您的 API Key
# OPENAI_API_KEY=your-api-key-here
```

## 使用示例

### 准备数据

```bash
# 生成模拟数据（用于测试）
cd data
python generate_mock_his_log.py
```

### 单医生分析

```bash
# 分析指定医生
node dist/index.js analyze --doctor-id D001

# 分析指定医生并指定日期范围
node dist/index.js analyze --doctor-id D001 --date-range 2026-01-01 2026-03-01

# 输出 JSON 格式
node dist/index.js analyze --doctor-id D001 --output json

# 输出 CSV 格式
node dist/index.js analyze --doctor-id D001 --output csv
```

### 科室分析

```bash
# 分析指定科室所有医生
node dist/index.js analyze --dept-id DEPT01

# 科室分析输出格式
node dist/index.js analyze --dept-id DEPT01 --output json
```

### 全院分析

```bash
# 全院分析
node dist/index.js analyze --all

# 全院分析（指定输出格式）
node dist/index.js analyze --all --output json
```

### 交互式模式

```bash
# 启动交互式界面
node dist/index.js interactive
```

交互式模式提供菜单驱动的操作流程：

**主菜单功能：**
- 🔍 **单医生分析**：从列表选择或输入医生ID，分析该医生的操作时延
- 🏥 **科室分析**：输入科室ID，分析该科室所有医生
- 📊 **全院分析**：分析所有医生的时延情况
- 📋 **查看历史报告**：浏览已生成的报告文件
- ❓ **帮助**：显示使用说明
- 🚪 **退出**：退出程序

**单医生分析流程：**
1. 从分页列表选择医生（或直接输入医生ID）
2. 系统执行分析并显示结果摘要
3. 可查看各操作类型详细时延
4. 可选择生成详细报告

**分页浏览：**
- 当医生列表或结果较多时，自动分页显示（每页10条）
- 支持上一页/下一页导航
- 可随时返回主菜单

### Python CLI 直接调用

```bash
# 也可以直接使用 Python
cd src
python main.py --doctor-id D001
```

### 数据可视化

使用 `--visualize` 选项生成可视化图表：

```bash
# 单医生分析并生成图表
node dist/index.js analyze --doctor-id D001 --visualize

# 科室分析并生成图表
node dist/index.js analyze-dept --dept-id DEPT01 --visualize

# 全院分析并生成图表
node dist/index.js analyze --all --visualize

# Python 直接调用可视化
python -m src.main --doctor-id D001 --visualize
```

生成的图表保存在 `reports/visualizations/` 目录下：

| 图表文件 | 说明 |
|---------|------|
| `latency_boxplot.png` | 全体医生各操作类型时延分布箱线图 |
| `department_heatmap.png` | 各科室各操作类型平均时延热力图 |
| `anomaly_timeline.png` | 医生操作时延异常时间线（前5个高异常率医生） |
| `cluster_distribution.png` | 医生聚类分布饼图和柱状图 |
| `quality_correlation.png` | 时延与质量指标（感染率、投诉率）相关性散点图 |
| `doctor_{id}_latency.png` | 单个医生各操作类型时延柱状图 |

## 输出格式

### JSON 输出字段

#### 单医生分析结果

```json
{
  "doctor_id": "D001",
  "department_id": "DEPT01",
  "latency_stats": {
    "order_to_billing": {"mean": 5.2, "median": 4.8, "p90": 8.5, "p95": 10.2, "anomaly_rate": 0.08},
    "progress_note": {"mean": 120.5, "median": 115.0, "p90": 180.0, "p95": 200.0, "anomaly_rate": 0.12},
    "consult_response": {"mean": 45.3, "median": 40.0, "p90": 80.0, "p95": 95.0, "anomaly_rate": 0.15},
    "discharge_delay": {"mean": 240.0, "median": 220.0, "p90": 360.0, "p95": 420.0, "anomaly_rate": 0.10}
  },
  "anomaly_score": 45,
  "anomaly_type": "波动型",
  "cluster_label": "波动型",
  "cluster_id": 1,
  "quality_correlation": {
    "infection_rate_corr": 0.35,
    "complaint_rate_corr": 0.42
  }
}
```

#### JSON 字段说明

| 字段 | 说明 |
|------|------|
| doctor_id | 医生唯一标识 |
| department_id | 科室ID |
| latency_stats | 各操作类型时延统计 |
| latency_stats.*.mean | 平均时延（分钟） |
| latency_stats.*.median | 中位数时延（分钟） |
| latency_stats.*.p90 | P90 分位数（分钟） |
| latency_stats.*.p95 | P95 分位数（分钟） |
| latency_stats.*.anomaly_rate | 异常操作比例 |
| anomaly_score | 综合异常评分（0-100），越高表示越异常 |
| anomaly_type | 异常类型：速度慢/波动大/偶发超时/正常 |
| cluster_label | 聚类标签：高效型/波动型/缓慢型/正常型 |
| cluster_id | 聚类编号（0-3） |
| quality_correlation.* | 与质量指标的 Pearson 相关系数 |

### CSV 输出

CSV 输出包含医生ID、科室ID、各类时延指标（均值、中位数、P90、P95、异常率）、异常评分、聚类标签等字段，便于在 Excel 中进一步分析或制作报表。

### 输出文件

- `reports/doctor_{doctor_id}_report.json` - 单医生分析结果
- `reports/dept_{dept_id}_report.json` - 科室汇总报告
- `reports/full_hospital_report.json` - 全院概览报告

## 配置说明

通过 `.env` 文件配置：

- `OPENAI_API_KEY` - OpenAI API 密钥（用于 LLM 报告生成）
- `ANTHROPIC_API_KEY` - Anthropic API 密钥（替代 OpenAI）

异常检测和聚类参数目前在代码中默认设置，可通过修改 `src/anomaly_detector.py` 和 `src/clustering.py` 中的常量调整。

## 常见问题（FAQ）

### 数据问题

**Q: 数据文件为空或加载失败？**
A: 请检查：
1. CSV 文件是否存在且路径正确
2. CSV 文件编码是否为 UTF-8
3. CSV 文件是否包含必需字段：`doctor_id`、`operation_type`、`operation_time`

**Q: 时间戳解析失败？**
A: 系统支持多种时间格式（ISO 8601、YYYY-MM-DD HH:MM:SS 等）。如果大量时间戳解析失败：
1. 检查原始数据中的时间格式是否一致
2. 确保时间字段不包含异常字符

**Q: 日期过滤后无数据？**
A: 请检查：
1. 日期格式是否为 `YYYY-MM-DD`
2. 开始日期是否早于结束日期
3. 日期范围是否在数据的时间范围内

### 医生ID问题

**Q: 提示"医生ID不存在"？**
A: 可用的医生ID列表在 `data/doctor_info.csv` 中定义。请确认：
1. 医生ID拼写正确（区分大小写，如 `D001` 而非 `d001`）
2. 该医生在 `data/his_operations.csv` 中有操作记录

### 操作类型问题

**Q: 系统支持哪些操作类型？**
A: 系统支持以下四种操作类型：
- `order_create`：开医嘱
- `progress_note`：病程记录
- `consult_response`：会诊响应
- `discharge_summary`：出院小结

如果数据中包含其他操作类型，系统会记录警告但不影响分析。

### 分析结果问题

**Q: 异常检测评分都是100分？**
A: 这是因为模拟数据中预设了较高的时延分布。实际使用真实HIS数据时，异常评分会根据全院统计数据动态计算，更能反映真实情况。

**Q: 报告中没有LLM生成的内容？**
A: 请确保：
1. 已配置有效的 API Key（`.env` 文件）
2. API Key 有足够的调用额度
3. 网络连接正常

未配置 API Key 时，系统会使用模板生成模拟报告，内容基于统计数据而非 LLM 生成。

### 性能问题

**Q: 大数据量（10万+条记录）分析很慢？**
A: 系统已内置自动采样功能，当数据量超过 5 万条时会自动采样到 2 万条进行分析。如需调整，可在 `ProfilerConfig` 中修改 `large_dataset_threshold` 和 `max_sample_size` 参数。

## 数据说明

### 操作日志格式（his_operations.csv）

| 字段 | 说明 |
|------|------|
| doctor_id | 医生ID |
| operation_type | 操作类型 |
| timestamp | 操作时间 |
| patient_id | 患者ID（可选） |
| dept_id | 科室ID（可选） |

### 支持的操作类型

- `order_create`：开医嘱
- `progress_note`：病程记录
- `consult_response`：会诊响应
- `discharge_summary`：出院小结

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
