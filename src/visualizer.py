"""
漂移可视化输出模块
生成漂移分布热图、漂移类型饼图、科室漂移排名表等可视化报告
"""

import os
from datetime import datetime
from typing import Optional

from .models import DriftReport


# 可视化异常类
class VisualizerError(Exception):
    """可视化模块异常"""
    pass


# 中文标签映射
DRIFT_TYPE_LABELS = {
    "drug_change": "药物变更",
    "drug_dose_change": "剂量变更",
    "exam_missed": "检查遗漏",
    "surgery_missed": "手术遗漏",
    "time_conflict": "时间矛盾",
    "omission": "医嘱遗漏",
    "content_conflict": "内容冲突",
}

SEVERITY_LABELS = {
    "high": "高风险",
    "medium": "中风险",
    "low": "低风险",
}

# 颜色配置
DRIFT_TYPE_COLORS = {
    "drug_change": "#e74c3c",
    "drug_dose_change": "#f39c12",
    "exam_missed": "#3498db",
    "surgery_missed": "#9b59b6",
    "time_conflict": "#1abc9c",
    "omission": "#e67e22",
    "content_conflict": "#95a5a6",
}

SEVERITY_COLORS = {
    "high": "#e74c3c",
    "medium": "#f39c12",
    "low": "#2ecc71",
}


def generate_summary_statistics(drift_report: DriftReport) -> dict:
    """
    生成汇总统计数据

    Args:
        drift_report: 漂移报告

    Returns:
        包含汇总统计的字典
    """
    total = drift_report.total_drift_cases
    if total == 0:
        return {
            "total_drifts": 0,
            "high_risk_rate": 0.0,
            "medium_risk_rate": 0.0,
            "low_risk_rate": 0.0,
            "most_common_drift_type": "无",
            "total_patients": drift_report.total_patients,
            "drift_rate": 0.0,
        }

    severity_counts = drift_report.drift_by_severity
    high_count = severity_counts.get("high", 0)
    medium_count = severity_counts.get("medium", 0)
    low_count = severity_counts.get("low", 0)

    type_counts = drift_report.drift_by_type
    most_common_type = max(type_counts, key=type_counts.get) if type_counts else "无"

    patients_with_drift = len(set(c.drift_time for c in drift_report.drift_cases))
    total_patients = drift_report.total_patients
    drift_rate = (patients_with_drift / total_patients * 100) if total_patients > 0 else 0

    return {
        "total_drifts": total,
        "high_risk_rate": round(high_count / total * 100, 1),
        "medium_risk_rate": round(medium_count / total * 100, 1),
        "low_risk_rate": round(low_count / total * 100, 1),
        "most_common_drift_type": DRIFT_TYPE_LABELS.get(most_common_type, most_common_type),
        "total_patients": total_patients,
        "drift_rate": round(drift_rate, 1),
        "patients_with_drift": patients_with_drift,
    }


def generate_drift_type_pie_chart(drift_report: DriftReport, output_path: str) -> str:
    """
    生成漂移类型分布饼图

    Args:
        drift_report: 漂移报告
        output_path: 输出文件路径

    Returns:
        保存的文件路径
    """
    try:
        import matplotlib
        matplotlib.use('Agg')  # 非交互式后端
        import matplotlib.pyplot as plt
    except ImportError:
        raise VisualizerError("需要安装 matplotlib: pip install matplotlib")

    type_counts = drift_report.drift_by_type
    if not type_counts:
        raise VisualizerError("没有漂移数据可供可视化")

    # 准备数据
    labels = [DRIFT_TYPE_LABELS.get(k, k) for k in type_counts.keys()]
    sizes = list(type_counts.values())
    colors = [DRIFT_TYPE_COLORS.get(k, "#95a5a6") for k in type_counts.keys()]

    # 创建图形
    fig, ax = plt.subplots(figsize=(10, 8))
    wedges, texts, autotexts = ax.pie(
        sizes,
        labels=labels,
        colors=colors,
        autopct='%1.1f%%',
        startangle=90,
        textprops={'fontsize': 11}
    )

    # 设置标题
    ax.set_title('漂移类型分布', fontsize=16, fontweight='bold', pad=20)

    # 添加图例
    ax.legend(wedges, [f"{label} ({size})" for label, size in zip(labels, sizes)],
              title="漂移类型",
              loc="center left",
              bbox_to_anchor=(1, 0, 0.5, 1))

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_path


def generate_severity_pie_chart(drift_report: DriftReport, output_path: str) -> str:
    """
    生成严重程度分布饼图

    Args:
        drift_report: 漂移报告
        output_path: 输出文件路径

    Returns:
        保存的文件路径
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        raise VisualizerError("需要安装 matplotlib: pip install matplotlib")

    severity_counts = drift_report.drift_by_severity
    if not severity_counts:
        raise VisualizerError("没有漂移数据可供可视化")

    # 排序：high, medium, low
    ordered_severities = ["high", "medium", "low"]
    labels = [SEVERITY_LABELS[s] for s in ordered_severities if s in severity_counts]
    sizes = [severity_counts[s] for s in ordered_severities if s in severity_counts]
    colors = [SEVERITY_COLORS[s] for s in ordered_severities if s in severity_counts]

    fig, ax = plt.subplots(figsize=(8, 6))
    wedges, texts, autotexts = ax.pie(
        sizes,
        labels=labels,
        colors=colors,
        autopct='%1.1f%%',
        startangle=90,
        textprops={'fontsize': 12}
    )

    ax.set_title('漂移严重程度分布', fontsize=14, fontweight='bold', pad=20)

    ax.legend(wedges, [f"{label} ({size})" for label, size in zip(labels, sizes)],
              title="严重程度",
              loc="center left",
              bbox_to_anchor=(1, 0, 0.5, 1))

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_path


def generate_department_drift_ranking(drift_report: DriftReport, output_path: str, top_n: int = 10) -> str:
    """
    生成科室漂移排名柱状图

    Args:
        drift_report: 漂移报告
        output_path: 输出文件路径
        top_n: 显示前 N 个科室

    Returns:
        保存的文件路径
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        raise VisualizerError("需要安装 matplotlib: pip install matplotlib")

    # 按科室统计漂移数量（优先使用department字段，否则用doctor_id）
    dept_counts: dict[str, int] = {}
    for case in drift_report.drift_cases:
        dept_name = case.department if case.department else case.doctor_id
        dept_counts[dept_name] = dept_counts.get(dept_name, 0) + 1

    if not dept_counts:
        raise VisualizerError("没有漂移数据可供可视化")

    # 排序并取前 N 个
    sorted_depts = sorted(dept_counts.items(), key=lambda x: x[1], reverse=True)[:top_n]
    dept_names = [d[0] for d in sorted_depts]
    counts = [d[1] for d in sorted_depts]

    # 创建图形
    fig, ax = plt.subplots(figsize=(12, 6))

    # 使用渐变色
    colors = [plt.cm.Blues(0.4 + 0.6 * (i / len(dept_names))) for i in range(len(dept_names))]

    bars = ax.bar(range(len(dept_names)), counts, color=colors)

    # 设置标签
    ax.set_xticks(range(len(dept_names)))
    ax.set_xticklabels(dept_names, rotation=45, ha='right', fontsize=10)
    ax.set_xlabel('科室/医生', fontsize=12)
    ax.set_ylabel('漂移案例数', fontsize=12)
    ax.set_title(f'科室漂移排名 Top {len(dept_names)}', fontsize=14, fontweight='bold')

    # 在柱子上显示数值
    for bar, count in zip(bars, counts):
        height = bar.get_height()
        ax.annotate(f'{count}',
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha='center', va='bottom', fontsize=10)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_path


def generate_hospital_comparison(drift_report: DriftReport, output_path: str) -> str:
    """
    生成院区漂移对比柱状图

    Args:
        drift_report: 漂移报告
        output_path: 输出文件路径

    Returns:
        保存的文件路径
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        raise VisualizerError("需要安装 matplotlib: pip install matplotlib")

    # 按院区统计漂移数量
    hospital_counts: dict[str, int] = {}
    for case in drift_report.drift_cases:
        if case.hospital:
            hospital_counts[case.hospital] = hospital_counts.get(case.hospital, 0) + 1

    if not hospital_counts:
        raise VisualizerError("没有院区数据可供可视化")

    # 排序
    sorted_hospitals = sorted(hospital_counts.items(), key=lambda x: x[1], reverse=True)
    hospital_names = [h[0] for h in sorted_hospitals]
    counts = [h[1] for h in sorted_hospitals]

    # 创建图形
    fig, ax = plt.subplots(figsize=(10, 6))

    # 使用渐变色
    colors = [plt.cm.Greens(0.4 + 0.6 * (i / len(hospital_names))) for i in range(len(hospital_names))]

    bars = ax.bar(range(len(hospital_names)), counts, color=colors)

    # 设置标签
    ax.set_xticks(range(len(hospital_names)))
    ax.set_xticklabels(hospital_names, rotation=0, fontsize=11)
    ax.set_xlabel('院区', fontsize=12)
    ax.set_ylabel('漂移案例数', fontsize=12)
    ax.set_title('院区漂移分布对比', fontsize=14, fontweight='bold')

    # 在柱子上显示数值
    for bar, count in zip(bars, counts):
        height = bar.get_height()
        ax.annotate(f'{count}',
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha='center', va='bottom', fontsize=11)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_path


def generate_department_hospital_heatmap(drift_report: DriftReport, output_path: str) -> str:
    """
    生成科室×院区漂移热力图

    Args:
        drift_report: 漂移报告
        output_path: 输出文件路径

    Returns:
        保存的文件路径
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        raise VisualizerError("需要安装 matplotlib 和 numpy")

    # 构建科室×院区矩阵
    departments = set()
    hospitals = set()
    for case in drift_report.drift_cases:
        if case.department:
            departments.add(case.department)
        if case.hospital:
            hospitals.add(case.hospital)

    if not departments or not hospitals:
        raise VisualizerError("没有科室或院区数据可供可视化")

    departments = sorted(departments)
    hospitals = sorted(hospitals)

    matrix = np.zeros((len(hospitals), len(departments)))
    for case in drift_report.drift_cases:
        if case.department and case.hospital:
            dept_idx = departments.index(case.department)
            hosp_idx = hospitals.index(case.hospital)
            matrix[hosp_idx, dept_idx] += 1

    if matrix.sum() == 0:
        raise VisualizerError("没有漂移数据可供可视化")

    # 创建热力图
    fig, ax = plt.subplots(figsize=(14, 6))

    im = ax.imshow(matrix, cmap='Blues', aspect='auto')

    # 设置标签
    ax.set_xticks(range(len(departments)))
    ax.set_xticklabels(departments, rotation=45, ha='right')
    ax.set_yticks(range(len(hospitals)))
    ax.set_yticklabels(hospitals)

    # 在格子中显示数值
    for i in range(len(hospitals)):
        for j in range(len(departments)):
            if matrix[i, j] > 0:
                ax.text(j, i, int(matrix[i, j]),
                        ha="center", va="center", color="black" if matrix[i, j] < matrix.max() / 2 else "white",
                        fontsize=10)

    ax.set_title('科室×院区漂移分布热力图', fontsize=14, fontweight='bold')
    plt.colorbar(im, ax=ax, label='案例数量')

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_path


def generate_drift_type_severity_heatmap(drift_report: DriftReport, output_path: str) -> str:
    """
    生成漂移类型×严重程度的热力图

    Args:
        drift_report: 漂移报告
        output_path: 输出文件路径

    Returns:
        保存的文件路径
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        raise VisualizerError("需要安装 matplotlib 和 numpy")

    # 构建类型×严重程度的矩阵
    drift_types = list(DRIFT_TYPE_LABELS.keys())
    severities = ["high", "medium", "low"]

    # 统计
    matrix = np.zeros((len(severities), len(drift_types)))
    for case in drift_report.drift_cases:
        drift_type = case.drift_type.value if hasattr(case.drift_type, 'value') else str(case.drift_type)
        severity = case.severity.value if hasattr(case.severity, 'value') else str(case.severity)
        if drift_type in drift_types and severity in severities:
            row = severities.index(severity)
            col = drift_types.index(drift_type)
            matrix[row, col] += 1

    # 如果全是0，抛出异常
    if matrix.sum() == 0:
        raise VisualizerError("没有漂移数据可供可视化")

    # 创建热力图
    fig, ax = plt.subplots(figsize=(14, 6))

    im = ax.imshow(matrix, cmap='YlOrRd', aspect='auto')

    # 设置标签
    ax.set_xticks(range(len(drift_types)))
    ax.set_xticklabels([DRIFT_TYPE_LABELS.get(d, d) for d in drift_types], rotation=30, ha='right')
    ax.set_yticks(range(len(severities)))
    ax.set_yticklabels([SEVERITY_LABELS[s] for s in severities])

    # 在格子中显示数值
    for i in range(len(severities)):
        for j in range(len(drift_types)):
            if matrix[i, j] > 0:
                ax.text(j, i, int(matrix[i, j]),
                        ha="center", va="center", color="black" if matrix[i, j] < matrix.max() / 2 else "white",
                              fontsize=11)

    ax.set_title('漂移类型×严重程度分布热力图', fontsize=14, fontweight='bold')
    plt.colorbar(im, ax=ax, label='案例数量')

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_path


def generate_patient_timeline(drift_report: DriftReport, output_path: str, patient_id: Optional[str] = None) -> str:
    """
    生成患者时间线漂移标注图

    Args:
        drift_report: 漂移报告
        output_path: 输出文件路径
        patient_id: 如果指定，只显示该患者的时间线；否则选择漂移最多的患者

    Returns:
        保存的文件路径
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
    except ImportError:
        raise VisualizerError("需要安装 matplotlib: pip install matplotlib")

    # 选择要展示的患者
    if patient_id:
        patient_cases = [c for c in drift_report.drift_cases if c.patient_id == patient_id]
        if not patient_cases:
            raise VisualizerError(f"患者 {patient_id} 没有漂移记录")
    else:
        # 选择漂移最多的患者
        patient_counts: dict[str, int] = {}
        for case in drift_report.drift_cases:
            patient_counts[case.patient_id] = patient_counts.get(case.patient_id, 0) + 1
        if not patient_counts:
            raise VisualizerError("没有漂移数据可供可视化")
        patient_id = max(patient_counts, key=patient_counts.get)
        patient_cases = [c for c in drift_report.drift_cases if c.patient_id == patient_id]

    # 按时间排序
    patient_cases.sort(key=lambda c: c.drift_time)

    # 创建时间线
    fig, ax = plt.subplots(figsize=(14, 8))

    # 时间点
    times = [c.drift_time for c in patient_cases]
    y_positions = list(range(len(times)))

    # 绘制时间线
    ax.scatter(times, y_positions, s=100, c='steelblue', zorder=2)

    # 绘制连接线
    if len(times) > 1:
        ax.plot([times[0], times[-1]], [0, len(times) - 1], 'k--', alpha=0.2, zorder=1)

    # 设置Y轴标签（漂移类型）
    drift_type_labels = [f"{DRIFT_TYPE_LABELS.get(c.drift_type.value if hasattr(c.drift_type, 'value') else str(c.drift_type), '未知')} - {SEVERITY_LABELS.get(c.severity.value if hasattr(c.severity, 'value') else str(c.severity), '未知')}" for c in patient_cases]
    ax.set_yticks(y_positions)
    ax.set_yticklabels(drift_type_labels, fontsize=10)

    # 颜色标注严重程度
    for i, case in enumerate(patient_cases):
        severity = case.severity.value if hasattr(case.severity, 'value') else str(case.severity)
        color = SEVERITY_COLORS.get(severity, '#95a5a6')
        ax.scatter([case.drift_time], [i], s=200, c=color, zorder=3, edgecolors='white', linewidth=2)

    # 图例
    legend_elements = [
        mpatches.Patch(color=SEVERITY_COLORS['high'], label='高风险'),
        mpatches.Patch(color=SEVERITY_COLORS['medium'], label='中风险'),
        mpatches.Patch(color=SEVERITY_COLORS['low'], label='低风险'),
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=10)

    ax.set_xlabel('时间', fontsize=12)
    ax.set_ylabel('漂移事件', fontsize=12)
    ax.set_title(f'患者 {patient_id} 漂移时间线', fontsize=14, fontweight='bold')
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    return output_path


def generate_summary_charts(drift_report: DriftReport, output_dir: str) -> dict:
    """
    生成所有汇总统计图

    Args:
        drift_report: 漂移报告
        output_dir: 输出目录

    Returns:
        包含所有图表文件路径的字典
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    chart_paths = {}

    # 1. 漂移类型分布饼图
    try:
        pie_path = os.path.join(output_dir, "drift_type_distribution.png")
        generate_drift_type_pie_chart(drift_report, pie_path)
        chart_paths["drift_type_pie"] = pie_path
    except VisualizerError as e:
        chart_paths["drift_type_pie"] = None
        chart_paths["drift_type_pie_error"] = str(e)

    # 2. 严重程度分布饼图
    try:
        sev_path = os.path.join(output_dir, "severity_distribution.png")
        generate_severity_pie_chart(drift_report, sev_path)
        chart_paths["severity_pie"] = sev_path
    except VisualizerError as e:
        chart_paths["severity_pie"] = None
        chart_paths["severity_pie_error"] = str(e)

    # 3. 科室漂移排名柱状图
    try:
        dept_path = os.path.join(output_dir, "department_ranking.png")
        generate_department_drift_ranking(drift_report, dept_path)
        chart_paths["department_ranking"] = dept_path
    except VisualizerError as e:
        chart_paths["department_ranking"] = None
        chart_paths["department_ranking_error"] = str(e)

    # 4. 类型×严重程度热力图
    try:
        heatmap_path = os.path.join(output_dir, "type_severity_heatmap.png")
        generate_drift_type_severity_heatmap(drift_report, heatmap_path)
        chart_paths["type_severity_heatmap"] = heatmap_path
    except VisualizerError as e:
        chart_paths["type_severity_heatmap"] = None
        chart_paths["heatmap_error"] = str(e)

    # 5. 患者时间线图
    try:
        timeline_path = os.path.join(output_dir, "patient_timeline.png")
        generate_patient_timeline(drift_report, timeline_path)
        chart_paths["patient_timeline"] = timeline_path
    except VisualizerError as e:
        chart_paths["patient_timeline"] = None
        chart_paths["timeline_error"] = str(e)

    # 6. 院区对比柱状图
    try:
        hospital_path = os.path.join(output_dir, "hospital_comparison.png")
        generate_hospital_comparison(drift_report, hospital_path)
        chart_paths["hospital_comparison"] = hospital_path
    except VisualizerError as e:
        chart_paths["hospital_comparison"] = None
        chart_paths["hospital_comparison_error"] = str(e)

    # 7. 科室×院区热力图
    try:
        dept_hosp_path = os.path.join(output_dir, "department_hospital_heatmap.png")
        generate_department_hospital_heatmap(drift_report, dept_hosp_path)
        chart_paths["department_hospital_heatmap"] = dept_hosp_path
    except VisualizerError as e:
        chart_paths["department_hospital_heatmap"] = None
        chart_paths["dept_hosp_heatmap_error"] = str(e)

    return chart_paths


def generate_html_report(drift_report: DriftReport, chart_paths: dict, output_path: str) -> str:
    """
    生成 HTML 可视化报告

    Args:
        drift_report: 漂移报告
        chart_paths: 图表文件路径字典
        output_path: 输出 HTML 文件路径

    Returns:
        保存的文件路径
    """
    # 生成统计摘要
    stats = generate_summary_statistics(drift_report)

    # 构建 HTML
    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医嘱-病程记录叙事漂移分析报告</title>
    <style>
        body {{
            font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f7fa;
        }}
        .header {{
            background: linear-gradient(135deg, #3498db, #8e44ad);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .header h1 {{
            margin: 0 0 10px 0;
            font-size: 28px;
        }}
        .header p {{
            margin: 0;
            opacity: 0.9;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .stat-card {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            text-align: center;
        }}
        .stat-card .value {{
            font-size: 36px;
            font-weight: bold;
            color: #3498db;
        }}
        .stat-card .label {{
            color: #7f8c8d;
            font-size: 14px;
            margin-top: 5px;
        }}
        .chart-section {{
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            margin-bottom: 30px;
        }}
        .chart-section h2 {{
            margin-top: 0;
            color: #2c3e50;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }}
        .chart-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 20px;
        }}
        .chart-item {{
            text-align: center;
        }}
        .chart-item img {{
            max-width: 100%;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .chart-item .caption {{
            color: #7f8c8d;
            font-size: 12px;
            margin-top: 8px;
        }}
        .severity-distribution {{
            display: flex;
            justify-content: center;
            gap: 30px;
            padding: 20px;
        }}
        .severity-item {{
            text-align: center;
        }}
        .severity-item .count {{
            font-size: 28px;
            font-weight: bold;
        }}
        .severity-item.high {{ color: #e74c3c; }}
        .severity-item.medium {{ color: #f39c12; }}
        .severity-item.low {{ color: #2ecc71; }}
        .footer {{
            text-align: center;
            color: #7f8c8d;
            padding: 20px;
            font-size: 12px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>医嘱-病程记录叙事漂移分析报告</h1>
        <p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
    </div>

    <div class="stats-grid">
        <div class="stat-card">
            <div class="value">{stats['total_drifts']}</div>
            <div class="label">漂移案例总数</div>
        </div>
        <div class="stat-card">
            <div class="value">{stats['total_patients']}</div>
            <div class="label">分析患者数</div>
        </div>
        <div class="stat-card">
            <div class="value">{stats['drift_rate']}%</div>
            <div class="label">漂移检出率</div>
        </div>
        <div class="stat-card">
            <div class="value">{stats['most_common_drift_type']}</div>
            <div class="label">最常见漂移类型</div>
        </div>
    </div>

    <div class="severity-distribution">
        <div class="severity-item high">
            <div class="count">{stats['high_risk_rate']}%</div>
            <div>高风险</div>
        </div>
        <div class="severity-item medium">
            <div class="count">{stats['medium_risk_rate']}%</div>
            <div>中风险</div>
        </div>
        <div class="severity-item low">
            <div class="count">{stats['low_risk_rate']}%</div>
            <div>低风险</div>
        </div>
    </div>

    <div class="chart-section">
        <h2>漂移类型分布</h2>
        <div class="chart-grid">
"""

    # 添加图表
    if chart_paths.get("drift_type_pie"):
        html_content += f"""
            <div class="chart-item">
                <img src="{os.path.basename(chart_paths['drift_type_pie'])}" alt="漂移类型分布">
                <div class="caption">图1: 漂移类型分布饼图</div>
            </div>
"""
    if chart_paths.get("severity_pie"):
        html_content += f"""
            <div class="chart-item">
                <img src="{os.path.basename(chart_paths['severity_pie'])}" alt="严重程度分布">
                <div class="caption">图2: 严重程度分布饼图</div>
            </div>
"""

    html_content += """
        </div>
    </div>
"""

    # 科室排名和热力图
    html_content += """
    <div class="chart-section">
        <h2>科室漂移排名</h2>
        <div class="chart-grid">
"""

    if chart_paths.get("department_ranking"):
        html_content += f"""
            <div class="chart-item">
                <img src="{os.path.basename(chart_paths['department_ranking'])}" alt="科室排名">
                <div class="caption">图3: 科室漂移排名</div>
            </div>
"""

    if chart_paths.get("type_severity_heatmap"):
        html_content += f"""
            <div class="chart-item">
                <img src="{os.path.basename(chart_paths['type_severity_heatmap'])}" alt="类型严重程度热力图">
                <div class="caption">图4: 漂移类型×严重程度热力图</div>
            </div>
"""

    html_content += """
        </div>
    </div>
"""

    # 患者时间线
    if chart_paths.get("patient_timeline"):
        html_content += f"""
    <div class="chart-section">
        <h2>典型患者漂移时间线</h2>
        <div class="chart-item">
            <img src="{os.path.basename(chart_paths['patient_timeline'])}" alt="患者时间线">
            <div class="caption">图5: 典型患者漂移时间线</div>
        </div>
    </div>
"""

    html_content += """
    <div class="footer">
        <p>医嘱-病程记录叙事漂移警报器 | Narrative Drift Alert System</p>
        <p>本报告由系统自动生成，仅供内部质控参考</p>
    </div>
</body>
</html>
"""

    # 确保输出目录存在
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    return output_path


class Visualizer:
    """可视化器类"""

    def __init__(self, output_dir: str = "visualization"):
        """
        初始化可视化器

        Args:
            output_dir: 输出目录
        """
        self.output_dir = output_dir
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

    def generate_charts(self, drift_report: DriftReport) -> dict:
        """
        生成所有图表

        Args:
            drift_report: 漂移报告

        Returns:
            图表路径字典
        """
        return generate_summary_charts(drift_report, self.output_dir)

    def generate_html(self, drift_report: DriftReport, chart_paths: dict, output_path: str) -> str:
        """
        生成 HTML 报告

        Args:
            drift_report: 漂移报告
            chart_paths: 图表路径字典
            output_path: HTML 输出路径

        Returns:
            HTML 文件路径
        """
        return generate_html_report(drift_report, chart_paths, output_path)

    def generate_full_report(self, drift_report: DriftReport) -> dict:
        """
        生成完整的可视化报告（图表 + HTML）

        Args:
            drift_report: 漂移报告

        Returns:
            包含所有输出路径的字典
        """
        chart_paths = self.generate_charts(drift_report)

        html_path = os.path.join(self.output_dir, "drift_visualization_report.html")
        self.generate_html(drift_report, chart_paths, html_path)

        return {
            "charts": chart_paths,
            "html_report": html_path,
            "output_dir": self.output_dir,
        }


# 便捷函数
def visualize_drift_report(drift_report: DriftReport, output_dir: str = "visualization") -> dict:
    """
    便捷函数：生成完整可视化报告

    Args:
        drift_report: 漂移报告
        output_dir: 输出目录

    Returns:
        报告路径字典
    """
    visualizer = Visualizer(output_dir)
    return visualizer.generate_full_report(drift_report)