"""
测试数据模型模块
"""

import pytest
from datetime import datetime
from pydantic import ValidationError

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import (
    OrderType, OrderStatus, DriftType, Severity,
    Order, IntentClaim, Section, ProgressNote,
    AlignmentResult, DriftCase, DriftReport, PatientSummary
)


class TestEnums:
    """测试枚举类型"""

    def test_order_type_values(self):
        """测试医嘱类型枚举值"""
        assert OrderType.MEDICATION.value == "medication"
        assert OrderType.EXAMINATION.value == "examination"
        assert OrderType.LABORATORY.value == "laboratory"
        assert OrderType.PROCEDURE.value == "procedure"
        assert OrderType.NURSING.value == "nursing"
        assert OrderType.DIET.value == "diet"
        assert OrderType.OTHER.value == "other"

    def test_order_status_values(self):
        """测试医嘱状态枚举值"""
        assert OrderStatus.PENDING.value == "pending"
        assert OrderStatus.EXECUTED.value == "executed"
        assert OrderStatus.CANCELLED.value == "cancelled"
        assert OrderStatus.COMPLETED.value == "completed"

    def test_drift_type_values(self):
        """测试漂移类型枚举值"""
        assert DriftType.DRUG_CHANGE.value == "drug_change"
        assert DriftType.DRUG_DOSE_CHANGE.value == "drug_dose_change"
        assert DriftType.EXAM_MISSED.value == "exam_missed"
        assert DriftType.SURGERY_MISSED.value == "surgery_missed"
        assert DriftType.TIME_CONFLICT.value == "time_conflict"
        assert DriftType.OMISSION.value == "omission"
        assert DriftType.CONTENT_CONFLICT.value == "content_conflict"

    def test_severity_values(self):
        """测试严重程度枚举值"""
        assert Severity.HIGH.value == "high"
        assert Severity.MEDIUM.value == "medium"
        assert Severity.LOW.value == "low"


class TestOrder:
    """测试医嘱数据模型"""

    def test_order_creation_valid(self):
        """测试创建有效的医嘱"""
        order = Order(
            id="O001",
            patient_id="P001",
            doctor_id="D001",
            order_time=datetime(2024, 1, 15, 10, 30, 0),
            content="阿司匹林 100mg qd",
            order_type=OrderType.MEDICATION,
            status=OrderStatus.PENDING
        )
        assert order.id == "O001"
        assert order.patient_id == "P001"
        assert order.doctor_id == "D001"
        assert order.content == "阿司匹林 100mg qd"
        assert order.order_type == "medication"  # use_enum_values
        assert order.status == "pending"

    def test_order_creation_missing_required_field(self):
        """测试创建医嘱缺少必填字段"""
        with pytest.raises(ValidationError):
            Order(
                id="O001",
                patient_id="P001",
                doctor_id="D001",
                order_time=datetime(2024, 1, 15, 10, 30, 0),
                content="阿司匹林 100mg qd",
                order_type=OrderType.MEDICATION,
                # 缺少 status
            )


class TestIntentClaim:
    """测试治疗意图声明模型"""

    def test_intent_claim_creation_valid(self):
        """测试创建有效的意图声明"""
        intent = IntentClaim(
            intent_text="继续抗血小板治疗",
            confidence=0.9,
            related_diagnosis="冠心病"
        )
        assert intent.intent_text == "继续抗血小板治疗"
        assert intent.confidence == 0.9
        assert intent.related_diagnosis == "冠心病"

    def test_intent_claim_confidence_bounds(self):
        """测试置信度边界"""
        # 置信度为 0
        intent = IntentClaim(intent_text="test", confidence=0.0)
        assert intent.confidence == 0.0

        # 置信度为 1
        intent = IntentClaim(intent_text="test", confidence=1.0)
        assert intent.confidence == 1.0

        # 置信度超出范围应报错
        with pytest.raises(ValidationError):
            IntentClaim(intent_text="test", confidence=1.5)

        with pytest.raises(ValidationError):
            IntentClaim(intent_text="test", confidence=-0.1)


class TestSection:
    """测试病程记录段落模型"""

    def test_section_creation_valid(self):
        """测试创建有效的段落"""
        section = Section(
            section_type="chief_complaint",
            content="主诉：反复头晕3天",
            time_reference=datetime(2024, 1, 15)
        )
        assert section.section_type == "chief_complaint"
        assert section.content == "主诉：反复头晕3天"
        assert section.time_reference == datetime(2024, 1, 15)

    def test_section_optional_time_reference(self):
        """测试段落时间参考为可选"""
        section = Section(
            section_type="progress",
            content="今日病程记录"
        )
        assert section.time_reference is None


class TestProgressNote:
    """测试病程记录模型"""

    def test_progress_note_creation_valid(self):
        """测试创建有效的病程记录"""
        note = ProgressNote(
            id="N001",
            patient_id="P001",
            doctor_id="D001",
            note_time=datetime(2024, 1, 15, 10, 0, 0),
            sections=[
                Section(section_type="chief_complaint", content="主诉：头晕"),
                Section(section_type="treatment_plan", content="治疗计划：继续抗血小板治疗")
            ],
            intent_claims=[
                IntentClaim(intent_text="继续抗血小板治疗", confidence=0.9)
            ]
        )
        assert note.id == "N001"
        assert note.patient_id == "P001"
        assert len(note.sections) == 2
        assert len(note.intent_claims) == 1

    def test_progress_note_get_full_text(self):
        """测试获取完整病程记录文本"""
        note = ProgressNote(
            id="N001",
            patient_id="P001",
            doctor_id="D001",
            note_time=datetime(2024, 1, 15),
            sections=[
                Section(section_type="chief_complaint", content="主诉：头晕"),
                Section(section_type="treatment_plan", content="治疗计划：继续治疗")
            ]
        )
        full_text = note.get_full_text()
        assert "主诉：头晕" in full_text
        assert "治疗计划：继续治疗" in full_text

    def test_progress_note_empty_sections(self):
        """测试空段落列表"""
        note = ProgressNote(
            id="N001",
            patient_id="P001",
            doctor_id="D001",
            note_time=datetime(2024, 1, 15)
        )
        assert note.get_full_text() == ""


class TestAlignmentResult:
    """测试对齐结果模型"""

    def test_alignment_result_creation(self):
        """测试创建对齐结果"""
        note = ProgressNote(
            id="N001",
            patient_id="P001",
            doctor_id="D001",
            note_time=datetime(2024, 1, 15)
        )
        order = Order(
            id="O001",
            patient_id="P001",
            doctor_id="D001",
            order_time=datetime(2024, 1, 15),
            content="阿司匹林",
            order_type=OrderType.MEDICATION,
            status=OrderStatus.EXECUTED
        )

        result = AlignmentResult(
            patient_id="P001",
            progress_note=note,
            matched_orders=[order],
            time_window_days=7
        )
        assert result.patient_id == "P001"
        assert result.progress_note == note
        assert len(result.matched_orders) == 1
        assert result.time_window_days == 7


class TestDriftCase:
    """测试漂移案例模型"""

    def test_drift_case_creation(self):
        """测试创建漂移案例"""
        intent = IntentClaim(
            intent_text="继续阿司匹林治疗",
            confidence=0.9
        )

        drift_case = DriftCase(
            patient_id="P001",
            doctor_id="D001",
            drift_time=datetime(2024, 1, 15),
            claimed_intent=intent,
            actual_orders=[],
            drift_type=DriftType.OMISSION,
            severity=Severity.HIGH,
            description="病程记录描述继续阿司匹林，但无相关医嘱",
            suggested_action="请补开医嘱"
        )
        assert drift_case.patient_id == "P001"
        assert drift_case.drift_type == "omission"
        assert drift_case.severity == "high"


class TestDriftReport:
    """测试漂移报告模型"""

    def test_drift_report_creation(self):
        """测试创建漂移报告"""
        intent = IntentClaim(
            intent_text="继续阿司匹林",
            confidence=0.9
        )
        drift_case = DriftCase(
            patient_id="P001",
            doctor_id="D001",
            drift_time=datetime(2024, 1, 15),
            claimed_intent=intent,
            actual_orders=[],
            drift_type=DriftType.OMISSION,
            severity=Severity.HIGH,
            description="test"
        )

        report = DriftReport(
            total_patients=10,
            total_drift_cases=2,
            drift_by_type={"omission": 1, "exam_missed": 1},
            drift_by_severity={"high": 1, "medium": 1},
            drift_cases=[drift_case]
        )

        assert report.total_patients == 10
        assert report.total_drift_cases == 2
        assert report.drift_by_type["omission"] == 1
        assert len(report.drift_cases) == 1


class TestPatientSummary:
    """测试患者数据摘要模型"""

    def test_patient_summary_creation(self):
        """测试创建患者摘要"""
        summary = PatientSummary(
            patient_id="P001",
            total_orders=10,
            total_notes=5,
            order_types=[OrderType.MEDICATION, OrderType.EXAMINATION],
            has_drift=True,
            drift_count=2
        )
        assert summary.patient_id == "P001"
        assert summary.total_orders == 10
        assert summary.has_drift is True
        assert summary.drift_count == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
