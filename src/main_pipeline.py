"""
医嘱-病程记录叙事漂移分析主流程
整合所有模块，实现完整的漂移检测流水线
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# 添加 src 目录到路径，以便导入相对模块
sys.path.insert(0, str(Path(__file__).parent))

from .order_loader import OrderRepository, load_orders_from_csv, load_orders_from_json
from .note_loader import ProgressNoteRepository, load_progress_notes
from .alignment_engine import AlignmentEngine
from .intent_extractor import IntentExtractor
from .drift_detector import DriftDetector
from .report_generator import save_json_report, save_text_report


class PipelineError(Exception):
    """流水线异常"""
    pass


def print_step(step_num: int, total: int, message: str, verbose: bool = True) -> None:
    """打印步骤信息"""
    if verbose:
        print(f"[{step_num}/{total}] {message}")


def print_progress(current: int, total: int, message: str, verbose: bool = True) -> None:
    """打印进度信息"""
    if verbose:
        print(f"  进度: {current}/{total} - {message}")


def _preprocess_csv_date_format(file_path: str, date_column: str = "order_time") -> str:
    """
    预处理 CSV 文件，将 ISO 格式日期转换为标准格式

    Args:
        file_path: CSV 文件路径
        date_column: 日期列名

    Returns:
        预处理后的临时文件路径
    """
    import tempfile
    import csv

    temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv', encoding='utf-8')
    temp_path = temp_file.name

    with open(file_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        writer = None
        for row in reader:
            if date_column in row and 'T' in row[date_column]:
                # ISO 格式: 2026-01-25T18:30:58.175084 -> 2026-01-25 18:30:58
                iso_str = row[date_column]
                if '.' in iso_str:
                    # 去掉微秒部分
                    date_part = iso_str.split('.')[0]
                    row[date_column] = date_part.replace('T', ' ')
            if writer is None:
                temp_file = open(temp_path, 'w', encoding='utf-8', newline='')
                writer = csv.DictWriter(temp_file, fieldnames=row.keys())
                writer.writeheader()
            writer.writerow(row)
        if writer:
            temp_file.close()

    return temp_path


def load_orders_data(
    orders_path: str,
    verbose: bool = False
) -> OrderRepository:
    """
    加载医嘱数据

    Args:
        orders_path: 医嘱数据文件路径
        verbose: 是否输出详细信息

    Returns:
        OrderRepository 实例

    Raises:
        PipelineError: 数据加载失败
    """
    path = Path(orders_path)
    if not path.exists():
        raise PipelineError(f"医嘱数据文件不存在: {orders_path}")

    repo = OrderRepository()
    suffix = path.suffix.lower()

    try:
        if suffix == '.csv':
            # 预处理 CSV 以处理 ISO 格式日期
            processed_path = _preprocess_csv_date_format(str(path), "order_time")
            orders = load_orders_from_csv(processed_path)
            # 删除临时文件
            try:
                os.unlink(processed_path)
            except Exception:
                pass
        elif suffix == '.json':
            orders = load_orders_from_json(str(path))
        else:
            raise PipelineError(f"不支持的医嘱文件格式: {suffix}，支持: .csv, .json")

        repo.add_orders(orders)

        if verbose:
            print(f"  加载医嘱数据: {len(orders)} 条记录")
            print(f"  患者数: {repo.get_patient_count()}")
            print(f"  医生数: {len(repo.get_doctor_ids())}")

        return repo

    except Exception as e:
        raise PipelineError(f"加载医嘱数据失败: {e}")


def _preprocess_notes_csv(file_path: str) -> str:
    """
    预处理 CSV 文件（病程记录）：
    1. 将 ISO 格式日期转换为标准格式
    2. 将 full_text 字段映射为 content

    Args:
        file_path: CSV 文件路径

    Returns:
        预处理后的临时文件路径
    """
    import tempfile
    import csv

    temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv', encoding='utf-8')
    temp_path = temp_file.name

    with open(file_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        writer = None
        for row in reader:
            # 映射 full_text -> content
            if 'full_text' in row and 'content' not in row:
                row['content'] = row['full_text']
            # 转换日期格式
            if 'note_time' in row and 'T' in row['note_time']:
                iso_str = row['note_time']
                if '.' in iso_str:
                    date_part = iso_str.split('.')[0]
                    row['note_time'] = date_part.replace('T', ' ')
            if writer is None:
                # 使用标准字段名（包括 department 和 hospital）
                fieldnames = ['id', 'patient_id', 'doctor_id', 'department', 'hospital', 'note_time', 'content']
                temp_file = open(temp_path, 'w', encoding='utf-8', newline='')
                writer = csv.DictWriter(temp_file, fieldnames=fieldnames, extrasaction='ignore')
                writer.writeheader()
            writer.writerow(row)
        if writer:
            temp_file.close()

    return temp_path


def load_notes_data(
    notes_path: str,
    verbose: bool = False
) -> ProgressNoteRepository:
    """
    加载病程记录数据

    Args:
        notes_path: 病程记录文件路径
        verbose: 是否输出详细信息

    Returns:
        ProgressNoteRepository 实例

    Raises:
        PipelineError: 数据加载失败
    """
    path = Path(notes_path)
    if not path.exists():
        raise PipelineError(f"病程记录文件不存在: {notes_path}")

    repo = ProgressNoteRepository()

    try:
        # 预处理 CSV 以处理 ISO 格式日期和字段映射
        if path.suffix.lower() == '.csv':
            processed_path = _preprocess_notes_csv(str(path))
            notes = load_progress_notes(processed_path)
            try:
                os.unlink(processed_path)
            except Exception:
                pass
        else:
            notes = load_progress_notes(str(path))

        repo.add_notes(notes)

        if verbose:
            print(f"  加载病程记录: {len(notes)} 条记录")
            print(f"  患者数: {repo.get_patient_count()}")
            print(f"  段落数: {repo.get_section_count()}")

        return repo

    except Exception as e:
        raise PipelineError(f"加载病程记录失败: {e}")


def run_alignment(
    order_repo: OrderRepository,
    note_repo: ProgressNoteRepository,
    time_window_days: int = 7,
    verbose: bool = False,
    department: Optional[str] = None,
    hospital: Optional[str] = None
) -> list:
    """
    执行数据对齐

    Args:
        order_repo: 医嘱仓储
        note_repo: 病程记录仓储
        time_window_days: 时间窗口天数
        verbose: 是否输出详细信息
        department: 按科室过滤（可选）
        hospital: 按院区过滤（可选）

    Returns:
        对齐结果列表

    Raises:
        PipelineError: 对齐失败
    """
    try:
        engine = AlignmentEngine(time_window_days=time_window_days)
        orders = order_repo.get_all()
        notes = note_repo.get_all()

        if verbose:
            filter_info = []
            if department:
                filter_info.append(f"科室={department}")
            if hospital:
                filter_info.append(f"院区={hospital}")
            filter_str = f" ({', '.join(filter_info)})" if filter_info else ""
            print(f"  开始对齐 {len(notes)} 条病程记录与 {len(orders)} 条医嘱{filter_str}...")

        alignment_results = engine.align_all(notes, orders, department=department, hospital=hospital)

        summary = engine.get_alignment_summary(alignment_results)
        if verbose:
            print("  对齐完成:")
            print(f"    - 总病程记录数: {summary['total_notes']}")
            print(f"    - 有匹配医嘱: {summary['notes_with_matched_orders']}")
            print(f"    - 无匹配医嘱: {summary['notes_without_matched_orders']}")
            print(f"    - 匹配率: {summary['match_rate']:.1%}")

        return alignment_results

    except Exception as e:
        raise PipelineError(f"数据对齐失败: {e}")


def run_intent_extraction(
    note_repo: ProgressNoteRepository,
    use_mock: bool = True,
    verbose: bool = False
) -> list:
    """
    执行意图提取

    Args:
        note_repo: 病程记录仓储
        use_mock: 是否使用模拟模式
        verbose: 是否输出详细信息

    Returns:
        意图声明列表

    Raises:
        PipelineError: 意图提取失败
    """
    try:
        extractor = IntentExtractor(use_mock=use_mock)
        notes = note_repo.get_all()

        if verbose:
            mode_str = "模拟模式" if use_mock else "LLM模式"
            print(f"  开始提取意图（{mode_str}）...")

        intents = extractor.extract_batch(notes, verbose=verbose)

        if verbose:
            notes_with_intent = sum(1 for i in intents if i.intent_text)
            print(f"  意图提取完成: {notes_with_intent}/{len(notes)} 条有病程记录有明确意图")

        return intents

    except Exception as e:
        raise PipelineError(f"意图提取失败: {e}")


def run_drift_detection(
    alignment_results: list,
    intents: list,
    verbose: bool = False
) -> tuple:
    """
    执行漂移检测

    Args:
        alignment_results: 对齐结果列表
        intents: 意图声明列表
        verbose: 是否输出详细信息

    Returns:
        (漂移案例列表, 漂移报告)

    Raises:
        PipelineError: 漂移检测失败
    """
    try:
        detector = DriftDetector()

        if verbose:
            print("  开始漂移检测...")

        drift_cases = detector.detect_batch(alignment_results, intents)
        drift_report = detector.generate_report(alignment_results, drift_cases)

        if verbose:
            print("  漂移检测完成:")
            print(f"    - 分析患者数: {drift_report.total_patients}")
            print(f"    - 检测到漂移: {drift_report.total_drift_cases} 例")
            if drift_report.drift_by_type:
                print(f"    - 按类型: {drift_report.drift_by_type}")
            if drift_report.drift_by_severity:
                print(f"    - 按严重程度: {drift_report.drift_by_severity}")

        return drift_cases, drift_report

    except Exception as e:
        raise PipelineError(f"漂移检测失败: {e}")


def save_reports(
    drift_report,
    output_path: str,
    output_format: str = "txt",
    verbose: bool = False
) -> dict:
    """
    保存报告

    Args:
        drift_report: 漂移报告
        output_path: 输出路径
        output_format: 输出格式 (txt, json, both)
        verbose: 是否输出详细信息

    Returns:
        输出文件信息字典

    Raises:
        PipelineError: 报告保存失败
    """
    try:
        output_dir = Path(output_path)
        output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        result = {}

        if output_format in ("txt", "both"):
            txt_path = output_dir / f"drift_report_{timestamp}.txt"
            save_text_report(drift_report, str(txt_path))
            result["txt_path"] = str(txt_path)
            if verbose:
                print(f"  已保存文本报告: {txt_path}")

        if output_format in ("json", "both"):
            json_path = output_dir / f"drift_report_{timestamp}.json"
            save_json_report(drift_report, str(json_path))
            result["json_path"] = str(json_path)
            if verbose:
                print(f"  已保存JSON报告: {json_path}")

        return result

    except Exception as e:
        raise PipelineError(f"保存报告失败: {e}")


def build_result_dict(
    drift_report,
    output_files: dict,
    elapsed_time: float
) -> dict:
    """
    构建结果字典（用于 JSON 输出）

    Args:
        drift_report: 漂移报告
        output_files: 输出文件信息
        elapsed_time: 耗时（秒）

    Returns:
        结果字典
    """
    return {
        "status": "success",
        "summary": {
            "total_patients": drift_report.total_patients,
            "total_drift_cases": drift_report.total_drift_cases,
            "drift_by_type": drift_report.drift_by_type,
            "drift_by_severity": drift_report.drift_by_severity,
        },
        "output_files": output_files,
        "generated_at": datetime.now().isoformat(),
        "elapsed_time_seconds": round(elapsed_time, 2),
    }


def run_pipeline(
    orders_path: str,
    notes_path: str,
    output_path: str = "./drift_report",
    time_window_days: int = 7,
    use_mock: bool = True,
    output_format: str = "txt",
    verbose: bool = False,
    department: Optional[str] = None,
    hospital: Optional[str] = None
) -> dict:
    """
    运行完整分析流水线

    Args:
        orders_path: 医嘱数据文件路径
        notes_path: 病程记录文件路径
        output_path: 输出报告目录
        time_window_days: 时间窗口天数（默认7天）
        use_mock: 是否使用模拟模式（API不可用时自动降级）
        output_format: 输出格式 (txt, json, both)
        verbose: 是否输出详细信息
        department: 按科室过滤（可选）
        hospital: 按院区过滤（可选）

    Returns:
        分析结果字典
    """
    start_time = datetime.now()
    total_steps = 5

    if verbose:
        print("=" * 60)
        print("医嘱-病程记录叙事漂移分析")
        print("=" * 60)
        print(f"医嘱数据: {orders_path}")
        print(f"病程记录: {notes_path}")
        print(f"输出目录: {output_path}")
        print(f"时间窗口: {time_window_days} 天")
        print(f"模式: {'模拟' if use_mock else 'LLM'}")
        print("=" * 60)

    try:
        # Step 1: 加载医嘱数据
        print_step(1, total_steps, "加载医嘱数据", verbose)
        order_repo = load_orders_data(orders_path, verbose)

        # Step 2: 加载病程记录
        print_step(2, total_steps, "加载病程记录", verbose)
        note_repo = load_notes_data(notes_path, verbose)

        # Step 3: 数据对齐
        print_step(3, total_steps, "执行数据对齐", verbose)
        alignment_results = run_alignment(order_repo, note_repo, time_window_days, verbose, department, hospital)

        # Step 4: 意图提取
        print_step(4, total_steps, "提取治疗意图", verbose)
        intents = run_intent_extraction(note_repo, use_mock, verbose)

        # Step 5: 漂移检测与报告生成
        print_step(5, total_steps, "检测漂移并生成报告", verbose)
        drift_cases, drift_report = run_drift_detection(alignment_results, intents, verbose)

        # 保存报告
        output_files = save_reports(drift_report, output_path, output_format, verbose)

        elapsed_time = (datetime.now() - start_time).total_seconds()

        if verbose:
            print("=" * 60)
            print(f"分析完成！耗时: {elapsed_time:.2f} 秒")
            print(f"检测到 {drift_report.total_drift_cases} 例漂移")
            print("=" * 60)

        return build_result_dict(drift_report, output_files, elapsed_time)

    except PipelineError as e:
        return {
            "status": "error",
            "error": str(e),
            "elapsed_time_seconds": round((datetime.now() - start_time).total_seconds(), 2),
        }
    except Exception as e:
        return {
            "status": "error",
            "error": f"流水线执行失败: {e}",
            "elapsed_time_seconds": round((datetime.now() - start_time).total_seconds(), 2),
        }


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="医嘱-病程记录叙事漂移分析工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 分析指定数据文件
  python -m src.main_pipeline --orders data/orders.csv --notes data/notes.csv

  # 使用模拟数据演示
  python -m src.main_pipeline --demo

  # 指定输出格式和路径
  python -m src.main_pipeline --orders data/orders.csv --notes data/notes.csv \\
      --output ./reports --format both

  # 启用详细输出
  python -m src.main_pipeline --orders data/orders.csv --notes data/notes.csv --verbose
        """
    )

    parser.add_argument(
        "--orders",
        type=str,
        help="医嘱数据文件路径 (CSV 或 JSON)"
    )
    parser.add_argument(
        "--notes",
        type=str,
        help="病程记录文件路径 (CSV, JSON 或 TXT)"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="./drift_report",
        help="输出报告目录 (默认: ./drift_report)"
    )
    parser.add_argument(
        "--format",
        type=str,
        choices=["txt", "json", "both"],
        default="txt",
        help="输出格式 (默认: txt)"
    )
    parser.add_argument(
        "--time-window",
        type=int,
        default=7,
        help="时间窗口天数 (默认: 7)"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="使用模拟数据演示"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="输出详细进度信息"
    )
    parser.add_argument(
        "--department",
        type=str,
        default=None,
        help="按科室过滤分析"
    )
    parser.add_argument(
        "--hospital",
        type=str,
        default=None,
        help="按院区过滤分析"
    )

    args = parser.parse_args()

    # 处理演示模式
    if args.demo:
        # 使用内置模拟数据
        from .data_generator import MockDataGenerator

        print("[演示模式] 生成模拟数据...")
        generator = MockDataGenerator(seed=42)
        orders = generator.generate_mock_orders(num_patients=30, drift_ratio=0.3)
        notes = generator.generate_mock_progress_notes(num_patients=30, drift_ratio=0.3)

        # 创建临时文件
        import tempfile
        temp_dir = tempfile.mkdtemp()
        orders_path = os.path.join(temp_dir, "demo_orders.csv")
        notes_path = os.path.join(temp_dir, "demo_notes.csv")

        import csv
        # 保存模拟数据
        with open(orders_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "patient_id", "doctor_id", "department", "hospital", "order_time", "content", "order_type", "status"])
            writer.writeheader()
            for o in orders:
                writer.writerow({
                    "id": o.id,
                    "patient_id": o.patient_id,
                    "doctor_id": o.doctor_id,
                    "department": o.department or "",
                    "hospital": o.hospital or "",
                    "order_time": o.order_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "content": o.content,
                    "order_type": o.order_type.value if hasattr(o.order_type, 'value') else o.order_type,
                    "status": o.status.value if hasattr(o.status, 'value') else o.status,
                })

        with open(notes_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "patient_id", "doctor_id", "department", "hospital", "note_time", "content"])
            writer.writeheader()
            for n in notes:
                writer.writerow({
                    "id": n.id,
                    "patient_id": n.patient_id,
                    "doctor_id": n.doctor_id,
                    "department": n.department or "",
                    "hospital": n.hospital or "",
                    "note_time": n.note_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "content": n.get_full_text(),
                })

        args.orders = orders_path
        args.notes = notes_path

        if args.output == "./drift_report":
            args.output = os.path.join(temp_dir, "drift_report")

    # 验证参数
    if not args.orders or not args.notes:
        parser.error("必须指定 --orders 和 --notes 参数，或使用 --demo")

    # 检查文件是否存在（非演示模式）
    if not args.demo:
        if not os.path.exists(args.orders):
            print(f"错误: 医嘱数据文件不存在: {args.orders}", file=sys.stderr)
            sys.exit(1)
        if not os.path.exists(args.notes):
            print(f"错误: 病程记录文件不存在: {args.notes}", file=sys.stderr)
            sys.exit(1)

    # 运行流水线
    result = run_pipeline(
        orders_path=args.orders,
        notes_path=args.notes,
        output_path=args.output,
        time_window_days=args.time_window,
        use_mock=True,  # 默认使用模拟模式，无API key时自动降级
        output_format=args.format,
        verbose=args.verbose,
        department=args.department,
        hospital=args.hospital
    )

    # 输出结果
    if args.format == "json" or args.format == "both":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result["status"] == "success":
            print("\n分析完成！")
            print(f"检测到 {result['summary']['total_drift_cases']} 例漂移")
            print(f"报告已保存到: {args.output}")
        else:
            print(f"\n分析失败: {result.get('error', '未知错误')}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()