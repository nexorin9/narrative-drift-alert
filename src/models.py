"""
数据模型定义
医嘱-病程记录叙事漂移警报器
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class OrderType(str, Enum):
    """医嘱类型枚举"""
    MEDICATION = "medication"           # 药物医嘱
    EXAMINATION = "examination"         # 检查医嘱
    LABORATORY = "laboratory"            # 检验医嘱
    PROCEDURE = "procedure"              # 手术/操作医嘱
    NURSING = "nursing"                 # 护理医嘱
    DIET = "diet"                       # 饮食医嘱
    OTHER = "other"                      # 其他医嘱


class OrderStatus(str, Enum):
    """医嘱状态枚举"""
    PENDING = "pending"                 # 待执行
    EXECUTED = "executed"               # 已执行
    CANCELLED = "cancelled"             # 已取消
    COMPLETED = "completed"             # 已完成


class DriftType(str, Enum):
    """漂移类型枚举"""
    DRUG_CHANGE = "drug_change"          # 药物变更漂移（说继续但改了药）
    DRUG_DOSE_CHANGE = "drug_dose_change"  # 药物剂量漂移
    EXAM_MISSED = "exam_missed"         # 检查遗漏漂移（记录提及但无医嘱）
    SURGERY_MISSED = "surgery_missed"   # 手术遗漏漂移（记录说手术但无医嘱）
    TIME_CONFLICT = "time_conflict"     # 时间矛盾（记录时间与医嘱时间不符）
    OMISSION = "omission"              # 关键医嘱遗漏
    CONTENT_CONFLICT = "content_conflict"  # 内容冲突


class Severity(str, Enum):
    """漂移严重程度枚举"""
    HIGH = "high"                       # 高风险
    MEDIUM = "medium"                   # 中风险
    LOW = "low"                         # 低风险


class Order(BaseModel):
    """医嘱数据模型"""
    id: str = Field(..., description="医嘱唯一标识")
    patient_id: str = Field(..., description="患者ID")
    doctor_id: str = Field(..., description="医生ID")
    department: Optional[str] = Field(None, description="科室名称")
    hospital: Optional[str] = Field(None, description="院区/医院名称")
    order_time: datetime = Field(..., description="医嘱开立时间")
    content: str = Field(..., description="医嘱内容")
    order_type: OrderType = Field(..., description="医嘱类型")
    status: OrderStatus = Field(..., description="医嘱状态")

    class Config:
        use_enum_values = True


class IntentClaim(BaseModel):
    """从病程记录中提取的治疗意图声明"""
    intent_text: str = Field(..., description="意图描述文本")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度")
    related_diagnosis: Optional[str] = Field(None, description="相关诊断")


class Section(BaseModel):
    """病程记录段落"""
    section_type: str = Field(..., description="段落类型（如：主诉、现病史、检查、治疗计划等）")
    content: str = Field(..., description="段落内容")
    time_reference: Optional[datetime] = Field(None, description="段落中提及的时间参考点")


class ProgressNote(BaseModel):
    """病程记录数据模型"""
    id: str = Field(..., description="病程记录唯一标识")
    patient_id: str = Field(..., description="患者ID")
    doctor_id: str = Field(..., description="医生ID")
    department: Optional[str] = Field(None, description="科室名称")
    hospital: Optional[str] = Field(None, description="院区/医院名称")
    note_time: datetime = Field(..., description="记录时间")
    sections: list[Section] = Field(default_factory=list, description="记录段落列表")
    intent_claims: list[IntentClaim] = Field(default_factory=list, description="提取的治疗意图声明")

    def get_full_text(self) -> str:
        """获取完整病程记录文本"""
        return "\n".join(s.content for s in self.sections)


class AlignmentResult(BaseModel):
    """对齐结果数据模型"""
    patient_id: str = Field(..., description="患者ID")
    progress_note: ProgressNote = Field(..., description="对齐的病程记录")
    matched_orders: list[Order] = Field(default_factory=list, description="匹配的医嘱列表")
    time_window_days: int = Field(..., description="时间窗口天数")


class DriftCase(BaseModel):
    """漂移案例数据模型"""
    patient_id: str = Field(..., description="患者ID")
    doctor_id: str = Field(..., description="医生ID")
    department: Optional[str] = Field(None, description="科室名称")
    hospital: Optional[str] = Field(None, description="院区/医院名称")
    drift_time: datetime = Field(..., description="漂移发生时间")
    claimed_intent: IntentClaim = Field(..., description="声称的治疗意图")
    actual_orders: list[Order] = Field(default_factory=list, description="实际执行的医嘱")
    drift_type: DriftType = Field(..., description="漂移类型")
    severity: Severity = Field(..., description="严重程度")
    description: str = Field(..., description="漂移描述")
    suggested_action: str = Field(default="", description="建议操作")


class DriftReport(BaseModel):
    """漂移报告数据模型"""
    total_patients: int = Field(..., description="分析的患者总数")
    total_drift_cases: int = Field(..., description="检测到的漂移案例总数")
    drift_by_type: dict[str, int] = Field(default_factory=dict, description="按类型统计的漂移数量")
    drift_by_severity: dict[str, int] = Field(default_factory=dict, description="按严重程度统计的漂移数量")
    drift_by_department: dict[str, int] = Field(default_factory=dict, description="按科室统计的漂移数量")
    drift_by_hospital: dict[str, int] = Field(default_factory=dict, description="按院区统计的漂移数量")
    drift_cases: list[DriftCase] = Field(default_factory=list, description="漂移案例列表")
    generated_at: datetime = Field(default_factory=datetime.now, description="报告生成时间")


class PatientSummary(BaseModel):
    """患者数据摘要"""
    patient_id: str = Field(..., description="患者ID")
    total_orders: int = Field(default=0, description="医嘱总数")
    total_notes: int = Field(default=0, description="病程记录总数")
    order_types: list[OrderType] = Field(default_factory=list, description="医嘱类型列表")
    has_drift: bool = Field(default=False, description="是否存在漂移")
    drift_count: int = Field(default=0, description="漂移次数")
