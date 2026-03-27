# Doctor Response Latency Profiler

Extracts doctor key operation latency from HIS operation logs, builds individual workload profiles, correlates with medical quality indicators, and generates doctor-level performance early warning reports to assist the medical affairs department in refined performance management.

## Features

- **Latency Calculation Engine**: Supports multiple operation type latency calculations (order creation → billing confirmation, progress note timeliness, consultation response time, discharge summary completion time)
- **Statistical Anomaly Detection**: Z-score and IQR methods to detect doctor latency anomalies, calculating comprehensive anomaly scores (0-100)
- **Behavioral Clustering Analysis**: K-means clustering to identify doctor work patterns (efficient, volatile, slow, normal)
- **Quality Indicator Correlation**: Pearson correlation coefficient analysis between latency data and medical quality indicators (nosocomial infection rate, complaint rate, average length of stay)
- **LLM Report Generation**: Calls large language models to generate personalized doctor performance analysis reports, supporting single doctor reports, department summary reports, and hospital-wide overview reports
- **CLI Interactive Interface**: TypeScript/Node.js CLI supports single doctor analysis, department analysis, hospital-wide analysis, with JSON/CSV/MARKDOWN output formats
- **Batch Analysis**: Supports batch analysis of multiple doctors, department summaries, hospital-wide overviews
- **Data Visualization**: Generates latency distribution charts (bar charts, box plots, heatmaps, timelines, cluster distributions, quality correlation charts)

## Tech Stack

**Python (Data Processing & Analysis)**:
- pandas, numpy (data processing)
- scikit-learn (clustering analysis, standardization)
- matplotlib, plotly (data visualization)
- openai / anthropic (LLM report generation)
- python-dotenv (environment variable management)

**TypeScript/Node.js (CLI Interface)**:
- TypeScript
- commander (command-line argument processing)
- ora (progress display)
- cli-table3 (table output)
- inquirer (interactive mode)
- child_process (calls Python analysis engine)

## Project Structure

```
doctor-response-latency-profiler/
├── src/                      # Python source code
│   ├── __init__.py           # Module exports
│   ├── data_loader.py        # Data loading module
│   ├── latency_engine.py     # Latency calculation engine
│   ├── anomaly_detector.py   # Anomaly detection module
│   ├── clustering.py         # Clustering analysis module
│   ├── quality_correlator.py # Quality indicator correlation
│   ├── report_generator.py   # LLM report generation
│   ├── visualizer.py         # Data visualization module
│   ├── profiler.py           # Main analysis class
│   └── main.py               # CLI entry point
├── src-cli/                  # TypeScript CLI source code
│   └── index.ts              # CLI entry point
├── data/                     # Data directory
│   ├── README.md             # Data format description
│   ├── generate_mock_his_log.py  # Mock data generator
│   ├── his_operations.csv    # Operation log data
│   ├── doctor_info.csv       # Doctor information data
│   └── quality_indicators.csv # Quality indicator data
├── tests/                    # Unit tests
├── docs/                    # Documentation
├── requirements.txt          # Python dependencies
├── package.json              # Node.js dependencies
├── tsconfig.json             # TypeScript configuration
└── README.md                 # This file
```

## Installation

### Environment Requirements

- **Python**: 3.10+
- **Node.js**: 18+

### Python Environment

```bash
# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt
```

### Node.js Environment

```bash
cd doctor-response-latency-profiler
npm install
npm run build
```

### Environment Variable Configuration

```bash
# Copy environment variable template
cp .env.example .env

# Edit .env, fill in your API Key
# OPENAI_API_KEY=your-api-key-here
```

## Usage Examples

### Prepare Data

```bash
# Generate mock data (for testing)
cd data
python generate_mock_his_log.py
```

### Single Doctor Analysis

```bash
# Analyze specified doctor
node dist/index.js analyze --doctor-id D001

# Analyze specified doctor with date range
node dist/index.js analyze --doctor-id D001 --date-range 2026-01-01 2026-03-01

# Output JSON format
node dist/index.js analyze --doctor-id D001 --output json

# Output CSV format
node dist/index.js analyze --doctor-id D001 --output csv
```

### Department Analysis

```bash
# Analyze all doctors in specified department
node dist/index.js analyze --dept-id DEPT01

# Department analysis with output format
node dist/index.js analyze --dept-id DEPT01 --output json
```

### Hospital-Wide Analysis

```bash
# Hospital-wide analysis
node dist/index.js analyze --all

# Hospital-wide analysis with specified output format
node dist/index.js analyze --all --output json
```

### Interactive Mode

```bash
# Start interactive interface
node dist/index.js interactive
```

Interactive mode provides menu-driven operations:

**Main Menu Features:**
- Single Doctor Analysis: Select from list or enter doctor ID to analyze operation latency
- Department Analysis: Enter department ID to analyze all doctors in that department
- Hospital-Wide Analysis: Analyze all doctors' latency
- View Historical Reports: Browse generated report files
- Help: Display usage instructions
- Exit: Exit the program

**Single Doctor Analysis Flow:**
1. Select doctor from paginated list (or enter doctor ID directly)
2. System executes analysis and displays result summary
3. View detailed latency for each operation type
4. Optionally generate detailed report

**Pagination:**
- When doctor list or results are lengthy, automatic pagination (10 items per page)
- Supports previous/next page navigation
- Can return to main menu anytime

### Python CLI Direct Invocation

```bash
# Can also use Python directly
cd src
python main.py --doctor-id D001
```

### Data Visualization

Use `--visualize` option to generate visualization charts:

```bash
# Single doctor analysis with charts
node dist/index.js analyze --doctor-id D001 --visualize

# Department analysis with charts
node dist/index.js analyze-dept --dept-id DEPT01 --visualize

# Hospital-wide analysis with charts
node dist/index.js analyze --all --visualize

# Python direct invocation with visualization
python -m src.main --doctor-id D001 --visualize
```

Generated charts are saved in `reports/visualizations/`:

| Chart File | Description |
|-----------|-------------|
| `latency_boxplot.png` | Box plot of all doctors' operation type latency distribution |
| `department_heatmap.png` | Heatmap of each department's average latency by operation type |
| `anomaly_timeline.png` | Doctor operation latency anomaly timeline (top 5 high anomaly rate doctors) |
| `cluster_distribution.png` | Doctor cluster distribution pie chart and bar chart |
| `quality_correlation.png` | Scatter plot of latency vs quality indicators (infection rate, complaint rate) |
| `doctor_{id}_latency.png` | Single doctor latency bar chart by operation type |

## Output Formats

### JSON Output Fields

#### Single Doctor Analysis Result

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
  "anomaly_type": "volatile",
  "cluster_label": "volatile",
  "cluster_id": 1,
  "quality_correlation": {
    "infection_rate_corr": 0.35,
    "complaint_rate_corr": 0.42
  }
}
```

#### JSON Field Description

| Field | Description |
|------|-------------|
| doctor_id | Doctor unique identifier |
| department_id | Department ID |
| latency_stats | Latency statistics for each operation type |
| latency_stats.*.mean | Average latency (minutes) |
| latency_stats.*.median | Median latency (minutes) |
| latency_stats.*.p90 | P90 percentile (minutes) |
| latency_stats.*.p95 | P95 percentile (minutes) |
| latency_stats.*.anomaly_rate | Proportion of anomalous operations |
| anomaly_score | Comprehensive anomaly score (0-100), higher indicates more anomalous |
| anomaly_type | Anomaly type: slow/volatile/occasional timeout/normal |
| cluster_label | Cluster label: efficient/volatile/slow/normal |
| cluster_id | Cluster number (0-3) |
| quality_correlation.* | Pearson correlation coefficient with quality indicators |

### CSV Output

CSV output contains doctor ID, department ID, various latency metrics (mean, median, P90, P95, anomaly rate), anomaly score, cluster label, etc., facilitating further analysis in Excel or report creation.

### Output Files

- `reports/doctor_{doctor_id}_report.json` - Single doctor analysis result
- `reports/dept_{dept_id}_report.json` - Department summary report
- `reports/full_hospital_report.json` - Hospital-wide overview report

## Configuration

Configure via `.env` file:

- `OPENAI_API_KEY` - OpenAI API key (for LLM report generation)
- `ANTHROPIC_API_KEY` - Anthropic API key (alternative to OpenAI)

Anomaly detection and clustering parameters are set to defaults in the code. Adjust constants in `src/anomaly_detector.py` and `src/clustering.py` to modify.

## FAQ

### Data Issues

**Q: Data file is empty or fails to load?**
A: Please check:
1. CSV file exists and path is correct
2. CSV file encoding is UTF-8
3. CSV file contains required fields: `doctor_id`, `operation_type`, `operation_time`

**Q: Timestamp parsing fails?**
A: System supports multiple time formats (ISO 8601, YYYY-MM-DD HH:MM:SS, etc.). If large numbers of timestamps fail to parse:
1. Check if time format in raw data is consistent
2. Ensure time fields contain no abnormal characters

**Q: No data after date filtering?**
A: Please check:
1. Date format is `YYYY-MM-DD`
2. Start date is earlier than end date
3. Date range falls within data's time range

### Doctor ID Issues

**Q: Prompt says "Doctor ID does not exist"?**
A: Available doctor ID list is defined in `data/doctor_info.csv`. Please confirm:
1. Doctor ID spelling is correct (case-sensitive, e.g., `D001` not `d001`)
2. The doctor has operation records in `data/his_operations.csv`

### Operation Type Issues

**Q: What operation types does the system support?**
A: System supports the following four operation types:
- `order_create`: Order creation
- `progress_note`: Progress note
- `consult_response`: Consultation response
- `discharge_summary`: Discharge summary

If data contains other operation types, system will log warnings but analysis will proceed unaffected.

### Analysis Result Issues

**Q: All anomaly detection scores are 100?**
A: This is because simulated data has preset higher latency distributions. When using real HIS data, anomaly scores are calculated dynamically based on hospital-wide statistics, better reflecting real situations.

**Q: No LLM-generated content in reports?**
A: Please ensure:
1. Valid API Key is configured (`.env` file)
2. API Key has sufficient quota
3. Network connection is normal

When API Key is not configured, system uses templates to generate mock reports, content based on statistical data rather than LLM generation.

### Performance Issues

**Q: Large data volume (100,000+ records) analysis is slow?**
A: System has built-in automatic sampling. When data exceeds 50,000 records, it automatically samples to 20,000 for analysis. To adjust, modify `large_dataset_threshold` and `max_sample_size` parameters in `ProfilerConfig`.

## Data Description

### Operation Log Format (his_operations.csv)

| Field | Description |
|------|-------------|
| doctor_id | Doctor ID |
| operation_type | Operation type |
| timestamp | Operation time |
| patient_id | Patient ID (optional) |
| dept_id | Department ID (optional) |

### Supported Operation Types

- `order_create`: Order creation
- `progress_note`: Progress note
- `consult_response`: Consultation response
- `discharge_summary`: Discharge summary

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
