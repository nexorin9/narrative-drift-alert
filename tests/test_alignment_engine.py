"""
测试患者维度数据对齐模块
"""

import pytest
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.alignment_engine import (
    AlignmentEngine, align_by_patient, align_all,
    AlignmentEngineError
)
from src.models import (
    Order, OrderType, OrderStatus,
    ProgressNote, Section
)


def create_test_order(order_id, patient_id, doctor_id, order_time, content, order_type=OrderType.MEDICATION):
    """创建测试医嘱"""
    return Order(
        id=order_id,
        patient_id=patient_id,
        doctor_id=doctor_id,
        order_time=order_time,
        content=content,
        order_type=order_type,
        status=OrderStatus.EXECUTED
    )


def create_test_note(note_id, patient_id, doctor_id, note_time, sections=None, intent_claims=None):
    """创建测试病程记录"""
    return ProgressNote(
        id=note_id,
        patient_id=patient_id,
        doctor_id=doctor_id,
        note_time=note_time,
        sections=sections or [Section(section_type="progress", content="病程记录")],
        intent_claims=intent_claims or []
    )


class TestAlignmentEngine:
    """测试对齐引擎"""

    def test_align_by_patient_normal(self):
        """测试正常对齐"""
        engine = AlignmentEngine(time_window_days=7)

        notes = [
            create_test_note("N001", "P001", "D001",
                            datetime(2024, 1, 15, 10, 0, 0),
                            sections=[Section(section_type="progress", content="继续阿司匹林治疗")])
        ]

        orders = [
            create_test_order("O001", "P001", "D001",
                             datetime(2024, 1, 14, 10, 0, 0),
                             "阿司匹林 100mg qd")
        ]

        results = engine.align_by_patient("P001", notes, orders)

        assert len(results) == 1
        assert results[0].patient_id == "P001"
        assert len(results[0].matched_orders) == 1
        assert results[0].matched_orders[0].id == "O001"

    def test_align_by_patient_no_orders(self):
        """测试无医嘱情况"""
        engine = AlignmentEngine(time_window_days=7)

        notes = [
            create_test_note("N001", "P001", "D001",
                            datetime(2024, 1, 15, 10, 0, 0))
        ]

        orders = []

        results = engine.align_by_patient("P001", notes, orders)

        assert len(results) == 1
        assert len(results[0].matched_orders) == 0

    def test_align_by_patient_no_notes(self):
        """测试无病程记录情况"""
        engine = AlignmentEngine(time_window_days=7)

        notes = []
        orders = [
            create_test_order("O001", "P001", "D001",
                             datetime(2024, 1, 15, 10, 0, 0),
                             "阿司匹林")
        ]

        with pytest.raises(AlignmentEngineError, match="无病程记录"):
            engine.align_by_patient("P001", notes, orders)

    def test_align_by_patient_empty_patient_id(self):
        """测试空患者 ID"""
        engine = AlignmentEngine(time_window_days=7)

        with pytest.raises(AlignmentEngineError, match="患者ID不能为空"):
            engine.align_by_patient("", [], [])

    def test_align_by_patient_orders_outside_window(self):
        """测试医嘱在时间窗口外"""
        engine = AlignmentEngine(time_window_days=7)

        notes = [
            create_test_note("N001", "P001", "D001",
                            datetime(2024, 1, 15, 10, 0, 0))
        ]

        # 医嘱在10天前，超出7天窗口
        orders = [
            create_test_order("O001", "P001", "D001",
                             datetime(2024, 1, 5, 10, 0, 0),
                             "阿司匹林")
        ]

        results = engine.align_by_patient("P001", notes, orders)

        assert len(results) == 1
        assert len(results[0].matched_orders) == 0

    def test_align_by_patient_multiple_notes_orders(self):
        """测试多个病程记录和医嘱"""
        engine = AlignmentEngine(time_window_days=7)

        notes = [
            create_test_note("N001", "P001", "D001", datetime(2024, 1, 10)),
            create_test_note("N002", "P001", "D001", datetime(2024, 1, 15)),
            create_test_note("N003", "P001", "D001", datetime(2024, 1, 20)),
        ]

        orders = [
            create_test_order("O001", "P001", "D001", datetime(2024, 1, 9), "医嘱1"),
            create_test_order("O002", "P001", "D001", datetime(2024, 1, 14), "医嘱2"),
            create_test_order("O003", "P001", "D001", datetime(2024, 1, 21), "医嘱3"),
        ]

        results = engine.align_by_patient("P001", notes, orders)

        assert len(results) == 3
        # N001 (1月10日) 应该匹配 O001 (1月9日，在±7天内)
        # 注意：O002 (1月14日) 也在 ±7 天范围内 (1月10±7 = 1月3-17)
        assert len(results[0].matched_orders) == 2
        # N002 (1月15日) 应该匹配 O001、O002、O003 都在 ±7 天范围内
        assert len(results[1].matched_orders) == 3
        # N003 (1月20日) 应该匹配 O002 和 O003 (都在±7天内)
        assert len(results[2].matched_orders) == 2

    def test_align_all_normal(self):
        """测试对齐所有患者"""
        engine = AlignmentEngine(time_window_days=7)

        notes = [
            create_test_note("N001", "P001", "D001", datetime(2024, 1, 15)),
            create_test_note("N002", "P002", "D001", datetime(2024, 1, 15)),
        ]

        orders = [
            create_test_order("O001", "P001", "D001", datetime(2024, 1, 14), "医嘱1"),
            create_test_order("O002", "P002", "D001", datetime(2024, 1, 14), "医嘱2"),
        ]

        results = engine.align_all(notes, orders)

        assert len(results) == 2
        # 获取所有患者 ID
        patient_ids = set(r.patient_id for r in results)
        assert patient_ids == {"P001", "P002"}

    def test_align_all_with_patient_ids_filter(self):
        """测试按患者 ID 列表过滤"""
        engine = AlignmentEngine(time_window_days=7)

        notes = [
            create_test_note("N001", "P001", "D001", datetime(2024, 1, 15)),
            create_test_note("N002", "P002", "D001", datetime(2024, 1, 15)),
        ]

        orders = [
            create_test_order("O001", "P001", "D001", datetime(2024, 1, 14), "医嘱1"),
            create_test_order("O002", "P002", "D001", datetime(2024, 1, 14), "医嘱2"),
        ]

        results = engine.align_all(notes, orders, patient_ids=["P001"])

        assert len(results) == 1
        assert results[0].patient_id == "P001"

    def test_align_all_empty_notes(self):
        """测试空病程记录列表"""
        engine = AlignmentEngine(time_window_days=7)

        with pytest.raises(AlignmentEngineError, match="病程记录列表为空"):
            engine.align_all([], [])

    def test_align_all_empty_orders(self):
        """测试空医嘱列表"""
        engine = AlignmentEngine(time_window_days=7)

        notes = [create_test_note("N001", "P001", "D001", datetime(2024, 1, 15))]

        with pytest.raises(AlignmentEngineError, match="医嘱列表为空"):
            engine.align_all(notes, [])

    def test_get_alignment_summary(self):
        """测试对齐结果汇总"""
        engine = AlignmentEngine(time_window_days=7)

        notes = [
            create_test_note("N001", "P001", "D001", datetime(2024, 1, 15)),
            create_test_note("N002", "P001", "D001", datetime(2024, 1, 16)),
        ]

        orders = [
            create_test_order("O001", "P001", "D001", datetime(2024, 1, 14), "阿司匹林", OrderType.MEDICATION),
            create_test_order("O002", "P001", "D001", datetime(2024, 1, 15), "血常规", OrderType.LABORATORY),
        ]

        results = engine.align_by_patient("P001", notes, orders)
        summary = engine.get_alignment_summary(results)

        assert summary["total_notes"] == 2
        assert summary["notes_with_matched_orders"] == 2
        assert summary["notes_without_matched_orders"] == 0
        # 两次对齐总共匹配的医嘱数
        assert summary["total_matched_orders"] == 4  # N001 matches O001,O002; N002 matches O001,O002
        assert "medication" in summary["orders_by_type"]
        assert "laboratory" in summary["orders_by_type"]


class TestAlignByPatientFunction:
    """测试便捷函数 align_by_patient"""

    def test_convenience_function(self):
        """测试便捷函数"""
        notes = [create_test_note("N001", "P001", "D001", datetime(2024, 1, 15))]
        orders = [create_test_order("O001", "P001", "D001", datetime(2024, 1, 14), "医嘱")]

        results = align_by_patient("P001", notes, orders, time_window_days=7)

        assert len(results) == 1
        assert results[0].patient_id == "P001"


class TestAlignAllFunction:
    """测试便捷函数 align_all"""

    def test_convenience_function(self):
        """测试便捷函数"""
        notes = [
            create_test_note("N001", "P001", "D001", datetime(2024, 1, 15)),
            create_test_note("N002", "P002", "D001", datetime(2024, 1, 15)),
        ]
        orders = [
            create_test_order("O001", "P001", "D001", datetime(2024, 1, 14), "医嘱1"),
            create_test_order("O002", "P002", "D001", datetime(2024, 1, 14), "医嘱2"),
        ]

        results = align_all(notes, orders, time_window_days=7)

        assert len(results) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
