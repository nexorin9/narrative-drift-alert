"""
漂移检测引擎
对比 HIS 医嘱数据与电子病历病程记录文本，自动检测叙事漂移
"""

import re
from datetime import datetime, timedelta
from typing import Optional

from .models import (
    AlignmentResult,
    DriftCase,
    DriftReport,
    DriftType,
    IntentClaim,
    Order,
    OrderType,
    Severity,
)


class DriftDetectorError(Exception):
    """漂移检测引擎异常"""
    pass


# 药物相关关键词（用于意图匹配）
DRUG_KEYWORDS = [
    "阿司匹林", "氯吡格雷", "替格瑞洛", "替罗非班",
    "瑞舒伐他汀", "阿托伐他汀", "辛伐他汀", "匹伐他汀",
    "美托洛尔", "比索洛尔", "卡维地洛", "拉贝洛尔",
    "贝那普利", "福辛普利", "培哚普利", "缬沙坦", "坎地沙坦", "奥美沙坦",
    "氨氯地平", "硝苯地平", "非洛地平", "左氨氯地平",
    "呋塞米", "螺内酯", "氢氯噻嗪", "托拉塞米",
    "二甲双胍", "格列美脲", "格列齐特", "胰岛素",
    "头孢", "青霉素", "阿莫西林", "红霉素", "左氧氟沙星", "莫西沙星",
    "奥美拉唑", "兰索拉唑", "泮托拉唑", "雷贝拉唑",
    "地西泮", "艾司唑仑", "阿普唑仑", "唑吡坦",
    "曲马多", "吗啡", "芬太尼", "杜冷丁",
    "肝素", "低分子肝素", "华法林", "利伐沙班", "达比加群",
    "硝酸甘油", "单硝酸异山梨酯", "速效救心丸", "复方丹参",
]

# 检查/手术相关关键词
EXAM_KEYWORDS = [
    "心电图", "动态心电图", "心超", "超声心动图", "心脏超声",
    "冠脉造影", "冠脉CT", "CTA", "CT", "MRI", "核磁共振",
    "胸片", "胸腹CT", "腹部B超", "肝胆胰脾B超",
    "血常规", "尿常规", "便常规", "生化", "凝血功能", "心肌酶",
    "BNP", "NT-proBNP", "TnI", "TnT", "CK", "CK-MB",
    "造影", "介入", "PCI", "支架",
]

# 手术相关关键词
SURGERY_KEYWORDS = [
    "手术", "开胸", "搭桥", "冠脉搭桥", "CABG",
    "支架植入", "PCI", "起搏器", "射频消融",
]


def extract_drug_info_from_text(text: str) -> dict:
    """
    从文本中提取药物信息

    Returns:
        包含 drug_name, dose, frequency 的字典
    """
    drug_info = {"drug_name": None, "dose": None, "frequency": None, "raw_text": None}

    if not text:
        return drug_info

    # 匹配药物名称（优先长词匹配）
    found_drug = None
    for drug in DRUG_KEYWORDS:
        if drug in text:
            if found_drug is None or len(drug) > len(found_drug):
                found_drug = drug

    if found_drug:
        drug_info["drug_name"] = found_drug
        drug_info["raw_text"] = found_drug

        # 提取剂量（匹配如 "100mg", "10 mg", "0.5g" 等）
        dose_pattern = rf'{re.escape(found_drug)}[^\d]*(\d+(?:\.\d+)?)\s*(?:mg|g|ml|ug|mcg|万单位)'
        dose_match = re.search(dose_pattern, text)
        if dose_match:
            drug_info["dose"] = dose_match.group(1) + text[dose_match.span()[1]:dose_match.span()[1]+2]

        # 提取频次（匹配如 "qd", "bid", "tid", "qn", "bid" 等中英文频次）
        freq_pattern = r'(?:qd|bid|tid|qid|qn|qw|口服|静脉|皮下|肌注|泵入|每次|每日|每周)'
        freq_match = re.search(freq_pattern, text)
        if freq_match:
            drug_info["frequency"] = freq_match.group(0)

    return drug_info


def extract_exam_info_from_text(text: str) -> dict:
    """
    从文本中提取检查/手术信息

    Returns:
        包含 exam_type, exam_name 的字典
    """
    exam_info = {"exam_type": None, "exam_name": None, "raw_text": None}

    if not text:
        return exam_info

    # 优先检查关键词
    for keyword in EXAM_KEYWORDS + SURGERY_KEYWORDS:
        if keyword in text:
            exam_info["exam_name"] = keyword
            exam_info["raw_text"] = keyword
            if keyword in SURGERY_KEYWORDS:
                exam_info["exam_type"] = "surgery"
            else:
                exam_info["exam_type"] = "exam"
            break

    return exam_info


def check_drug_continuation_intent(intent_text: str) -> tuple[bool, str]:
    """
    检查意图是否描述"继续"某种药物治疗

    Returns:
        (is_continuation, drug_name)
    """
    if not intent_text:
        return False, ""

    # 继续当前药物的表述
    continuation_patterns = [
        r"继续.*?(?:药物|治疗|用药)?(阿司匹林|氯吡格雷|替格瑞洛|他汀|美托洛尔|贝那普利|氨氯地平|二甲双胍|胰岛素|肝素|硝酸甘油|奥美拉唑)",
        r"(?:维持|保持).*?(?:药物|治疗|用药)?(阿司匹林|氯吡格雷|替格瑞洛|他汀|美托洛尔|贝那普利|氨氯地平|二甲双胍|胰岛素|肝素|硝酸甘油|奥美拉唑)",
        r"(?:目前|现有|当前)(?:药物|治疗|用药)?.*?(?:继续|维持)(.+?)(?:\d|mg|qd|bid|tid|$)",
        r"按原方案.*?(?:继续|维持)",
    ]

    for pattern in continuation_patterns:
        match = re.search(pattern, intent_text)
        if match:
            if match.groups():
                drug = match.group(1) if match.group(1) else match.group(0)
            else:
                drug = match.group(0) if match.groups() else ""
            return True, drug

    return False, ""


def check_drug_change_intent(intent_text: str) -> dict:
    """
    检查意图是否描述药物变更

    Returns:
        dict with change_type ("add", "remove", "replace", "adjust_dose"), drug_name, new_drug (if replace)
    """
    result = {"has_change": False, "change_type": None, "drug_name": "", "new_drug": "", "dose": None}

    if not intent_text:
        return result

    # 增加药物
    if re.search(r"(?:加用|新增|增加|联用|联合|加用|加上)(.+?)(?:\d|mg|qd|bid|tid|$)", intent_text):
        result["has_change"] = True
        result["change_type"] = "add"
        match = re.search(r"(?:加用|新增|增加|联用|联合)(.+?)(?:\d|mg|qd|bid|tid|$)", intent_text)
        if match:
            result["drug_name"] = match.group(1).strip()
        return result

    # 替换药物
    if re.search(r"(?:换用|改为|更换|替换)(.+?)(?:替代|换为)(.+?)(?:\d|mg|$)", intent_text):
        result["has_change"] = True
        result["change_type"] = "replace"
        match = re.search(r"(?:换用|改为|更换|替换)(.+?)(?:替代|换为)?(.+?)(?:\d|mg|$)", intent_text)
        if match:
            result["drug_name"] = match.group(1).strip()
            result["new_drug"] = match.group(2).strip()
        return result

    # 调整剂量
    if re.search(r"(?:增加|减少|加大|减小|调整)(?:剂量)?(\d+(?:\.\d+)?)", intent_text):
        result["has_change"] = True
        result["change_type"] = "adjust_dose"
        match = re.search(r"(?:增加|减少|加大|减小|调整)(?:剂量)?(\d+(?:\.\d+)?)", intent_text)
        if match:
            result["dose"] = match.group(1)
        return result

    return result


def find_drug_orders_in_list(orders: list[Order], drug_name: str) -> list[Order]:
    """在医嘱列表中查找包含特定药物的医嘱"""
    if not drug_name or not orders:
        return []

    found = []
    for order in orders:
        if order.order_type == OrderType.MEDICATION and drug_name in order.content:
            found.append(order)
    return found


def find_exam_orders_in_list(orders: list[Order], exam_name: str) -> list[Order]:
    """在医嘱列表中查找包含特定检查的医嘱"""
    if not exam_name or not orders:
        return []

    found = []
    for order in orders:
        if order.order_type in (OrderType.EXAMINATION, OrderType.LABORATORY, OrderType.PROCEDURE):
            if exam_name in order.content:
                found.append(order)
    return found


def find_surgery_orders_in_list(orders: list[Order]) -> list[Order]:
    """在医嘱列表中查找手术相关医嘱"""
    found = []
    for order in orders:
        if order.order_type == OrderType.PROCEDURE:
            for keyword in SURGERY_KEYWORDS:
                if keyword in order.content:
                    found.append(order)
                    break
    return found


def detect_drug_change_drift(
    intent: IntentClaim,
    orders: list[Order],
    patient_id: str,
    doctor_id: str,
    department: Optional[str],
    hospital: Optional[str],
    drift_time: datetime
) -> Optional[DriftCase]:
    """
    检测药物变更漂移：意图说继续某药，但实际医嘱中该药被变更或停用

    Args:
        intent: 声称的治疗意图
        orders: 实际医嘱列表
        patient_id: 患者ID
        doctor_id: 医生ID
        department: 科室名称
        hospital: 院区名称
        drift_time: 漂移时间

    Returns:
        DriftCase 如果检测到漂移，否则返回 None
    """
    if not orders:
        return None

    intent_text = intent.intent_text
    if not intent_text:
        return None

    # 检查是否有"继续"意图
    is_continuation, continuation_drug = check_drug_continuation_intent(intent_text)

    if is_continuation and continuation_drug:
        # 查找该药物在医嘱中的情况
        drug_orders = find_drug_orders_in_list(orders, continuation_drug)

        if not drug_orders:
            # 意图说继续但完全没有该药 - 可能是停药遗漏
            return DriftCase(
                patient_id=patient_id,
                doctor_id=doctor_id,
                department=department,
                hospital=hospital,
                drift_time=drift_time,
                claimed_intent=intent,
                actual_orders=[],
                drift_type=DriftType.OMISSION,
                severity=Severity.HIGH,
                description=f"病程记录描述「继续{continuation_drug}」，但时间窗口内无相关药物医嘱",
                suggested_action=f"请确认是否已停用{continuation_drug}，如需继续用药请补开医嘱"
            )

        # 检查剂量是否变更
        drug_info = extract_drug_info_from_text(intent_text)
        if drug_info["dose"]:
            for order in drug_orders:
                order_dose_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:mg|g|ml)', order.content)
                if order_dose_match:
                    order_dose = order_dose_match.group(1)
                    if drug_info["dose"] != order_dose:
                        # 剂量漂移
                        return DriftCase(
                            patient_id=patient_id,
                            doctor_id=doctor_id,
                            department=department,
                            hospital=hospital,
                            drift_time=drift_time,
                            claimed_intent=intent,
                            actual_orders=drug_orders,
                            drift_type=DriftType.DRUG_DOSE_CHANGE,
                            severity=Severity.MEDIUM,
                            description=f"病程记录描述继续{drug_info['drug_name']} {drug_info['dose']}，但实际医嘱剂量为 {order_dose}mg",
                            suggested_action="请确认剂量调整是否有记录，如为遗漏请补开医嘱"
                        )

    # 检查是否有"变更"意图
    change_info = check_drug_change_intent(intent_text)
    if change_info["has_change"]:
        drug_name = change_info["drug_name"]

        if change_info["change_type"] == "replace":
            # 换药：意图换成了新药，检查旧药是否仍然存在
            new_drug = change_info["new_drug"]
            old_drug_orders = find_drug_orders_in_list(orders, drug_name)
            new_drug_orders = find_drug_orders_in_list(orders, new_drug)

            if old_drug_orders and not new_drug_orders:
                return DriftCase(
                    patient_id=patient_id,
                    doctor_id=doctor_id,
                    department=department,
                    hospital=hospital,
                    drift_time=drift_time,
                    claimed_intent=intent,
                    actual_orders=old_drug_orders,
                    drift_type=DriftType.DRUG_CHANGE,
                    severity=Severity.HIGH,
                    description=f"病程记录描述换用{new_drug}替代{drug_name}，但{drug_name}仍在使用且未见{new_drug}医嘱",
                    suggested_action=f"请确认是否已完成{drug_name}的停药和{new_drug}的开立"
                )

    return None


def detect_exam_missed_drift(
    intent: IntentClaim,
    orders: list[Order],
    patient_id: str,
    doctor_id: str,
    department: Optional[str],
    hospital: Optional[str],
    drift_time: datetime
) -> Optional[DriftCase]:
    """
    检测检查遗漏漂移：意图描述计划进行检查，但实际无相应医嘱

    Args:
        intent: 声称的治疗意图
        orders: 实际医嘱列表
        patient_id: 患者ID
        doctor_id: 医生ID
        department: 科室名称
        hospital: 院区名称
        drift_time: 漂移时间

    Returns:
        DriftCase 如果检测到漂移，否则返回 None
    """
    if not orders:
        return None

    intent_text = intent.intent_text
    if not intent_text:
        return None

    # 检查是否提及检查意图
    exam_info = extract_exam_info_from_text(intent_text)

    if exam_info["exam_name"]:
        exam_orders = find_exam_orders_in_list(orders, exam_info["exam_name"])

        if not exam_orders:
            # 计划进行检查但无医嘱
            severity = Severity.HIGH if "造影" in exam_info["exam_name"] or "CT" in exam_info["exam_name"] else Severity.MEDIUM

            return DriftCase(
                patient_id=patient_id,
                doctor_id=doctor_id,
                department=department,
                hospital=hospital,
                drift_time=drift_time,
                claimed_intent=intent,
                actual_orders=[],
                drift_type=DriftType.EXAM_MISSED,
                severity=severity,
                description=f"病程记录描述计划「{exam_info['exam_name']}」，但时间窗口内无相关检查医嘱",
                suggested_action=f"请确认是否已开具{exam_info['exam_name']}医嘱，或在病程记录中说明原因"
            )

    return None


def detect_surgery_missed_drift(
    intent: IntentClaim,
    orders: list[Order],
    patient_id: str,
    doctor_id: str,
    department: Optional[str],
    hospital: Optional[str],
    drift_time: datetime
) -> Optional[DriftCase]:
    """
    检测手术遗漏漂移：意图描述计划进行手术，但实际无相应医嘱

    Args:
        intent: 声称的治疗意图
        orders: 实际医嘱列表
        patient_id: 患者ID
        doctor_id: 医生ID
        department: 科室名称
        hospital: 院区名称
        drift_time: 漂移时间

    Returns:
        DriftCase 如果检测到漂移，否则返回 None
    """
    if not orders:
        return None

    intent_text = intent.intent_text
    if not intent_text:
        return None

    # 检查是否提及手术意图
    has_surgery_intent = False
    surgery_keyword = None

    for keyword in SURGERY_KEYWORDS:
        if keyword in intent_text:
            has_surgery_intent = True
            surgery_keyword = keyword
            break

    if has_surgery_intent:
        surgery_orders = find_surgery_orders_in_list(orders)

        if not surgery_orders:
            return DriftCase(
                patient_id=patient_id,
                doctor_id=doctor_id,
                department=department,
                hospital=hospital,
                drift_time=drift_time,
                claimed_intent=intent,
                actual_orders=[],
                drift_type=DriftType.SURGERY_MISSED,
                severity=Severity.HIGH,
                description=f"病程记录描述计划「{surgery_keyword}」，但时间窗口内无相关手术医嘱",
                suggested_action="请确认手术计划及术前准备是否完成，或在病程记录中说明手术变更原因"
            )

    return None


def detect_time_conflict_drift(
    intent: IntentClaim,
    orders: list[Order],
    patient_id: str,
    doctor_id: str,
    department: Optional[str],
    hospital: Optional[str],
    note_time: datetime
) -> Optional[DriftCase]:
    """
    检测时间矛盾漂移：病程记录描述的时间与医嘱时间存在矛盾

    Args:
        intent: 声称的治疗意图
        orders: 实际医嘱列表
        patient_id: 患者ID
        doctor_id: 医生ID
        department: 科室名称
        hospital: 院区名称
        note_time: 病程记录时间

    Returns:
        DriftCase 如果检测到漂移，否则返回 None
    """
    if not orders:
        return None

    intent_text = intent.intent_text
    if not intent_text:
        return None

    # 检查是否有时间相关的表述（如 "今日"、"明日"、"择期" 等）
    time_patterns = [
        (r"今日" if "今日" in intent_text else None, 0),
        (r"明日" if "明日" in intent_text else None, 1),
        (r"择期" if "择期" in intent_text else None, None),  # 择期表示不确定时间
        (r"近期" if "近期" in intent_text else None, None),
    ]

    for pattern, expected_days in time_patterns:
        if pattern:
            # 如果有病程记录提到时间但医嘱时间不在预期范围内
            if expected_days is not None:
                expected_time = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=expected_days)

                # 检查是否有与预期时间矛盾的医嘱
                for order in orders:
                    order_date = order.order_time.date()
                    expected_date = expected_time.date()

                    # 如果时间差距超过2天，认为有矛盾
                    if abs((order_date - expected_date).days) > 2:
                        return DriftCase(
                            patient_id=patient_id,
                            doctor_id=doctor_id,
                            department=department,
                            hospital=hospital,
                            drift_time=note_time,
                            claimed_intent=intent,
                            actual_orders=[order],
                            drift_type=DriftType.TIME_CONFLICT,
                            severity=Severity.LOW,
                            description=f"病程记录描述「{pattern}」进行某项治疗，但医嘱时间与描述不符",
                            suggested_action="请核对治疗时间记录，确保病程记录描述准确"
                        )

    return None


def detect_omission_drift(
    intent: IntentClaim,
    orders: list[Order],
    patient_id: str,
    doctor_id: str,
    department: Optional[str],
    hospital: Optional[str],
    drift_time: datetime
) -> Optional[DriftCase]:
    """
    检测关键医嘱遗漏：意图中描述了关键治疗但医嘱中缺失

    Args:
        intent: 声称的治疗意图
        orders: 实际医嘱列表
        patient_id: 患者ID
        doctor_id: 医生ID
        department: 科室名称
        hospital: 院区名称
        drift_time: 漂移时间

    Returns:
        DriftCase 如果检测到漂移，否则返回 None
    """
    if not orders:
        return None

    intent_text = intent.intent_text
    if not intent_text:
        return None

    # 检查是否有"重要"或"关键"治疗的描述
    critical_keywords = ["抗凝", "抗血小板", "调脂", "降压", "降糖", "扩冠", "利尿", "营养心肌"]

    for keyword in critical_keywords:
        if keyword in intent_text:
            # 检查是否有对应的医嘱
            has_critical = False
            for order in orders:
                if order.order_type == OrderType.MEDICATION:
                    # 抗凝相关
                    if keyword == "抗凝" and any(d in order.content for d in ["肝素", "低分子肝素", "华法林", "利伐沙班", "达比加群"]):
                        has_critical = True
                        break
                    # 抗血小板相关
                    elif keyword == "抗血小板" and any(d in order.content for d in ["阿司匹林", "氯吡格雷", "替格瑞洛"]):
                        has_critical = True
                        break
                    # 调脂相关
                    elif keyword == "调脂" and any(d in order.content for d in ["他汀", "瑞舒伐", "阿托伐"]):
                        has_critical = True
                        break
                    # 降压相关
                    elif keyword == "降压" and any(d in order.content for d in ["贝那普利", "氨氯地平", "硝苯地平", "缬沙坦"]):
                        has_critical = True
                        break

            if not has_critical:
                return DriftCase(
                    patient_id=patient_id,
                    doctor_id=doctor_id,
                    department=department,
                    hospital=hospital,
                    drift_time=drift_time,
                    claimed_intent=intent,
                    actual_orders=[],
                    drift_type=DriftType.OMISSION,
                    severity=Severity.HIGH,
                    description=f"病程记录描述进行「{keyword}」治疗，但时间窗口内无相关医嘱",
                    suggested_action=f"请确认是否已开具{keyword}相关医嘱"
                )

    return None


def detect_drift(
    alignment_result: AlignmentResult,
    intent: Optional[IntentClaim] = None
) -> list[DriftCase]:
    """
    比对单条对齐记录的意图与医嘱，检测漂移

    Args:
        alignment_result: 对齐结果
        intent: 治疗意图（如果为 None，则使用病程记录中已提取的意图）

    Returns:
        漂移案例列表
    """
    patient_id = alignment_result.patient_id
    note = alignment_result.progress_note
    orders = alignment_result.matched_orders
    note_time = note.note_time
    doctor_id = note.doctor_id
    department = note.department
    hospital = note.hospital

    # 获取意图
    if intent is None:
        # 优先使用病程记录中已提取的意图
        if note.intent_claims and len(note.intent_claims) > 0:
            intent = note.intent_claims[0]
        else:
            return []  # 没有意图信息，无法检测漂移

    drift_cases = []

    # 1. 检测药物变更/停用漂移
    drug_drift = detect_drug_change_drift(intent, orders, patient_id, doctor_id, department, hospital, note_time)
    if drug_drift:
        drift_cases.append(drug_drift)

    # 2. 检测检查遗漏漂移
    exam_drift = detect_exam_missed_drift(intent, orders, patient_id, doctor_id, department, hospital, note_time)
    if exam_drift:
        drift_cases.append(exam_drift)

    # 3. 检测手术遗漏漂移
    surgery_drift = detect_surgery_missed_drift(intent, orders, patient_id, doctor_id, department, hospital, note_time)
    if surgery_drift:
        drift_cases.append(surgery_drift)

    # 4. 检测关键医嘱遗漏
    omission_drift = detect_omission_drift(intent, orders, patient_id, doctor_id, department, hospital, note_time)
    if omission_drift:
        drift_cases.append(omission_drift)

    return drift_cases


class DriftDetector:
    """漂移检测器类"""

    def __init__(self):
        """初始化漂移检测器"""
        pass

    def detect_batch(
        self,
        alignment_results: list[AlignmentResult],
        intents: Optional[list[IntentClaim]] = None
    ) -> list[DriftCase]:
        """
        批量检测漂移

        Args:
            alignment_results: 对齐结果列表
            intents: 对应的意图列表（与 alignment_results 顺序对应），如果为 None 则使用各病程记录中已提取的意图

        Returns:
            所有检测到的漂移案例列表
        """
        all_drift_cases = []

        for i, alignment_result in enumerate(alignment_results):
            intent = None
            if intents and i < len(intents):
                intent = intents[i]

            drift_cases = detect_drift(alignment_result, intent)
            all_drift_cases.extend(drift_cases)

        return all_drift_cases

    def generate_report(
        self,
        alignment_results: list[AlignmentResult],
        drift_cases: list[DriftCase]
    ) -> DriftReport:
        """
        生成漂移报告

        Args:
            alignment_results: 对齐结果列表
            drift_cases: 漂移案例列表

        Returns:
            漂移报告
        """
        # 获取分析的患者数
        patient_ids = set(r.patient_id for r in alignment_results)

        # 按类型统计
        drift_by_type: dict[str, int] = {}
        for case in drift_cases:
            type_value = case.drift_type.value if hasattr(case.drift_type, 'value') else str(case.drift_type)
            drift_by_type[type_value] = drift_by_type.get(type_value, 0) + 1

        # 按严重程度统计
        drift_by_severity: dict[str, int] = {}
        for case in drift_cases:
            sev_value = case.severity.value if hasattr(case.severity, 'value') else str(case.severity)
            drift_by_severity[sev_value] = drift_by_severity.get(sev_value, 0) + 1

        # 按科室统计
        drift_by_department: dict[str, int] = {}
        for case in drift_cases:
            if case.department:
                drift_by_department[case.department] = drift_by_department.get(case.department, 0) + 1

        # 按院区统计
        drift_by_hospital: dict[str, int] = {}
        for case in drift_cases:
            if case.hospital:
                drift_by_hospital[case.hospital] = drift_by_hospital.get(case.hospital, 0) + 1

        return DriftReport(
            total_patients=len(patient_ids),
            total_drift_cases=len(drift_cases),
            drift_by_type=drift_by_type,
            drift_by_severity=drift_by_severity,
            drift_by_department=drift_by_department,
            drift_by_hospital=drift_by_hospital,
            drift_cases=drift_cases,
            generated_at=datetime.now()
        )


# 便捷函数
def detect_drift_cases(
    alignment_results: list[AlignmentResult],
    intents: Optional[list[IntentClaim]] = None
) -> list[DriftCase]:
    """
    便捷函数：批量检测漂移

    Args:
        alignment_results: 对齐结果列表
        intents: 意图列表

    Returns:
        漂移案例列表
    """
    detector = DriftDetector()
    return detector.detect_batch(alignment_results, intents)


def generate_drift_report(
    alignment_results: list[AlignmentResult],
    drift_cases: list[DriftCase]
) -> DriftReport:
    """
    便捷函数：生成漂移报告

    Args:
        alignment_results: 对齐结果列表
        drift_cases: 漂移案例列表

    Returns:
        漂移报告
    """
    detector = DriftDetector()
    return detector.generate_report(alignment_results, drift_cases)