"""
患者维度数据对齐模块
将 HIS 医嘱数据与电子病历病程记录按时间窗口对齐
"""

from datetime import timedelta
from typing import Optional

from .models import AlignmentResult, Order, ProgressNote


class AlignmentEngineError(Exception):
    """对齐引擎异常"""
    pass


class AlignmentEngine:
    """患者级别医嘱-病程记录对齐引擎"""

    DEFAULT_TIME_WINDOW_DAYS = 7  # 默认时间窗口：病程记录前后7天

    def __init__(self, time_window_days: Optional[int] = None):
        """
        初始化对齐引擎

        Args:
            time_window_days: 时间窗口天数，默认为 7 天
                             病程记录时间前后 N 天内的医嘱视为相关
        """
        self.time_window_days = time_window_days or self.DEFAULT_TIME_WINDOW_DAYS

    def align_by_patient(
        self,
        patient_id: str,
        progress_notes: list[ProgressNote],
        orders: list[Order]
    ) -> list[AlignmentResult]:
        """
        将同一患者的医嘱和病程记录按时间窗口对齐

        Args:
            patient_id: 患者ID
            progress_notes: 该患者的所有病程记录
            orders: 该患者的所有医嘱

        Returns:
            对齐结果列表，每个病程记录对应一个 AlignmentResult
        """
        if not patient_id:
            raise AlignmentEngineError("患者ID不能为空")

        # 边界情况处理
        if not progress_notes:
            raise AlignmentEngineError(f"患者 {patient_id} 无病程记录")

        if not orders:
            # 无医嘱时，返回空的匹配结果
            return [
                AlignmentResult(
                    patient_id=patient_id,
                    progress_note=note,
                    matched_orders=[],
                    time_window_days=self.time_window_days
                )
                for note in progress_notes
            ]

        # 按时间排序
        progress_notes_sorted = sorted(progress_notes, key=lambda x: x.note_time)
        orders_sorted = sorted(orders, key=lambda x: x.order_time)

        results = []
        for note in progress_notes_sorted:
            # 计算时间窗口
            window_start = note.note_time - timedelta(days=self.time_window_days)
            window_end = note.note_time + timedelta(days=self.time_window_days)

            # 筛选时间窗口内的医嘱
            matched = [
                order for order in orders_sorted
                if window_start <= order.order_time <= window_end
            ]

            result = AlignmentResult(
                patient_id=patient_id,
                progress_note=note,
                matched_orders=matched,
                time_window_days=self.time_window_days
            )
            results.append(result)

        return results

    def align_all(
        self,
        progress_notes: list[ProgressNote],
        orders: list[Order],
        patient_ids: Optional[list[str]] = None,
        department: Optional[str] = None,
        hospital: Optional[str] = None
    ) -> list[AlignmentResult]:
        """
        对所有患者或指定患者进行对齐

        Args:
            progress_notes: 所有病程记录
            orders: 所有医嘱
            patient_ids: 要对齐的患者ID列表，如果为 None 则对齐所有患者
            department: 按科室过滤（可选）
            hospital: 按院区过滤（可选）

        Returns:
            所有对齐结果列表
        """
        if not progress_notes:
            raise AlignmentEngineError("病程记录列表为空")

        if not orders:
            raise AlignmentEngineError("医嘱列表为空")

        # 按患者分组
        notes_by_patient: dict[str, list[ProgressNote]] = {}
        for note in progress_notes:
            if patient_ids and note.patient_id not in patient_ids:
                continue
            if department and note.department != department:
                continue
            if hospital and note.hospital != hospital:
                continue
            if note.patient_id not in notes_by_patient:
                notes_by_patient[note.patient_id] = []
            notes_by_patient[note.patient_id].append(note)

        orders_by_patient: dict[str, list[Order]] = {}
        for order in orders:
            if patient_ids and order.patient_id not in patient_ids:
                continue
            if department and order.department != department:
                continue
            if hospital and order.hospital != hospital:
                continue
            if order.patient_id not in orders_by_patient:
                orders_by_patient[order.patient_id] = []
            orders_by_patient[order.patient_id].append(order)

        results = []
        # 获取需要处理的患者ID
        target_patient_ids = patient_ids if patient_ids else set(notes_by_patient.keys())

        for patient_id in target_patient_ids:
            patient_notes = notes_by_patient.get(patient_id, [])
            patient_orders = orders_by_patient.get(patient_id, [])

            # 边界情况：患者有病程记录但无医嘱
            if patient_notes and not patient_orders:
                for note in patient_notes:
                    results.append(AlignmentResult(
                        patient_id=patient_id,
                        progress_note=note,
                        matched_orders=[],
                        time_window_days=self.time_window_days
                    ))
            elif patient_notes and patient_orders:
                # 正常对齐
                aligned = self.align_by_patient(patient_id, patient_notes, patient_orders)
                results.extend(aligned)

        return results

    def get_alignment_summary(self, results: list[AlignmentResult]) -> dict:
        """
        获取对齐结果汇总统计

        Args:
            results: 对齐结果列表

        Returns:
            包含汇总信息的字典
        """
        total_notes = len(results)
        notes_with_matched_orders = sum(1 for r in results if len(r.matched_orders) > 0)
        total_matched_orders = sum(len(r.matched_orders) for r in results)

        # 按医嘱类型统计
        orders_by_type: dict[str, int] = {}
        for result in results:
            for order in result.matched_orders:
                type_value = order.order_type.value if hasattr(order.order_type, 'value') else str(order.order_type)
                orders_by_type[type_value] = orders_by_type.get(type_value, 0) + 1

        return {
            "total_notes": total_notes,
            "notes_with_matched_orders": notes_with_matched_orders,
            "notes_without_matched_orders": total_notes - notes_with_matched_orders,
            "total_matched_orders": total_matched_orders,
            "match_rate": notes_with_matched_orders / total_notes if total_notes > 0 else 0,
            "orders_by_type": orders_by_type
        }


def align_by_patient(
    patient_id: str,
    progress_notes: list[ProgressNote],
    orders: list[Order],
    time_window_days: int = 7
) -> list[AlignmentResult]:
    """
    便捷函数：将同一患者的医嘱和病程记录按时间窗口对齐

    Args:
        patient_id: 患者ID
        progress_notes: 该患者的所有病程记录
        orders: 该患者的所有医嘱
        time_window_days: 时间窗口天数

    Returns:
        对齐结果列表
    """
    engine = AlignmentEngine(time_window_days=time_window_days)
    return engine.align_by_patient(patient_id, progress_notes, orders)


def align_all(
    progress_notes: list[ProgressNote],
    orders: list[Order],
    patient_ids: Optional[list[str]] = None,
    department: Optional[str] = None,
    hospital: Optional[str] = None,
    time_window_days: int = 7
) -> list[AlignmentResult]:
    """
    便捷函数：对所有患者或指定患者进行对齐

    Args:
        progress_notes: 所有病程记录
        orders: 所有医嘱
        patient_ids: 要对齐的患者ID列表，如果为 None 则对齐所有患者
        department: 按科室过滤（可选）
        hospital: 按院区过滤（可选）
        time_window_days: 时间窗口天数

    Returns:
        所有对齐结果列表
    """
    engine = AlignmentEngine(time_window_days=time_window_days)
    return engine.align_all(progress_notes, orders, patient_ids, department, hospital)