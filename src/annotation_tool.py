"""
漂移分类器训练数据标注工具
用于交互式标注漂移类型、严重程度，以及标记误报案例
生成的结构化数据可用于训练漂移分类器模型
"""

import argparse
import json
import sys
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional


class AnnotationToolError(Exception):
    """标注工具异常"""
    pass


class DriftTypeOption(str, Enum):
    """漂移类型选项（包含"保持不变"选项）"""
    KEEP = "keep"  # 保持原样
    DRUG_CHANGE = "drug_change"
    DRUG_DOSE_CHANGE = "drug_dose_change"
    EXAM_MISSED = "exam_missed"
    SURGERY_MISSED = "surgery_missed"
    TIME_CONFLICT = "time_conflict"
    OMISSION = "omission"
    CONTENT_CONFLICT = "content_conflict"


class SeverityOption(str, Enum):
    """严重程度选项"""
    KEEP = "keep"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FalsePositiveOption(str, Enum):
    """误报选项"""
    KEEP = "keep"
    YES = "yes"  # 是误报
    NO = "no"  # 不是误报


DRIFT_TYPE_LABELS = {
    "keep": "保持原样",
    "drug_change": "药物变更漂移",
    "drug_dose_change": "药物剂量漂移",
    "exam_missed": "检查遗漏漂移",
    "surgery_missed": "手术遗漏漂移",
    "time_conflict": "时间矛盾漂移",
    "omission": "关键医嘱遗漏",
    "content_conflict": "内容冲突",
}

SEVERITY_LABELS = {
    "keep": "保持原样",
    "high": "高风险",
    "medium": "中风险",
    "low": "低风险",
}

FALSE_POSITIVE_LABELS = {
    "keep": "保持原样",
    "yes": "是误报",
    "no": "非误报",
}


class DriftCaseAnnotation:
    """漂移案例标注数据模型"""

    def __init__(
        self,
        case_id: int,
        original_case: dict,
        annotated_drift_type: Optional[str] = None,
        annotated_severity: Optional[str] = None,
        annotated_is_false_positive: Optional[bool] = None,
        annotator_notes: str = "",
        annotated_at: Optional[str] = None,
    ):
        self.case_id = case_id
        self.original_case = original_case
        self.annotated_drift_type = annotated_drift_type
        self.severity_unchanged = annotated_severity is None
        self.annotated_severity = annotated_severity
        self.false_positive_unchanged = annotated_is_false_positive is None
        self.annotated_is_false_positive = annotated_is_false_positive
        self.annotator_notes = annotator_notes
        self.annotated_at = annotated_at or datetime.now().isoformat()

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "case_id": self.case_id,
            "original_case": self.original_case,
            "annotated_drift_type": self.annotated_drift_type,
            "severity_unchanged": self.severity_unchanged,
            "annotated_severity": self.annotated_severity,
            "false_positive_unchanged": self.false_positive_unchanged,
            "annotated_is_false_positive": self.annotated_is_false_positive,
            "annotator_notes": self.annotator_notes,
            "annotated_at": self.annotated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DriftCaseAnnotation":
        """从字典创建"""
        return cls(
            case_id=data["case_id"],
            original_case=data["original_case"],
            annotated_drift_type=data.get("annotated_drift_type"),
            annotated_severity=data.get("annotated_severity"),
            annotated_is_false_positive=data.get("annotated_is_false_positive"),
            annotator_notes=data.get("annotator_notes", ""),
            annotated_at=data.get("annotated_at"),
        )


def load_drift_report(input_path: str) -> tuple[dict, list[dict]]:
    """
    加载漂移报告文件

    Returns:
        (report_metadata, drift_cases)
    """
    path = Path(input_path)

    if not path.exists():
        raise AnnotationToolError(f"文件不存在: {input_path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise AnnotationToolError(f"JSON 解析失败: {e}")

    # 提取漂移案例
    drift_cases = data.get("drift_cases", [])
    if not drift_cases:
        raise AnnotationToolError("报告中没有找到漂移案例")

    # 提取元数据（排除 drift_cases）
    metadata = {k: v for k, v in data.items() if k != "drift_cases"}

    return metadata, drift_cases


def print_case_details(case: dict, index: int, total: int) -> None:
    """打印案例详情"""
    print("\n" + "=" * 70)
    print(f"  案例 #{index + 1}/{total}")
    print("=" * 70)

    print(f"  患者ID: {case.get('patient_id', 'N/A')}")
    print(f"  医生ID: {case.get('doctor_id', 'N/A')}")
    print(f"  漂移时间: {case.get('drift_time', 'N/A')}")

    # 漂移类型
    drift_type = case.get("drift_type", "unknown")
    print(f"  漂移类型: {DRIFT_TYPE_LABELS.get(drift_type, drift_type)}")

    # 严重程度
    severity = case.get("severity", "unknown")
    print(f"  严重程度: {SEVERITY_LABELS.get(severity, severity)}")

    # 声称意图
    claimed_intent = case.get("claimed_intent", {})
    if claimed_intent:
        intent_text = claimed_intent.get("intent_text", "N/A")
        print(f"  声称意图: {intent_text}")

    # 漂移描述
    description = case.get("description", "N/A")
    print(f"  差异描述: {description}")

    # 实际医嘱
    actual_orders = case.get("actual_orders", [])
    if actual_orders:
        print(f"  实际医嘱数: {len(actual_orders)}")
    else:
        print("  实际医嘱: 无")

    # 建议操作
    suggested_action = case.get("suggested_action", "")
    if suggested_action:
        print(f"  建议操作: {suggested_action}")

    print("-" * 70)


def print_menu(title: str, options: dict[str, str]) -> None:
    """打印菜单"""
    print(f"\n{title}:")
    for key, label in options.items():
        print(f"  {key}) {label}")


def get_drift_type_choice() -> Optional[str]:
    """获取漂移类型选择"""
    options = {
        "0": ("keep", "保持原样"),
        "1": ("drug_change", "药物变更漂移"),
        "2": ("drug_dose_change", "药物剂量漂移"),
        "3": ("exam_missed", "检查遗漏漂移"),
        "4": ("surgery_missed", "手术遗漏漂移"),
        "5": ("time_conflict", "时间矛盾漂移"),
        "6": ("omission", "关键医嘱遗漏"),
        "7": ("content_conflict", "内容冲突"),
        "s": ("skip", "跳过此案例"),
        "q": ("quit", "退出标注"),
    }

    print_menu("请选择漂移类型", {k: v[1] for k, v in options.items()})
    print("  输入数字选择，或输入 's' 跳过，'q' 退出")

    while True:
        try:
            choice = input("\n您的选择: ").strip().lower()
            if choice in options:
                action = options[choice][0]
                if action == "quit":
                    return None
                if action == "skip":
                    return "skip"
                return action
            else:
                print("无效选择，请重新输入")
        except (EOFError, KeyboardInterrupt):
            print("\n操作取消")
            return None


def get_severity_choice(current_severity: str) -> Optional[str]:
    """获取严重程度选择"""
    options = {
        "0": ("keep", "保持原样"),
        "1": ("high", "高风险"),
        "2": ("medium", "中风险"),
        "3": ("low", "低风险"),
        "s": ("skip", "跳过此选项"),
        "q": ("quit", "退出标注"),
    }

    print_menu("请选择严重程度", {k: v[1] for k, v in options.items()})
    print(f"  (当前值: {SEVERITY_LABELS.get(current_severity, current_severity)})")

    while True:
        try:
            choice = input("\n您的选择: ").strip().lower()
            if choice in options:
                action = options[choice][0]
                if action == "quit":
                    return None
                if action == "skip":
                    return "skip"
                return action
            else:
                print("无效选择，请重新输入")
        except (EOFError, KeyboardInterrupt):
            print("\n操作取消")
            return None


def get_false_positive_choice() -> Optional[str]:
    """获取误报选择"""
    options = {
        "0": ("keep", "保持原样（不确定）"),
        "1": ("yes", "是误报"),
        "2": ("no", "非误报"),
        "s": ("skip", "跳过此选项"),
        "q": ("quit", "退出标注"),
    }

    print_menu("这是误报吗？", {k: v[1] for k, v in options.items()})

    while True:
        try:
            choice = input("\n您的选择: ").strip().lower()
            if choice in options:
                action = options[choice][0]
                if action == "quit":
                    return None
                if action == "skip":
                    return "skip"
                return action
            else:
                print("无效选择，请重新输入")
        except (EOFError, KeyboardInterrupt):
            print("\n操作取消")
            return None


def get_annotator_notes() -> str:
    """获取标注备注"""
    print("\n请输入备注（可选，直接回车跳过）:")
    try:
        notes = input("备注: ").strip()
        return notes
    except (EOFError, KeyboardInterrupt):
        return ""


def annotate_case(case: dict, index: int, total: int) -> Optional[DriftCaseAnnotation]:
    """
    标注单个案例

    Returns:
        DriftCaseAnnotation 如果继续标注，None 如果退出
    """
    print_case_details(case, index, total)

    # 获取漂移类型
    drift_type = get_drift_type_choice()
    if drift_type is None:
        return None
    if drift_type == "skip":
        return DriftCaseAnnotation(
            case_id=index,
            original_case=case,
        )

    # 获取严重程度
    current_severity = case.get("severity", "medium")
    severity_choice = get_severity_choice(current_severity)
    if severity_choice is None:
        return None
    if severity_choice == "skip":
        severity_choice = None

    # 获取误报选择
    fp_choice = get_false_positive_choice()
    if fp_choice is None:
        return None
    if fp_choice == "skip":
        is_false_positive = None
    else:
        is_false_positive = fp_choice == "yes" if fp_choice != "keep" else None

    # 获取备注
    notes = get_annotator_notes()

    # 构建标注结果
    return DriftCaseAnnotation(
        case_id=index,
        original_case=case,
        annotated_drift_type=None if drift_type == "keep" else drift_type,
        annotated_severity=severity_choice,
        annotated_is_false_positive=is_false_positive,
        annotator_notes=notes,
    )


def annotate_batch(
    cases: list[dict],
    start_index: int = 0,
    batch_size: Optional[int] = None,
) -> list[DriftCaseAnnotation]:
    """
    批量标注

    Args:
        cases: 漂移案例列表
        start_index: 起始索引
        batch_size: 批大小，None 表示全部

    Returns:
        标注结果列表
    """
    end_index = start_index + batch_size if batch_size else len(cases)
    end_index = min(end_index, len(cases))

    annotations = []
    current_index = start_index

    print(f"\n开始标注，从案例 #{start_index + 1} 到 #{end_index}")
    print("输入 'q' 随时退出标注，进度将自动保存")

    while current_index < end_index:
        case = cases[current_index]
        annotation = annotate_case(case, current_index, len(cases))

        if annotation is None:
            # 用户退出
            print(f"\n标注已保存 {len(annotations)} 个案例")
            break

        annotations.append(annotation)
        current_index += 1

        # 每标注 10 个案例显示进度
        if len(annotations) % 10 == 0:
            print(f"\n已标注 {len(annotations)}/{end_index - start_index} 个案例")

    return annotations


def export_annotations(
    annotations: list[DriftCaseAnnotation],
    metadata: dict,
    output_path: str,
    include_unannotated: bool = False,
) -> None:
    """
    导出标注结果

    Args:
        annotations: 标注结果列表
        metadata: 报告元数据
        output_path: 输出文件路径
        include_unannotated: 是否包含未标注的案例
    """
    # 转换为字典
    annotation_data = [a.to_dict() for a in annotations]

    # 统计信息
    stats = {
        "total_cases": len(metadata.get("drift_cases", [])) if metadata else len(annotations),
        "annotated_cases": len(annotations),
        "type_corrected": sum(1 for a in annotations if a.annotated_drift_type is not None),
        "severity_corrected": sum(1 for a in annotations if a.annotated_severity is not None),
        "marked_as_false_positive": sum(
            1 for a in annotations
            if a.annotated_is_false_positive is True
        ),
        "marked_as_not_false_positive": sum(
            1 for a in annotations
            if a.annotated_is_false_positive is False
        ),
    }

    output_data = {
        "metadata": metadata,
        "annotations": annotation_data,
        "statistics": stats,
        "exported_at": datetime.now().isoformat(),
        "version": "1.0.0",
    }

    # 写入文件
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"\n标注结果已保存到: {output_path}")
    print(f"统计: 共标注 {stats['annotated_cases']} 个案例")
    print(f"  - 类型修正: {stats['type_corrected']}")
    print(f"  - 严重程度修正: {stats['severity_corrected']}")
    print(f"  - 标记为误报: {stats['marked_as_false_positive']}")
    print(f"  - 标记为非误报: {stats['marked_as_not_false_positive']}")


def interactive_annotate(input_path: str, output_path: str, batch_size: Optional[int] = None) -> None:
    """
    交互式标注主流程
    """
    print("=" * 70)
    print("  漂移分类器训练数据标注工具")
    print("=" * 70)
    print(f"\n输入文件: {input_path}")
    print(f"输出文件: {output_path}")

    # 加载数据
    try:
        metadata, cases = load_drift_report(input_path)
        print(f"\n成功加载 {len(cases)} 个漂移案例")
    except AnnotationToolError as e:
        print(f"错误: {e}")
        sys.exit(1)

    # 显示案例概览
    print("\n案例概览:")
    print(f"  - 总数: {len(cases)}")

    # 按类型统计
    type_counts: dict[str, int] = {}
    severity_counts: dict[str, int] = {}
    for case in cases:
        dt = case.get("drift_type", "unknown")
        sev = case.get("severity", "unknown")
        type_counts[dt] = type_counts.get(dt, 0) + 1
        severity_counts[sev] = severity_counts.get(sev, 0) + 1

    print("\n按漂移类型分布:")
    for dt, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"  - {DRIFT_TYPE_LABELS.get(dt, dt)}: {count}")

    print("\n按严重程度分布:")
    for sev, count in sorted(severity_counts.items(), key=lambda x: -x[1]):
        print(f"  - {SEVERITY_LABELS.get(sev, sev)}: {count}")

    # 开始标注
    print("\n" + "=" * 70)
    print("开始标注...")
    print("=" * 70)

    annotations = annotate_batch(cases, batch_size=batch_size)

    if not annotations:
        print("没有标注任何案例")
        sys.exit(0)

    # 导出结果
    export_annotations(annotations, metadata, output_path)


class AnnotationTool:
    """标注工具类"""

    def __init__(self, input_path: str, output_path: str):
        self.input_path = input_path
        self.output_path = output_path
        self.metadata: Optional[dict] = None
        self.cases: list[dict] = []
        self.annotations: list[DriftCaseAnnotation] = []

    def load(self) -> int:
        """加载数据，返回案例数量"""
        self.metadata, self.cases = load_drift_report(self.input_path)
        return len(self.cases)

    def annotate_all(self) -> list[DriftCaseAnnotation]:
        """标注所有案例"""
        self.annotations = annotate_batch(self.cases)
        return self.annotations

    def annotate_range(self, start: int, end: int) -> list[DriftCaseAnnotation]:
        """标注指定范围的案例"""
        self.annotations = annotate_batch(self.cases, start_index=start, batch_size=end - start)
        return self.annotations

    def export(self) -> None:
        """导出标注结果"""
        if not self.annotations:
            print("没有标注结果可导出")
            return
        export_annotations(self.annotations, self.metadata, self.output_path)

    def get_statistics(self) -> dict:
        """获取标注统计信息"""
        if not self.annotations:
            return {}

        return {
            "total_cases": len(self.cases),
            "annotated_cases": len(self.annotations),
            "type_corrected": sum(1 for a in self.annotations if a.annotated_drift_type is not None),
            "severity_corrected": sum(1 for a in self.annotations if a.annotated_severity is not None),
            "marked_as_false_positive": sum(1 for a in self.annotations if a.annotated_is_false_positive is True),
        }


def main():
    """主入口"""
    parser = argparse.ArgumentParser(
        description="漂移分类器训练数据标注工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 标注指定报告中的所有漂移案例
  python -m src.annotation_tool -i drift_report.json -o annotations.json

  # 批量标注（每次标注 20 个案例）
  python -m src.annotation_tool -i drift_report.json -o annotations.json -b 20
        """,
    )

    parser.add_argument(
        "-i", "--input",
        required=True,
        help="漂移报告 JSON 文件路径",
    )
    parser.add_argument(
        "-o", "--output",
        required=True,
        help="标注结果输出文件路径",
    )
    parser.add_argument(
        "-b", "--batch-size",
        type=int,
        default=None,
        help="每批标注的案例数量（默认全部）",
    )

    args = parser.parse_args()

    interactive_annotate(args.input, args.output, args.batch_size)


if __name__ == "__main__":
    main()