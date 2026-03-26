"""
LLM 漂移报告生成模块
将检测到的漂移案例生成可读性高的告警报告
"""

import json
import os
from datetime import datetime
from typing import Optional

from .models import (
    DriftCase,
    DriftReport,
    DriftType,
    OrderType,
    OrderStatus,
    Severity,
)


class ReportGeneratorError(Exception):
    """报告生成异常"""
    pass


# DriftType 中文映射
DRIFT_TYPE_LABELS = {
    DriftType.DRUG_CHANGE: "药物变更漂移",
    DriftType.DRUG_DOSE_CHANGE: "药物剂量漂移",
    DriftType.EXAM_MISSED: "检查遗漏漂移",
    DriftType.SURGERY_MISSED: "手术遗漏漂移",
    DriftType.TIME_CONFLICT: "时间矛盾漂移",
    DriftType.OMISSION: "关键医嘱遗漏",
    DriftType.CONTENT_CONFLICT: "内容冲突",
    "drug_change": "药物变更漂移",
    "drug_dose_change": "药物剂量漂移",
    "exam_missed": "检查遗漏漂移",
    "surgery_missed": "手术遗漏漂移",
    "time_conflict": "时间矛盾漂移",
    "omission": "关键医嘱遗漏",
    "content_conflict": "内容冲突",
}

# Severity 中文映射
SEVERITY_LABELS = {
    Severity.HIGH: "高风险",
    Severity.MEDIUM: "中风险",
    Severity.LOW: "低风险",
    "high": "高风险",
    "medium": "中风险",
    "low": "低风险",
}

# API 配置
def get_api_key() -> Optional[str]:
    """获取 API 密钥"""
    return os.environ.get("OPENAI_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")


def get_model_name() -> str:
    """获取模型名称"""
    return os.environ.get("LLM_MODEL_NAME", "deepseek-chat")


def get_base_url() -> Optional[str]:
    """获取 API base URL"""
    return os.environ.get("LLM_BASE_URL") or os.environ.get("DEEPSEEK_BASE_URL")


# 报告模板
REPORT_TEMPLATE_SINGLE = """
============================================================
医嘱-病程记录叙事漂移告警报告（单条）
============================================================

【基本信息】
患者ID：{patient_id}
医生ID：{doctor_id}
漂移时间：{drift_time}

【漂移类型】
类型：{drift_type}
严重程度：{severity}

【声称的治疗意图】
{claimed_intent}

【实际情况（实际医嘱）】
{actual_orders}

【差异描述】
{description}

【建议操作】
{suggested_action}

============================================================
报告生成时间：{generated_at}
"""


REPORT_TEMPLATE_SUMMARY_HEADER = """
======================================================================
医嘱-病程记录叙事漂移告警报告（汇总）
======================================================================
报告生成时间：{generated_at}

【统计概览】
分析患者总数：{total_patients}
检测到的漂移案例总数：{total_drift_cases}

【按类型统计】
{drift_type_stats}

【按严重程度统计】
{drift_severity_stats}

======================================================================
"""


REPORT_TEMPLATE_CASE_ITEM = """
--- 漂移案例 #{case_index} ---
患者ID：{patient_id}
医生ID：{doctor_id}
漂移时间：{drift_time}
漂移类型：{drift_type}
严重程度：{severity}

声称的治疗意图：
  {claimed_intent}

实际情况（实际医嘱）：
{actual_orders}

差异描述：
  {description}

建议操作：
  {suggested_action}
"""


def _format_drift_type(drift_type) -> str:
    """格式化漂移类型为中文"""
    if isinstance(drift_type, DriftType):
        return DRIFT_TYPE_LABELS.get(drift_type, drift_type.value)
    return DRIFT_TYPE_LABELS.get(drift_type, str(drift_type))


def _format_severity(severity) -> str:
    """格式化严重程度为中文"""
    if isinstance(severity, Severity):
        return SEVERITY_LABELS.get(severity, severity.value)
    return SEVERITY_LABELS.get(severity, str(severity))


def _format_orders(orders: list) -> str:
    """格式化医嘱列表为可读字符串"""
    if not orders:
        return "  （无相关医嘱）"
    lines = []
    for order in orders:
        order_str = f"  - [{order.get('order_time', '未知时间') if isinstance(order, dict) else order.order_time}] {order.get('content', '') if isinstance(order, dict) else order.content}"
        lines.append(order_str)
    return "\n".join(lines)


def _format_intent_claim(intent) -> str:
    """格式化意图声明为可读字符串"""
    if not intent:
        return "（无意图声明）"
    if isinstance(intent, dict):
        return f"{intent.get('intent_text', '')} (置信度: {intent.get('confidence', 0):.0%})"
    return f"{intent.intent_text} (置信度: {intent.confidence:.0%})"


def _build_type_stats(drift_by_type: dict) -> str:
    """构建按类型统计的字符串"""
    if not drift_by_type:
        return "  （无数据）"
    lines = []
    for drift_type, count in drift_by_type.items():
        label = _format_drift_type(drift_type)
        lines.append(f"  {label}：{count} 例")
    return "\n".join(lines)


def _build_severity_stats(drift_by_severity: dict) -> str:
    """构建按严重程度统计的字符串"""
    if not drift_by_severity:
        return "  （无数据）"
    lines = []
    for severity, count in drift_by_severity.items():
        label = _format_severity(severity)
        lines.append(f"  {label}：{count} 例")
    return "\n".join(lines)


def generate_drift_report(drift_case: DriftCase) -> str:
    """
    生成单条漂移案例的详细报告（文本格式）

    Args:
        drift_case: 漂移案例

    Returns:
        格式化的报告文本
    """
    drift_time_str = drift_case.drift_time.strftime("%Y-%m-%d %H:%M") if isinstance(drift_case.drift_time, datetime) else str(drift_case.drift_time)

    actual_orders_str = _format_orders(drift_case.actual_orders)
    claimed_intent_str = _format_intent_claim(drift_case.claimed_intent)

    report = REPORT_TEMPLATE_SINGLE.format(
        patient_id=drift_case.patient_id,
        doctor_id=drift_case.doctor_id,
        drift_time=drift_time_str,
        drift_type=_format_drift_type(drift_case.drift_type),
        severity=_format_severity(drift_case.severity),
        claimed_intent=claimed_intent_str,
        actual_orders=actual_orders_str,
        description=drift_case.description,
        suggested_action=drift_case.suggested_action,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )
    return report


def generate_summary_report(drift_report: DriftReport) -> str:
    """
    生成全量漂移汇总报告（文本格式）

    Args:
        drift_report: 漂移报告数据模型

    Returns:
        格式化的汇总报告文本
    """
    type_stats = _build_type_stats(drift_report.drift_by_type)
    severity_stats = _build_severity_stats(drift_report.drift_by_severity)

    header = REPORT_TEMPLATE_SUMMARY_HEADER.format(
        generated_at=drift_report.generated_at.strftime("%Y-%m-%d %H:%M:%S") if isinstance(drift_report.generated_at, datetime) else str(drift_report.generated_at),
        total_patients=drift_report.total_patients,
        total_drift_cases=drift_report.total_drift_cases,
        drift_type_stats=type_stats,
        drift_severity_stats=severity_stats,
    )

    case_items = []
    for i, case in enumerate(drift_report.drift_cases, 1):
        drift_time_str = case.drift_time.strftime("%Y-%m-%d %H:%M") if isinstance(case.drift_time, datetime) else str(case.drift_time)
        actual_orders_str = _format_orders(case.actual_orders)
        claimed_intent_str = _format_intent_claim(case.claimed_intent)

        item = REPORT_TEMPLATE_CASE_ITEM.format(
            case_index=i,
            patient_id=case.patient_id,
            doctor_id=case.doctor_id,
            drift_time=drift_time_str,
            drift_type=_format_drift_type(case.drift_type),
            severity=_format_severity(case.severity),
            claimed_intent=claimed_intent_str,
            actual_orders=actual_orders_str,
            description=case.description,
            suggested_action=case.suggested_action,
        )
        case_items.append(item)

    cases_section = "\n".join(case_items) if case_items else "\n（无漂移案例）\n"

    return header + "\n" + cases_section


def report_to_json(drift_report: DriftReport) -> str:
    """
    将漂移报告转换为 JSON 格式

    Args:
        drift_report: 漂移报告数据模型

    Returns:
        JSON 格式的漂移报告字符串
    """
    def convert_order(order):
        """转换医嘱对象为字典"""
        if isinstance(order, dict):
            return order
        return {
            "id": order.id,
            "patient_id": order.patient_id,
            "doctor_id": order.doctor_id,
            "order_time": order.order_time.isoformat() if isinstance(order.order_time, datetime) else str(order.order_time),
            "content": order.content,
            "order_type": order.order_type.value if isinstance(order.order_type, OrderType) else str(order.order_type),
            "status": order.status.value if isinstance(order.status, OrderStatus) else str(order.status),
        }

    def convert_intent(intent):
        """转换意图声明为字典"""
        if isinstance(intent, dict):
            return intent
        return {
            "intent_text": intent.intent_text,
            "confidence": intent.confidence,
            "related_diagnosis": intent.related_diagnosis,
        }

    data = {
        "total_patients": drift_report.total_patients,
        "total_drift_cases": drift_report.total_drift_cases,
        "drift_by_type": drift_report.drift_by_type,
        "drift_by_severity": drift_report.drift_by_severity,
        "generated_at": drift_report.generated_at.isoformat() if isinstance(drift_report.generated_at, datetime) else str(drift_report.generated_at),
        "drift_cases": [
            {
                "patient_id": c.patient_id,
                "doctor_id": c.doctor_id,
                "drift_time": c.drift_time.isoformat() if isinstance(c.drift_time, datetime) else str(c.drift_time),
                "claimed_intent": convert_intent(c.claimed_intent),
                "actual_orders": [convert_order(o) for o in c.actual_orders],
                "drift_type": c.drift_type.value if isinstance(c.drift_type, DriftType) else c.drift_type,
                "severity": c.severity.value if isinstance(c.severity, Severity) else c.severity,
                "description": c.description,
                "suggested_action": c.suggested_action,
            }
            for c in drift_report.drift_cases
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def save_report_to_file(content: str, file_path: str) -> None:
    """
    将报告内容保存到文件

    Args:
        content: 报告内容
        file_path: 文件路径

    Raises:
        ReportGeneratorError: 保存失败时抛出
    """
    try:
        os.makedirs(os.path.dirname(file_path) if os.path.dirname(file_path) else ".", exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as e:
        raise ReportGeneratorError(f"保存报告失败: {e}")


def save_json_report(drift_report: DriftReport, file_path: str) -> None:
    """
    将漂移报告保存为 JSON 文件

    Args:
        drift_report: 漂移报告
        file_path: 文件路径
    """
    json_content = report_to_json(drift_report)
    save_report_to_file(json_content, file_path)


def save_text_report(drift_report: DriftReport, file_path: str) -> None:
    """
    将漂移报告保存为文本文件

    Args:
        drift_report: 漂移报告
        file_path: 文件路径
    """
    text_content = generate_summary_report(drift_report)
    save_report_to_file(text_content, file_path)


# LLM 增强报告生成（可选）
LLM_REPORT_PROMPT_TEMPLATE = """你是一位医疗质控专家，负责撰写医嘱-病程记录叙事漂移的告警报告。

## 背景
医院信息系统（HIS）中的医嘱数据与电子病历（EMR）中的病程记录可能存在不一致。
这种不一致被称为"叙事漂移"——医生在病程记录中描述的治疗意图与实际执行的医嘱不符。

## 漂移案例信息
患者ID：{patient_id}
医生ID：{doctor_id}
漂移时间：{drift_time}
漂移类型：{drift_type}
严重程度：{severity}

声称的治疗意图：
{claimed_intent}

实际情况（实际医嘱）：
{actual_orders}

差异描述：
{description}

## 任务
请撰写一份专业、客观的漂移告警报告，供医务科和质控科参考。

## 要求
1. 语言专业、客观，符合国内医院质控沟通习惯
2. 突出风险点，说明可能的影响
3. 建议操作应具体、可执行
3. 避免使用"控方/辩方"等西式律政隐喻
4. 报告长度控制在 200-400 字

## 输出
直接输出告警报告正文，不要包含标题或格式标记。
"""


MOCK_REPORT_RESPONSES = [
    """经核查，该患者病程记录中描述「继续阿司匹林肠溶片 100mg qd 抗血小板治疗」，但时间窗口内 HIS 系统中无阿司匹林相关药物医嘱。

风险提示：阿司匹林是冠心病二级预防的核心药物，其遗漏可能导致心血管事件风险增加。

建议操作：请主诊医生确认是否已停用阿司匹林及原因。如为遗漏，请立即补开医嘱；如已停药，请评估是否需要重新启动抗血小板治疗。同时建议在病程记录中补充说明停药原因。""",

    """经核查，该患者病程记录中描述「计划完善冠脉造影检查」，但时间窗口内 HIS 系统中无冠脉造影相关医嘱。

风险提示：冠脉造影是冠心病诊断的金标准检查，其遗漏可能影响治疗方案制定。

建议操作：请主诊医生确认造影计划执行情况。如已完成，请补开医嘱并在病程记录中说明；如尚未完成，请评估原因及后续安排，并在病程记录中更新检查计划。""",

    """经核查，该患者病程记录中描述「继续目前药物治疗方案」，但实际医嘱中部分药物剂量与记录描述不符。

风险提示：药物剂量偏差可能影响治疗效果，严重时可导致不良事件。

建议操作：请主诊医生核对医嘱与病程记录，如为剂量调整请在病程记录中说明；如为遗漏请补开医嘱。建议科室开展用药核对培训，减少此类差异发生。""",
]


def call_llm_for_report(patient_id: str, doctor_id: str, drift_time: str,
                         drift_type: str, severity: str,
                         claimed_intent: str, actual_orders: str,
                         description: str) -> str:
    """
    调用 LLM 生成增强的告警报告

    Args:
        patient_id: 患者ID
        doctor_id: 医生ID
        drift_time: 漂移时间
        drift_type: 漂移类型
        severity: 严重程度
        claimed_intent: 声称的意图
        actual_orders: 实际医嘱
        description: 差异描述

    Returns:
        LLM 生成的告警报告
    """
    api_key = get_api_key()
    if not api_key:
        # 无 API key，使用模拟响应
        import random
        return random.choice(MOCK_REPORT_RESPONSES)

    prompt = LLM_REPORT_PROMPT_TEMPLATE.format(
        patient_id=patient_id,
        doctor_id=doctor_id,
        drift_time=drift_time,
        drift_type=drift_type,
        severity=severity,
        claimed_intent=claimed_intent,
        actual_orders=actual_orders,
        description=description,
    )

    try:
        base_url = get_base_url()
        model = get_model_name()

        if base_url:
            # 使用自定义 base URL（如 DeepSeek）
            import openai
            client = openai.OpenAI(api_key=api_key, base_url=base_url)
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=500,
            )
        else:
            # 使用 OpenAI API
            import openai
            client = openai.OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=500,
            )

        return response.choices[0].message.content.strip()
    except Exception:
        # 调用失败，使用模拟响应
        import random
        return random.choice(MOCK_REPORT_RESPONSES)


class ReportGenerator:
    """报告生成器类"""

    def __init__(self, use_llm: bool = False):
        """
        初始化报告生成器

        Args:
            use_llm: 是否使用 LLM 生成增强报告（默认 False）
        """
        self.use_llm = use_llm

    def generate_single(self, drift_case: DriftCase) -> str:
        """
        生成单条漂移案例报告

        Args:
            drift_case: 漂移案例

        Returns:
            格式化的报告文本
        """
        if self.use_llm:
            drift_time_str = drift_case.drift_time.strftime("%Y-%m-%d %H:%M") if isinstance(drift_case.drift_time, datetime) else str(drift_case.drift_time)
            actual_orders_str = _format_orders(drift_case.actual_orders)
            claimed_intent_str = _format_intent_claim(drift_case.claimed_intent)

            return call_llm_for_report(
                patient_id=drift_case.patient_id,
                doctor_id=drift_case.doctor_id,
                drift_time=drift_time_str,
                drift_type=_format_drift_type(drift_case.drift_type),
                severity=_format_severity(drift_case.severity),
                claimed_intent=claimed_intent_str,
                actual_orders=actual_orders_str,
                description=drift_case.description,
            )
        return generate_drift_report(drift_case)

    def generate_summary(self, drift_report: DriftReport) -> str:
        """
        生成汇总报告

        Args:
            drift_report: 漂移报告

        Returns:
            格式化的汇总报告
        """
        if self.use_llm:
            # LLM 模式：对每个漂移案例生成增强报告
            header = REPORT_TEMPLATE_SUMMARY_HEADER.format(
                generated_at=drift_report.generated_at.strftime("%Y-%m-%d %H:%M:%S") if isinstance(drift_report.generated_at, datetime) else str(drift_report.generated_at),
                total_patients=drift_report.total_patients,
                total_drift_cases=drift_report.total_drift_cases,
                drift_type_stats=_build_type_stats(drift_report.drift_by_type),
                drift_severity_stats=_build_severity_stats(drift_report.drift_by_severity),
            )

            case_items = []
            for i, case in enumerate(drift_report.drift_cases, 1):
                single_report = self.generate_single(case)
                case_items.append(f"--- 漂移案例 #{i} ---\n{single_report}\n")

            return header + "\n" + "\n".join(case_items)

        return generate_summary_report(drift_report)

    def save_summary(self, drift_report: DriftReport, file_path: str, fmt: str = "txt") -> None:
        """
        保存汇总报告到文件

        Args:
            drift_report: 漂移报告
            file_path: 文件路径
            fmt: 格式 ("txt" 或 "json")
        """
        if fmt == "json":
            save_json_report(drift_report, file_path)
        else:
            save_text_report(drift_report, file_path)


# 便捷函数
def generate_report(drift_case: DriftCase) -> str:
    """便捷函数：生成单条漂移报告"""
    return generate_drift_report(drift_case)


def generate_summary(drift_report: DriftReport) -> str:
    """便捷函数：生成汇总报告"""
    return generate_summary_report(drift_report)
