# Medical Order — Progress Note Narrative Drift Alert

> Cross-system Narrative Drift Alert for Medical Orders vs. Progress Notes

## Project Overview

This tool compares HIS (Hospital Information System) medical order data with EMR (Electronic Medical Record) progress note text, automatically detecting narrative drift — inconsistencies between stated intent and actual orders — and generates drift alert reports.

Helps medical affairs and quality control departments identify cross-system data inconsistency risks for timely investigation and correction.

## Core Features

- **Cross-system Data Alignment**: Aligns HIS order data with EMR progress notes by patient dimension using time-window matching
- **Treatment Intent Extraction**: Extracts physician treatment intent descriptions from progress note text (LLM-driven)
- **Drift Detection**: Compares stated intent against actual orders, detecting multiple drift types:
  - Drug change drift (progress note says continue medication but order was changed)
  - Surgery/exam omission drift (mentioned in notes but no corresponding order)
  - Dosage drift (recorded dosage doesn't match actual)
  - Time conflict (surgery noted but no surgical order)
- **Alert Report Generation**: Outputs highly readable drift alert reports with patient info, physician info, drift type, severity, discrepancy description, and suggested actions
- **Visualization Analysis**: Generates drift distribution heatmaps, drift type pie charts, department drift ranking tables

## Tech Stack

- **Python**: Data processing, LLM intent extraction, drift detection engine
- **TypeScript/Node.js**: CLI interactive interface
- **LLM**: DeepSeek / OpenAI compatible API (intent extraction and report generation)

## Quick Start

### Requirements

- Python 3.9+
- Node.js 18+
- LLM API Key (OpenAI-compatible interface)

### Installation

```bash
# Clone project
git clone <repository-url>
cd narrative-drift-alert

# Install Python dependencies
pip install -r requirements.txt

# Install Node.js dependencies
npm install

# Configure API Key
cp .env.example .env
# Edit .env and enter your API Key
```

### Usage

#### CLI Analysis

```bash
# Run demo with simulated data
npm run demo

# Analyze real data
npm run analyze -- --orders data/orders.csv --notes data/notes.csv --output reports/

# Generate report
npm run report -- --input drift_cases.json --format txt
```

#### Python Module

```python
from src.main_pipeline import run_analysis

run_analysis(
    orders_path="data/orders.csv",
    notes_path="data/notes.csv",
    output_path="reports/drift_report.json",
    use_llm=True
)
```

## CLI Command Reference

### analyze - Analyze Order vs. Progress Note Drift

```bash
node dist/cli.js analyze [options]
```

**Options:**
| Parameter | Description | Default |
|------|------|--------|
| `-o, --orders <path>` | Order data file path (CSV/JSON) | Required |
| `-n, --notes <path>` | Progress note file path (CSV/JSON/TXT) | Required |
| `-d, --department <name>` | Filter by department | All departments |
| `-h, --hospital <name>` | Filter by hospital campus | All campuses |
| `-w, --time-window <days>` | Time window in days | 7 |
| `-f, --format <type>` | Output format (json/txt/both) | json |
| `-o, --output <path>` | Output directory path | drift_report/ |
| `-v, --verbose` | Show detailed progress | false |

**Examples:**
```bash
# Analyze single department data
node dist/cli.js analyze -o data/orders.csv -n data/progress_notes.csv -d 心内科

# Full hospital analysis with dual format output
node dist/cli.js analyze -o data/orders.csv -n data/progress_notes.csv -f both -v

# Specify time window
node dist/cli.js analyze -o data/orders.csv -n data/progress_notes.csv -w 14
```

### demo - Demo with Simulated Data

```bash
node dist/cli.js demo [options]
```

**Options:**
| Parameter | Description | Default |
|------|------|--------|
| `-p, --patients <count>` | Number of patients to generate | 30 |
| `-o, --output <path>` | Output directory path | drift_report/ |
| `-v, --verbose` | Show detailed progress | false |

**Examples:**
```bash
# Run default demo (30 patients)
node dist/cli.js demo

# Generate 50 patients data
node dist/cli.js demo -p 50 -v
```

### report - Format Existing Drift Reports

```bash
node dist/cli.js report [options]
```

**Options:**
| Parameter | Description | Default |
|------|------|--------|
| `-i, --input <path>` | Input drift report JSON file | Required |
| `-f, --format <type>` | Output format (json/txt/both) | txt |
| `-o, --output <path>` | Output file path | Console output |

**Examples:**
```bash
# Format output to console
node dist/cli.js report -i drift_report/drift_report_20260326.json

# Export as JSON
node dist/cli.js report -i drift_report/drift_report_20260326.json -f json -o output.json
```

### annotate - Interactive Drift Case Annotation

```bash
node dist/cli.js annotate [options]
```

**Options:**
| Parameter | Description | Default |
|------|------|--------|
| `-i, --input <path>` | Input drift report JSON file | Required |
| `-o, --output <path>` | Annotation result output path | annotations.json |
| `-b, --batch-size <count>` | Number of cases per batch | 10 |

**Examples:**
```bash
# Interactive annotation (10 per batch)
node dist/cli.js annotate -i drift_report/drift_report_20260326.json

# Custom output path and batch size
node dist/cli.js annotate -i drift_report/drift_report_20260326.json -o my_annotations.json -b 20
```

## Project Structure

```
narrative-drift-alert/
├── bin/
│   └── cli.ts              # TypeScript CLI entry point
├── src/
│   ├── __init__.py         # Module initialization
│   ├── models.py           # Data model definitions (Pydantic)
│   ├── data_generator.py   # Simulated data generator
│   ├── order_loader.py     # HIS order data loader
│   ├── note_loader.py      # Progress note text loader
│   ├── alignment_engine.py # Patient-dimension data alignment engine
│   ├── intent_extractor.py # LLM intent extraction module
│   ├── drift_detector.py   # Drift detection engine
│   ├── report_generator.py # Alert report generation
│   ├── visualizer.py       # Visualization output (matplotlib)
│   ├── annotation_tool.py  # Drift annotation tool
│   ├── rule_based_intent_parser.py  # Rule engine fallback
│   ├── config.py           # Configuration file (LLM/rule engine/alignment params)
│   └── main_pipeline.py    # Main analysis pipeline
├── tests/                  # Test code
│   ├── Python tests (pytest)
│   └── Node.js tests (jest)
├── data/                   # Data directory
├── drift_report/           # Drift report output directory
├── README.md
├── .gitignore
├── .env.example
├── requirements.txt
└── package.json
```

## Output Report Format

### JSON Report Structure

```json
{
  "total_patients": 30,
  "total_drift_cases": 47,
  "drift_by_type": {
    "omission": 18,
    "exam_missed": 15,
    "drug_change": 8,
    "drug_dose_change": 4,
    "time_conflict": 2
  },
  "drift_by_severity": {
    "high": 12,
    "medium": 25,
    "low": 10
  },
  "drift_by_department": {
    "心内科": 15,
    "神经内科": 12,
    "呼吸内科": 10,
    "消化内科": 7,
    "内分泌科": 3
  },
  "drift_cases": [
    {
      "patient_id": "P001",
      "doctor_id": "D015",
      "department": "心内科",
      "hospital": "总院",
      "drift_time": "2026-03-15 14:30:00",
      "drift_type": "drug_change",
      "severity": "high",
      "claimed_intent": "继续使用阿司匹林 100mg QD 抗血小板治疗",
      "actual_orders": [
        {"time": "2026-03-15 08:00:00", "content": "阿司匹林 50mg QD", "status": "已执行"}
      ],
      "description": "病程记录描述继续使用阿司匹林 100mg，但实际医嘱为 50mg，剂量不符",
      "suggested_action": "请与管床医生确认实际用药方案，更正病程记录或调整医嘱"
    }
  ],
  "generated_at": "2026-03-26T10:30:00",
  "generation_time_seconds": 12.5
}
```

### Drift Type Definitions

| Type | Description | Severity Hint |
|------|------|-------------|
| `drug_change` | Drug change (drug type changed) | Usually HIGH |
| `drug_dose_change` | Drug dosage change | Usually MEDIUM |
| `exam_missed` | Exam omission (mentioned but no order) | Usually HIGH |
| `surgery_missed` | Surgery omission (planned but no order) | Usually HIGH |
| `omission` | Critical order omission | HIGH/MEDIUM |
| `time_conflict` | Time conflict (timeline conflict) | Usually LOW |

### Severity Definitions

| Level | Description | Action |
|------|------|---------|
| `HIGH` | Major medication/surgery deviation, may affect patient safety | Investigate same day |
| `MEDIUM` | Moderate deviation, needs further confirmation | Investigate within 3 days |
| `LOW` | Minor inconsistency, possibly recording error | Regular investigation |

### Output Files

| File | Description |
|------|------|
| `drift_report_YYYYMMDD_HHMMSS.json` | Complete drift report (JSON format) |
| `drift_report_YYYYMMDD_HHMMSS.txt` | Human-readable report (TXT format) |
| `summary_charts/` | Visualization charts directory |
| `drift_type_pie.png` | Drift type distribution pie chart |
| `severity_pie.png` | Severity distribution pie chart |
| `department_ranking.png` | Department drift ranking bar chart |
| `type_severity_heatmap.png` | Drift type × severity heatmap |
| `patient_timeline_*.png` | Patient timeline drift annotation chart |
| `drift_report.html` | HTML visualization report |

## Use Cases

- **Medical Affairs Department**: Monitor cross-system data consistency hospital-wide, identify potential medical risks
- **Quality Control Department**: Supplement medical record quality control, detect "documentation vs. execution" discrepancies
- **IT Department**: Assist with interface troubleshooting, detect data sync anomalies
- **Medical Insurance Office**: Detect large-value exam/medication record inconsistencies with progress notes

## FAQ

**Q: What to do when LLM API is unavailable?**
A: The tool has a built-in rule engine fallback. When LLM calls fail, it automatically switches to keyword and regex-based rule detection.

**Q: What data formats are supported?**
A: Order data supports CSV/JSON; progress notes support CSV/JSON/TXT.

**Q: How to handle large-scale data?**
A: Recommended batch size is no more than 500 patients per batch.

## Disclaimer

This tool is for auxiliary investigation purposes only. Final medical decisions and medical record authenticity determination must be made by medical personnel and authorized institutions. Tool detection results do not constitute medical advice or legal evidence.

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
