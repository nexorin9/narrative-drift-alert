# 医嘱-病程记录叙事漂移警报器

> Cross-system Narrative Drift Alert for Medical Orders vs. Progress Notes

## 项目简介

本工具对比 HIS（医院信息系统）医嘱数据与电子病历（EMR）病程记录文本，自动检测医生「说一套做一套」的叙事漂移——即意图描述与实际医嘱不一致的情况，并生成漂移告警报告。

帮助医务科和质控科发现跨系统数据不一致的医疗风险，及时核查与纠正。

## 核心功能

- **跨系统数据对齐**：将 HIS 医嘱数据与 EMR 病程记录按患者维度进行时间窗口对齐
- **治疗意图提取**：从病程记录文本中提取医生的治疗意图描述（LLM 驱动）
- **漂移检测**：比对意图描述与实际医嘱，检测多种漂移类型：
  - 药物变更漂移（记录说继续用药但实际改了药）
  - 手术/检查遗漏漂移（记录提及但无对应医嘱）
  - 剂量漂移（记录剂量与实际不符）
  - 时间矛盾（记录说手术但无手术医嘱）
- **告警报告生成**：输出可读性高的漂移告警报告，含患者信息、医生信息、漂移类型、严重程度、差异描述、建议操作
- **可视化分析**：生成漂移分布热图、漂移类型饼图、科室漂移排名表

## 技术栈

- **Python**：数据处理、LLM 意图提取、漂移检测引擎
- **TypeScript/Node.js**：CLI 交互界面
- **LLM**：DeepSeek / OpenAI 兼容 API（意图提取与报告生成）

## 快速开始

### 环境要求

- Python 3.9+
- Node.js 18+
- LLM API Key（支持 OpenAI 兼容接口）

### 安装

```bash
# 克隆项目
git clone <repository-url>
cd narrative-drift-alert

# 安装 Python 依赖
pip install -r requirements.txt

# 安装 Node.js 依赖
npm install

# 配置 API Key
cp .env.example .env
# 编辑 .env 填入您的 API Key
```

### 使用方法

#### 命令行分析

```bash
# 使用模拟数据演示
npm run demo

# 分析真实数据
npm run analyze -- --orders data/orders.csv --notes data/notes.csv --output reports/

# 生成报告
npm run report -- --input drift_cases.json --format txt
```

#### Python 模块调用

```python
from src.main_pipeline import run_analysis

run_analysis(
    orders_path="data/orders.csv",
    notes_path="data/notes.csv",
    output_path="reports/drift_report.json",
    use_llm=True
)
```

## CLI 命令参考

### analyze - 分析医嘱与病程记录漂移

```bash
node dist/cli.js analyze [options]
```

**选项：**
| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-o, --orders <path>` | 医嘱数据文件路径（CSV/JSON） | 必需 |
| `-n, --notes <path>` | 病程记录文件路径（CSV/JSON/TXT） | 必需 |
| `-d, --department <name>` | 按科室过滤分析 | 全部科室 |
| `-h, --hospital <name>` | 按院区过滤分析 | 全部院区 |
| `-w, --time-window <days>` | 时间窗口天数 | 7 |
| `-f, --format <type>` | 输出格式（json/txt/both） | json |
| `-o, --output <path>` | 输出目录路径 | drift_report/ |
| `-v, --verbose` | 显示详细进度 | false |

**示例：**
```bash
# 分析单科室数据
node dist/cli.js analyze -o data/orders.csv -n data/progress_notes.csv -d 心内科

# 全院区分析并输出双格式
node dist/cli.js analyze -o data/orders.csv -n data/progress_notes.csv -f both -v

# 指定时间窗口
node dist/cli.js analyze -o data/orders.csv -n data/progress_notes.csv -w 14
```

### demo - 使用模拟数据演示

```bash
node dist/cli.js demo [options]
```

**选项：**
| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-p, --patients <count>` | 生成患者数量 | 30 |
| `-o, --output <path>` | 输出目录路径 | drift_report/ |
| `-v, --verbose` | 显示详细进度 | false |

**示例：**
```bash
# 运行默认演示（30患者）
node dist/cli.js demo

# 生成50患者数据
node dist/cli.js demo -p 50 -v
```

### report - 格式化已有漂移报告

```bash
node dist/cli.js report [options]
```

**选项：**
| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-i, --input <path>` | 输入的漂移报告JSON文件 | 必需 |
| `-f, --format <type>` | 输出格式（json/txt/both） | txt |
| `-o, --output <path>` | 输出文件路径 | 控制台输出 |

**示例：**
```bash
# 格式化输出到控制台
node dist/cli.js report -i drift_report/drift_report_20260326.json

# 导出为JSON
node dist/cli.js report -i drift_report/drift_report_20260326.json -f json -o output.json
```

### annotate - 交互式标注漂移案例

```bash
node dist/cli.js annotate [options]
```

**选项：**
| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-i, --input <path>` | 输入的漂移报告JSON文件 | 必需 |
| `-o, --output <path>` | 标注结果输出路径 | annotations.json |
| `-b, --batch-size <count>` | 每批处理案例数 | 10 |

**示例：**
```bash
# 交互式标注（每批10个）
node dist/cli.js annotate -i drift_report/drift_report_20260326.json

# 自定义输出路径和批量大小
node dist/cli.js annotate -i drift_report/drift_report_20260326.json -o my_annotations.json -b 20
```

## 项目结构

```
narrative-drift-alert/
├── bin/
│   └── cli.ts              # TypeScript CLI 入口
├── src/
│   ├── __init__.py         # 模块初始化
│   ├── models.py           # 数据模型定义（Pydantic）
│   ├── data_generator.py   # 模拟数据生成器
│   ├── order_loader.py     # HIS 医嘱数据读取
│   ├── note_loader.py      # 病程记录文本读取
│   ├── alignment_engine.py # 患者维度数据对齐引擎
│   ├── intent_extractor.py # LLM 意图提取模块
│   ├── drift_detector.py   # 漂移检测引擎
│   ├── report_generator.py # 告警报告生成
│   ├── visualizer.py       # 可视化输出（matplotlib）
│   ├── annotation_tool.py  # 漂移标注工具
│   ├── rule_based_intent_parser.py  # 规则引擎降级方案
│   ├── config.py           # 配置文件（LLM/规则引擎/对齐参数）
│   └── main_pipeline.py    # 主分析流程
├── tests/                  # 测试代码
│   ├── Python 测试 (pytest)
│   └── Node.js 测试 (jest)
├── data/                   # 数据目录
├── drift_report/           # 漂移报告输出目录
├── README.md
├── .gitignore
├── .env.example
├── requirements.txt
└── package.json
```

## 输出报告格式

### JSON 报告结构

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

### 漂移类型说明

| 类型 | 说明 | 严重程度提示 |
|------|------|-------------|
| `drug_change` | 药物变更（药物种类改变） | 通常 HIGH |
| `drug_dose_change` | 药物剂量变化 | 通常 MEDIUM |
| `exam_missed` | 检查遗漏（提及但无医嘱） | 通常 HIGH |
| `surgery_missed` | 手术遗漏（计划手术但无医嘱） | 通常 HIGH |
| `omission` | 关键医嘱遗漏 | HIGH/MEDIUM |
| `time_conflict` | 时间矛盾（时间线冲突） | 通常 LOW |

### 严重程度定义

| 级别 | 说明 | 处理建议 |
|------|------|---------|
| `HIGH` | 重大用药/手术偏差，可能影响患者安全 | 需当日核查 |
| `MEDIUM` | 中等偏差，需进一步确认 | 3日内核查 |
| `LOW` | 轻微不一致，可能是记录误差 | 定期核查 |

### 输出文件

| 文件 | 说明 |
|------|------|
| `drift_report_YYYYMMDD_HHMMSS.json` | 完整漂移报告（JSON格式） |
| `drift_report_YYYYMMDD_HHMMSS.txt` | 人类可读报告（TXT格式） |
| `summary_charts/` | 可视化图表目录 |
| `drift_type_pie.png` | 漂移类型分布饼图 |
| `severity_pie.png` | 严重程度分布饼图 |
| `department_ranking.png` | 科室漂移排名柱状图 |
| `type_severity_heatmap.png` | 漂移类型×严重程度热力图 |
| `patient_timeline_*.png` | 患者时间线漂移标注图 |
| `drift_report.html` | HTML 可视化报告 |

## 适用场景

- **医务科**：监控全院跨系统数据一致性，发现潜在医疗风险
- **质控科**：作为病历质控的补充，发现「记录与执行」不符的情况
- **信息科**：辅助接口问题排查，发现数据同步异常
- **医保办**：发现大额检查/用药记录与病程不符的情况

## 常见问题

**Q: LLM API 不可用时怎么办？**
A: 工具内置规则引擎降级方案，当 LLM 调用失败时自动切换到基于关键词和正则的规则检测。

**Q: 支持哪些数据格式？**
A: 医嘱数据支持 CSV/JSON；病程记录支持 CSV/JSON/TXT。

**Q: 如何处理大批量数据？**
A: 建议分批次处理，每批次不超过 500 名患者的数据。

## 免责声明

本工具仅作为辅助核查用途，最终医疗决策和病历真实性认定须由医务人员和有权机构做出。工具检测结果不构成医疗建议或法律证据。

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
