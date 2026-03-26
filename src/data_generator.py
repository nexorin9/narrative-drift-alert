"""
模拟数据生成器
医嘱-病程记录叙事漂移警报器
生成测试用 HIS 医嘱数据和 EMR 病程记录文本
"""

import csv
import json
import os
import random
from datetime import datetime, timedelta
from typing import Optional

from .models import (
    Order, OrderType, OrderStatus, ProgressNote, Section, IntentClaim
)


# 科室列表
DEPARTMENTS = ["心内科", "神经内科", "呼吸科", "消化科", "内分泌科", "肾内科"]

# 院区列表
HOSPITALS = ["总院", "东院", "西院"]

# 医生ID前缀（按科室）
DOCTOR_PREFIXES = {
    "心内科": "DXY",
    "神经内科": "DSH",
    "呼吸科": "DHX",
    "消化科": "DXH",
    "内分泌科": "DNM",
    "肾内科": "DSZ"
}

# 药物列表（按类型）
MEDICATIONS = {
    "降压药": ["氨氯地平片 5mg qd", "厄贝沙坦片 150mg qd", "美托洛尔片 25mg bid", "硝苯地平控释片 30mg qd"],
    "降糖药": ["二甲双胍片 500mg bid", "阿卡波糖片 50mg tid", "胰岛素 诺和灵R 12u ih qd"],
    "抗生素": ["头孢呋辛酯片 0.5g bid", "左氧氟沙星片 0.5g qd", "阿莫西林胶囊 0.5g tid"],
    "抗凝药": ["华法林片 2.5mg qd", "阿司匹林肠溶片 100mg qd", "氯吡格雷片 75mg qd"],
    "调脂药": ["阿托伐他汀钙片 20mg qn", "瑞舒伐他汀钙片 10mg qn"],
    "护胃药": ["奥美拉唑肠溶胶囊 20mg qd", "泮托拉唑肠溶片 40mg qd"],
    "营养药": ["复合维生素片 1# qd", "钙尔奇D 600mg qd"]
}

# 检查项目列表
EXAMINATIONS = [
    "心电图（ECG）", "心脏彩超", "腹部B超", "胸部CT", "头颅MRI",
    "动态心电图（Holter）", "运动平板试验", "颈动脉彩超", "肾动脉彩超"
]

# 检验项目列表
LABORATORIES = [
    "血常规", "尿常规", "大便常规", "肝功能", "肾功能", "血脂谱",
    "血糖", "糖化血红蛋白", "凝血功能", "心肌标志物", "BNP",
    "甲状腺功能", "电解质"
]

# 手术/操作列表
PROCEDURES = [
    "冠状动脉造影术", "经皮冠状动脉介入治疗（PCI）", "永久起搏器植入术",
    "射频消融术", "血液透析", "腹膜透析", "胃镜检查", "结肠镜检查"
]


def random_date(start_date: datetime, days_range: int = 30) -> datetime:
    """生成随机日期"""
    delta = timedelta(days=random.randint(0, days_range), hours=random.randint(0, 23), minutes=random.randint(0, 59))
    return start_date + delta


def generate_patient_id(index: int) -> str:
    """生成患者ID"""
    return f"P{index:05d}"


def generate_doctor_id(department: str, index: int) -> str:
    """生成医生ID"""
    prefix = DOCTOR_PREFIXES.get(department, "DXX")
    return f"{prefix}{index:03d}"


def generate_order_id(index: int) -> str:
    """生成医嘱ID"""
    return f"ORD{index:06d}"


def generate_note_id(index: int) -> str:
    """生成病程记录ID"""
    return f"NOTE{index:06d}"


class MockDataGenerator:
    """模拟数据生成器"""

    def __init__(self, base_date: Optional[datetime] = None, seed: int = 42):
        """
        初始化生成器
        :param base_date: 基础日期（默认当前日期）
        :param seed: 随机种子（用于复现）
        """
        self.base_date = base_date or datetime.now()
        self.patients_base_date = self.base_date - timedelta(days=60)  # 患者数据从60天前开始
        random.seed(seed)
        self.seed = seed
        # Pre-generate patient departments and hospitals for consistency
        self._patient_departments: dict[int, tuple[str, str]] = {}
        self._patient_doctor_ids: dict[int, str] = {}

    def _get_patient_info(self, patient_idx: int) -> tuple[str, str, str]:
        """Get consistent department, hospital, and doctor_id for a patient"""
        if patient_idx not in self._patient_departments:
            department = random.choice(DEPARTMENTS)
            hospital = random.choice(HOSPITALS)
            doctor_id = generate_doctor_id(department, random.randint(1, 10))
            self._patient_departments[patient_idx] = (department, hospital)
            self._patient_doctor_ids[patient_idx] = doctor_id
        return (self._patient_departments[patient_idx][0],
                self._patient_departments[patient_idx][1],
                self._patient_doctor_ids[patient_idx])

    def generate_mock_orders(self, num_patients: int = 50, drift_ratio: float = 0.3) -> list[Order]:
        """
        生成模拟医嘱数据
        :param num_patients: 生成的患者数量
        :param drift_ratio: 漂移案例比例
        :return: 医嘱列表
        """
        orders = []
        order_counter = 1
        drift_patient_count = int(num_patients * drift_ratio)

        for patient_idx in range(1, num_patients + 1):
            patient_id = generate_patient_id(patient_idx)
            department, hospital, doctor_id = self._get_patient_info(patient_idx)

            # 确定该患者是否应该有漂移
            has_drift = patient_idx <= drift_patient_count

            # 为每个患者生成入院期间的医嘱
            admission_date = self.patients_base_date + timedelta(days=random.randint(0, 30))

            # 生成日常药物医嘱（持续性）
            if random.random() > 0.2:
                drug_type = random.choice(list(MEDICATIONS.keys()))
                drug = random.choice(MEDICATIONS[drug_type])
                order_time = admission_date + timedelta(days=random.randint(0, 2))

                # 正常案例：一直用同一种药
                # 漂移案例：入院用一种药，后来换了
                if has_drift and random.random() > 0.5:
                    # 漂移：先开一种药，后来改了
                    orders.append(Order(
                        id=generate_order_id(order_counter),
                        patient_id=patient_id,
                        doctor_id=doctor_id,
                        department=department,
                        hospital=hospital,
                        order_time=order_time,
                        content=drug,
                        order_type=OrderType.MEDICATION,
                        status=OrderStatus.EXECUTED
                    ))
                    order_counter += 1

                    # 几天后换药
                    new_drug_type = random.choice(list(MEDICATIONS.keys()))
                    new_drug = random.choice(MEDICATIONS[new_drug_type])
                    new_order_time = order_time + timedelta(days=random.randint(3, 7))
                    orders.append(Order(
                        id=generate_order_id(order_counter),
                        patient_id=patient_id,
                        doctor_id=doctor_id,
                        department=department,
                        hospital=hospital,
                        order_time=new_order_time,
                        content=new_drug,
                        order_type=OrderType.MEDICATION,
                        status=OrderStatus.EXECUTED
                    ))
                    order_counter += 1
                else:
                    # 正常：持续用同一种药
                    for day in range(0, random.randint(7, 14)):
                        orders.append(Order(
                            id=generate_order_id(order_counter),
                            patient_id=patient_id,
                            doctor_id=doctor_id,
                            department=department,
                            hospital=hospital,
                            order_time=order_time + timedelta(days=day),
                            content=drug,
                            order_type=OrderType.MEDICATION,
                            status=OrderStatus.EXECUTED if day > 0 else OrderStatus.PENDING
                        ))
                        order_counter += 1

            # 生成检查医嘱
            if random.random() > 0.3:
                exam = random.choice(EXAMINATIONS)
                order_time = admission_date + timedelta(hours=random.randint(1, 12))

                # 漂移案例：病程记录提到某检查，但医嘱里没有
                if has_drift and random.random() > 0.6:
                    # 故意不添加这个检查的医嘱（漂移）
                    pass
                else:
                    orders.append(Order(
                        id=generate_order_id(order_counter),
                        patient_id=patient_id,
                        doctor_id=doctor_id,
                        department=department,
                        hospital=hospital,
                        order_time=order_time,
                        content=exam,
                        order_type=OrderType.EXAMINATION,
                        status=OrderStatus.EXECUTED
                    ))
                    order_counter += 1

            # 生成检验医嘱
            if random.random() > 0.3:
                lab = random.choice(LABORATORIES)
                order_time = admission_date + timedelta(hours=random.randint(1, 12))
                orders.append(Order(
                    id=generate_order_id(order_counter),
                    patient_id=patient_id,
                    doctor_id=doctor_id,
                    department=department,
                    hospital=hospital,
                    order_time=order_time,
                    content=lab,
                    order_type=OrderType.LABORATORY,
                    status=OrderStatus.EXECUTED
                ))
                order_counter += 1

            # 生成手术医嘱
            if random.random() > 0.7:
                procedure = random.choice(PROCEDURES)
                order_time = admission_date + timedelta(days=random.randint(3, 10))

                # 漂移案例：病程记录说要做手术，但医嘱里没有
                if has_drift and random.random() > 0.7:
                    # 故意不添加手术医嘱（时间矛盾漂移）
                    pass
                else:
                    orders.append(Order(
                        id=generate_order_id(order_counter),
                        patient_id=patient_id,
                        doctor_id=doctor_id,
                        department=department,
                        hospital=hospital,
                        order_time=order_time,
                        content=procedure,
                        order_type=OrderType.PROCEDURE,
                        status=OrderStatus.EXECUTED
                    ))
                    order_counter += 1

        return orders

    def generate_mock_progress_notes(self, num_patients: int = 50, drift_ratio: float = 0.3) -> list[ProgressNote]:
        """
        生成模拟病程记录文本
        :param num_patients: 生成的患者数量
        :param drift_ratio: 漂移案例比例
        :return: 病程记录列表
        """
        notes = []
        note_counter = 1
        drift_patient_count = int(num_patients * drift_ratio)

        for patient_idx in range(1, num_patients + 1):
            patient_id = generate_patient_id(patient_idx)
            department, hospital, doctor_id = self._get_patient_info(patient_idx)

            has_drift = patient_idx <= drift_patient_count

            admission_date = self.patients_base_date + timedelta(days=random.randint(0, 30))

            # 为每个患者生成多天病程记录
            num_notes = random.randint(3, 8)

            for day in range(num_notes):
                note_time = admission_date + timedelta(days=day)

                # 生成主诉和现病史段落
                sections = []

                if day == 0:
                    # 入院记录
                    symptoms = random.choice(["胸闷气短", "腹痛腹泻", "头晕头痛", "发热咳嗽", "心悸胸痛"])
                    sections.append(Section(
                        section_type="主诉",
                        content=f"患者因{symptoms}入院。",
                        time_reference=note_time
                    ))
                    sections.append(Section(
                        section_type="现病史",
                        content="患者诉有胸闷、心悸症状，持续数月，加重伴气短3天。",
                        time_reference=note_time
                    ))
                    sections.append(Section(
                        section_type="入院诊断",
                        content="冠心病、心律失常、心功能II-III级",
                        time_reference=note_time
                    ))
                else:
                    # 日常病程记录
                    drift_type = random.choice([
                        "drug_change", "exam_missed", "surgery_missed", "time_conflict", None
                    ]) if has_drift else None

                    if drift_type == "drug_change" or (not has_drift and random.random() > 0.7):
                        # 药物相关记录
                        drug_type = random.choice(list(MEDICATIONS.keys()))
                        drug = random.choice(MEDICATIONS[drug_type])
                        sections.append(Section(
                            section_type="治疗计划",
                            content=f"继续当前方案：{drug}，密切观察疗效及不良反应。",
                            time_reference=note_time
                        ))
                        sections.append(Section(
                            section_type="病情变化",
                            content="患者诉胸闷症状较前有所缓解，心率稳定，继续当前治疗方案。",
                            time_reference=note_time
                        ))

                        # 如果是漂移案例，实际医嘱已经换了药，但记录说继续
                        if drift_type == "drug_change":
                            new_drug_type = random.choice(list(MEDICATIONS.keys()))
                            new_drug = random.choice(MEDICATIONS[new_drug_type])
                            intent_claims = [IntentClaim(
                                intent_text=f"继续{new_drug}治疗方案",  # 声称要继续新药
                                confidence=0.85,
                                related_diagnosis="冠心病"
                            )]
                        else:
                            intent_claims = [IntentClaim(
                                intent_text=f"继续{drug}治疗方案",
                                confidence=0.9,
                                related_diagnosis="冠心病"
                            )]

                    elif drift_type == "exam_missed" or (not has_drift and random.random() > 0.8):
                        # 检查相关记录
                        exam = random.choice(EXAMINATIONS)
                        sections.append(Section(
                            section_type="诊疗计划",
                            content=f"完善{exam}，评估器官功能状态。",
                            time_reference=note_time
                        ))
                        sections.append(Section(
                            section_type="病情分析",
                            content=f"需排除器官病变，行{exam}检查。",
                            time_reference=note_time
                        ))
                        intent_claims = [IntentClaim(
                            intent_text=f"完成{exam}检查",
                            confidence=0.88,
                            related_diagnosis="待查"
                        )]

                    elif drift_type == "surgery_missed" or (not has_drift and random.random() > 0.85):
                        # 手术相关记录
                        procedure = random.choice(PROCEDURES)
                        sections.append(Section(
                            section_type="手术计划",
                            content=f"拟明日行{procedure}，术前已与家属沟通，签署知情同意书。",
                            time_reference=note_time
                        ))
                        sections.append(Section(
                            section_type="术前准备",
                            content="术前检查已完成，无明显手术禁忌证。",
                            time_reference=note_time
                        ))
                        intent_claims = [IntentClaim(
                            intent_text=f"行{procedure}",
                            confidence=0.92,
                            related_diagnosis="手术指征明确"
                        )]

                    elif drift_type == "time_conflict":
                        # 时间矛盾：记录说"昨天做了"但实际医嘱时间还没到
                        procedure = random.choice(PROCEDURES)
                        sections.append(Section(
                            section_type="手术记录",
                            content=f"患者已于昨日完成{procedure}，手术顺利，术后恢复良好。",
                            time_reference=note_time
                        ))
                        intent_claims = [IntentClaim(
                            intent_text=f"已完成{procedure}",
                            confidence=0.95,
                            related_diagnosis="手术已完成"
                        )]

                    else:
                        # 正常记录
                        sections.append(Section(
                            section_type="病情变化",
                            content="患者一般状态可，无特殊不适主诉，继续当前治疗。",
                            time_reference=note_time
                        ))
                        intent_claims = [IntentClaim(
                            intent_text="继续当前治疗方案",
                            confidence=0.85,
                            related_diagnosis="维持治疗"
                        )]

                    sections.append(Section(
                        section_type="查房记录",
                        content="今日查房，患者诉症状有所改善，血压、心率稳定。继续当前治疗，动态观察。",
                        time_reference=note_time
                    ))

                notes.append(ProgressNote(
                    id=generate_note_id(note_counter),
                    patient_id=patient_id,
                    doctor_id=doctor_id,
                    department=department,
                    hospital=hospital,
                    note_time=note_time,
                    sections=sections,
                    intent_claims=intent_claims if 'intent_claims' in dir() else []
                ))
                note_counter += 1

        return notes

    def save_orders_to_csv(self, orders: list[Order], filepath: str) -> None:
        """保存医嘱数据到CSV文件"""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['id', 'patient_id', 'doctor_id', 'order_time', 'content', 'order_type', 'status'])
            for order in orders:
                writer.writerow([
                    order.id,
                    order.patient_id,
                    order.doctor_id,
                    order.order_time.isoformat(),
                    order.content,
                    order.order_type,
                    order.status
                ])

    def save_orders_to_json(self, orders: list[Order], filepath: str) -> None:
        """保存医嘱数据到JSON文件"""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump([order.model_dump() for order in orders], f, ensure_ascii=False, indent=2, default=str)

    def save_notes_to_json(self, notes: list[ProgressNote], filepath: str) -> None:
        """保存病程记录到JSON文件"""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump([note.model_dump() for note in notes], f, ensure_ascii=False, indent=2, default=str)

    def save_notes_to_csv(self, notes: list[ProgressNote], filepath: str) -> None:
        """保存病程记录到CSV文件（简化版，只保存关键字段）"""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['id', 'patient_id', 'doctor_id', 'note_time', 'full_text', 'intent_texts'])
            for note in notes:
                full_text = note.get_full_text()
                intent_texts = "; ".join([ic.intent_text for ic in note.intent_claims])
                writer.writerow([
                    note.id,
                    note.patient_id,
                    note.doctor_id,
                    note.note_time.isoformat(),
                    full_text,
                    intent_texts
                ])


def generate_mock_data(num_patients: int = 50, output_dir: str = "data", drift_ratio: float = 0.3) -> tuple[list[Order], list[ProgressNote]]:
    """
    生成并保存模拟数据的便捷函数
    :param num_patients: 生成的患者数量
    :param output_dir: 输出目录
    :param drift_ratio: 漂移案例比例
    :return: (orders, notes) 元组
    """
    generator = MockDataGenerator()
    orders = generator.generate_mock_orders(num_patients, drift_ratio)
    notes = generator.generate_mock_progress_notes(num_patients, drift_ratio)

    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # 保存到文件
    generator.save_orders_to_csv(orders, f"{output_dir}/orders.csv")
    generator.save_orders_to_json(orders, f"{output_dir}/orders.json")
    generator.save_notes_to_json(notes, f"{output_dir}/progress_notes.json")
    generator.save_notes_to_csv(notes, f"{output_dir}/progress_notes.csv")

    print("生成模拟数据完成:")
    print(f"  - 医嘱数量: {len(orders)}")
    print(f"  - 病程记录数量: {len(notes)}")
    print(f"  - 数据已保存到: {output_dir}/")
    print("    - orders.csv, orders.json")
    print("    - progress_notes.csv, progress_notes.json")

    return orders, notes


if __name__ == "__main__":
    # 测试运行
    orders, notes = generate_mock_data(num_patients=20, output_dir="data", drift_ratio=0.3)