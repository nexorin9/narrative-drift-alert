"""
病程记录文本读取模块
支持从 CSV/JSON/TXT 文件读取病程记录数据
"""

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import ProgressNote, Section, IntentClaim


class NoteLoaderError(Exception):
    """病程记录加载异常"""
    pass


class ValidationError(NoteLoaderError):
    """数据验证异常"""
    pass


# 段落类型识别模式
SECTION_PATTERNS = {
    "chief_complaint": [r"主诉[：:]", r" chief complaint"],
    "history_present_illness": [r"现病史[：:]", r" present illness"],
    "past_history": [r"既往史[：:]", r" past history"],
    "physical_exam": [r"体格检查[：:]", r" physical examination", r"查体[：:]"],
    "auxiliary_exam": [r"辅助检查[：:]", r"辅助检查结果[：:]"],
    "diagnosis": [r"诊断[：:]", r"初步诊断[：:]", r" final diagnosis"],
    "treatment_plan": [r"治疗计划[：:]", r"诊疗计划[：:]", r" treatment plan"],
    "medication": [r"用药[：:]", r"药物治疗[：:]"],
    "procedure": [r"手术[：:]", r"操作[：:]"],
    "progress": [r"病程记录", r"今日病程", r"查房记录"],
    "lab_results": [r"检验结果[：:]", r"化验结果[：:]"],
    "imaging": [r"影像学[：:]", r"检查结果[：:]"],
    "consultation": [r"会诊[：:]"],
    "discharge": [r"出院记录[：:]"],
}


def _detect_section_type(text: str) -> str:
    """根据文本内容检测段落类型"""
    text_lower = text.lower().strip()
    for section_type, patterns in SECTION_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return section_type
    return "general"  # 默认类型


def _split_sections(text: str) -> list[Section]:
    """
    将病程记录文本拆分为多个段落

    分割策略：
    1. 按空行分割
    2. 按常见标题模式分割（如"主诉："、"现病史："等）
    3. 每个非空段落创建一个 Section
    """
    sections = []

    # 先按空行分割
    raw_blocks = re.split(r'\n\s*\n', text)

    for block in raw_blocks:
        block = block.strip()
        if not block:
            continue

        # 检测段落类型
        section_type = _detect_section_type(block)

        # 提取时间参考（如果有）
        time_ref = _extract_time_reference(block)

        section = Section(
            section_type=section_type,
            content=block,
            time_reference=time_ref
        )
        sections.append(section)

    return sections


def _extract_time_reference(text: str) -> Optional[datetime]:
    """从文本中提取时间参考"""
    # 匹配常见日期时间格式
    patterns = [
        (r'(\d{4})年(\d{1,2})月(\d{1,2})日', '%Y年%m月%d日'),
        (r'(\d{4})-(\d{2})-(\d{2})', '%Y-%m-%d'),
        (r'(\d{4})/(\d{2})/(\d{2})', '%Y/%m/%d'),
        (r'(\d{4})(\d{2})(\d{2})', '%Y%m%d'),
    ]

    for pattern, date_format in patterns:
        match = re.search(pattern, text)
        if match:
            try:
                if '年' in date_format:
                    return datetime.strptime(f"{match.group(1)}年{match.group(2)}月{match.group(3)}日", date_format)
                else:
                    date_str = match.group(0)
                    return datetime.strptime(date_str, date_format)
            except ValueError:
                continue

    return None


def load_progress_notes_from_csv(file_path: str) -> list[ProgressNote]:
    """
    从 CSV 文件读取病程记录

    CSV 格式要求（第一行必须为表头）：
    id,patient_id,doctor_id,note_time,content

    其中 content 可以包含多行文本，会自动分段

    Args:
        file_path: CSV 文件路径

    Returns:
        ProgressNote 对象列表

    Raises:
        NoteLoaderError: 文件读取或解析失败
        ValidationError: 数据验证失败
    """
    try:
        path = Path(file_path)
        if not path.exists():
            raise NoteLoaderError(f"文件不存在: {file_path}")

        notes = []
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row_num, row in enumerate(reader, start=2):
                try:
                    note = _parse_note_row(row)
                    notes.append(note)
                except ValidationError as e:
                    raise ValidationError(f"第 {row_num} 行数据验证失败: {e}")

        return notes

    except csv.Error as e:
        raise NoteLoaderError(f"CSV 解析失败: {e}")
    except IOError as e:
        raise NoteLoaderError(f"文件读取失败: {e}")


def load_progress_notes_from_json(file_path: str) -> list[ProgressNote]:
    """
    从 JSON 文件读取病程记录

    JSON 格式：
    [
        {
            "id": "...",
            "patient_id": "...",
            "doctor_id": "...",
            "note_time": "YYYY-MM-DD HH:MM:SS",
            "content": "...",
            "sections": [  // 可选，如果提供则直接使用
                {"section_type": "...", "content": "...", "time_reference": "..."}
            ],
            "intent_claims": [  // 可选
                {"intent_text": "...", "confidence": 0.9, "related_diagnosis": "..."}
            ]
        },
        ...
    ]

    Args:
        file_path: JSON 文件路径

    Returns:
        ProgressNote 对象列表

    Raises:
        NoteLoaderError: 文件读取或解析失败
        ValidationError: 数据验证失败
    """
    try:
        path = Path(file_path)
        if not path.exists():
            raise NoteLoaderError(f"文件不存在: {file_path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, list):
            raise ValidationError("JSON 根元素必须是数组")

        notes = []
        for idx, item in enumerate(data):
            if not isinstance(item, dict):
                raise ValidationError(f"第 {idx} 项不是对象")

            try:
                note = _parse_note_dict(item)
                notes.append(note)
            except (ValidationError, ValueError, TypeError) as e:
                raise ValidationError(f"第 {idx} 项数据解析失败: {e}")

        return notes

    except json.JSONDecodeError as e:
        raise NoteLoaderError(f"JSON 解析失败: {e}")
    except IOError as e:
        raise NoteLoaderError(f"文件读取失败: {e}")


def load_progress_notes_from_txt(file_path: str) -> list[ProgressNote]:
    """
    从 TXT 文件读取病程记录

    TXT 格式：
    每条病程记录以 #ID#patient_id#doctor_id#note_time 开头，
    后面紧跟内容（可以是多行）

    示例：
    #NOTE001#P001#D001#2024-01-15 10:00:00
    主诉：患者因"反复头晕3天"入院。
    现病史：患者3天前无明显诱因出现头晕，伴恶心...

    Args:
        file_path: TXT 文件路径

    Returns:
        ProgressNote 对象列表

    Raises:
        NoteLoaderError: 文件读取或解析失败
        ValidationError: 数据验证失败
    """
    try:
        path = Path(file_path)
        if not path.exists():
            raise NoteLoaderError(f"文件不存在: {file_path}")

        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        notes = []
        # 使用正则分割每条记录
        # 格式：#ID#patient_id#doctor_id#note_time\ncontent
        record_pattern = r'#([^#\n]+)#([^#\n]+)#([^#\n]+)#([^\n]+)\n([\s\S]*?)(?=#[^#\n]+#[^#\n]+#[^#\n]+#[^\n]+\n|$)'

        matches = re.finditer(record_pattern, content)
        for match in matches:
            note_id = match.group(1).strip()
            patient_id = match.group(2).strip()
            doctor_id = match.group(3).strip()
            note_time_str = match.group(4).strip()
            note_content = match.group(5).strip()

            try:
                note = _create_note_from_parts(note_id, patient_id, doctor_id, None, None, note_time_str, note_content)
                notes.append(note)
            except (ValidationError, ValueError, TypeError) as e:
                raise ValidationError(f"记录 {note_id} 解析失败: {e}")

        return notes

    except IOError as e:
        raise NoteLoaderError(f"文件读取失败: {e}")


def load_progress_notes(file_path: str) -> list[ProgressNote]:
    """
    自动识别文件格式并加载病程记录

    根据文件扩展名判断格式：
    - .csv -> CSV 格式
    - .json -> JSON 格式
    - .txt -> TXT 格式

    Args:
        file_path: 文件路径

    Returns:
        ProgressNote 对象列表

    Raises:
        NoteLoaderError: 不支持的文件格式或加载失败
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == '.csv':
        return load_progress_notes_from_csv(file_path)
    elif suffix == '.json':
        return load_progress_notes_from_json(file_path)
    elif suffix == '.txt':
        return load_progress_notes_from_txt(file_path)
    else:
        raise NoteLoaderError(f"不支持的文件格式: {suffix}，支持的格式: .csv, .json, .txt")


def _parse_note_row(row: dict) -> ProgressNote:
    """解析 CSV 行数据"""
    # 验证必填字段
    required_fields = ["id", "patient_id", "doctor_id", "note_time", "content"]
    for field in required_fields:
        if field not in row or not str(row[field]).strip():
            raise ValidationError(f"缺少必填字段: {field}")

    note_id = str(row["id"]).strip()
    patient_id = str(row["patient_id"]).strip()
    doctor_id = str(row["doctor_id"]).strip()
    department = str(row["department"]).strip() if row.get("department") and str(row["department"]).strip() else None
    hospital = str(row["hospital"]).strip() if row.get("hospital") and str(row["hospital"]).strip() else None
    note_time_str = str(row["note_time"]).strip()
    content = str(row["content"]).strip()

    return _create_note_from_parts(note_id, patient_id, doctor_id, department, hospital, note_time_str, content)


def _parse_note_dict(data: dict) -> ProgressNote:
    """解析 JSON 字典数据"""
    # 验证必填字段
    required_fields = ["id", "patient_id", "doctor_id", "note_time"]
    for field in required_fields:
        if field not in data or not data[field]:
            raise ValidationError(f"缺少必填字段: {field}")

    note_id = str(data["id"]).strip()
    patient_id = str(data["patient_id"]).strip()
    doctor_id = str(data["doctor_id"]).strip()
    department = str(data["department"]).strip() if data.get("department") and str(data["department"]).strip() else None
    hospital = str(data["hospital"]).strip() if data.get("hospital") and str(data["hospital"]).strip() else None
    note_time_str = str(data["note_time"]).strip()

    # 处理 content 和 sections
    content = data.get("content", "")
    if content:
        content = str(content).strip()

    # 如果直接提供了 sections，使用它；否则从 content 分割
    sections = []
    if "sections" in data and isinstance(data["sections"], list):
        for s in data["sections"]:
            time_ref = None
            if "time_reference" in s and s["time_reference"]:
                try:
                    if isinstance(s["time_reference"], str):
                        time_ref = datetime.strptime(s["time_reference"], "%Y-%m-%d %H:%M:%S")
                    else:
                        time_ref = s["time_reference"]
                except ValueError:
                    pass
            sections.append(Section(
                section_type=str(s.get("section_type", "general")).strip(),
                content=str(s.get("content", "")).strip(),
                time_reference=time_ref
            ))
    elif content:
        sections = _split_sections(content)
    else:
        sections = []

    # 处理 intent_claims
    intent_claims = []
    if "intent_claims" in data and isinstance(data["intent_claims"], list):
        for ic in data["intent_claims"]:
            intent_claims.append(IntentClaim(
                intent_text=str(ic.get("intent_text", "")).strip(),
                confidence=float(ic.get("confidence", 0.5)),
                related_diagnosis=ic.get("related_diagnosis")
            ))

    # 解析时间
    try:
        note_time = datetime.strptime(note_time_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            note_time = datetime.strptime(note_time_str, "%Y-%m-%d")
        except ValueError:
            raise ValidationError(f"无效的时间格式: {note_time_str}")

    return ProgressNote(
        id=note_id,
        patient_id=patient_id,
        doctor_id=doctor_id,
        department=department,
        hospital=hospital,
        note_time=note_time,
        sections=sections,
        intent_claims=intent_claims
    )


def _create_note_from_parts(note_id: str, patient_id: str, doctor_id: str,
                            department: Optional[str], hospital: Optional[str],
                            note_time_str: str, content: str) -> ProgressNote:
    """从组件创建 ProgressNote，自动分段"""
    # 解析时间
    try:
        note_time = datetime.strptime(note_time_str.strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            note_time = datetime.strptime(note_time_str.strip(), "%Y-%m-%d")
        except ValueError:
            raise ValidationError(f"无效的时间格式: {note_time_str}")

    # 文本分段
    sections = _split_sections(content.strip()) if content.strip() else []

    return ProgressNote(
        id=note_id,
        patient_id=patient_id,
        doctor_id=doctor_id,
        department=department,
        hospital=hospital,
        note_time=note_time,
        sections=sections,
        intent_claims=[]
    )


class ProgressNoteRepository:
    """病程记录数据仓储类，提供查询接口"""

    def __init__(self, notes: Optional[list[ProgressNote]] = None):
        """
        初始化仓储

        Args:
            notes: ProgressNote 对象列表，如果为 None 则为空仓储
        """
        self._notes: list[ProgressNote] = notes if notes is not None else []

    def add_note(self, note: ProgressNote) -> None:
        """添加单条病程记录"""
        self._notes.append(note)

    def add_notes(self, notes: list[ProgressNote]) -> None:
        """批量添加病程记录"""
        self._notes.extend(notes)

    def load_from_file(self, file_path: str) -> None:
        """从文件加载病程记录（自动识别格式）"""
        notes = load_progress_notes(file_path)
        self._notes.extend(notes)

    def load_from_csv(self, file_path: str) -> None:
        """从 CSV 文件加载病程记录"""
        notes = load_progress_notes_from_csv(file_path)
        self._notes.extend(notes)

    def load_from_json(self, file_path: str) -> None:
        """从 JSON 文件加载病程记录"""
        notes = load_progress_notes_from_json(file_path)
        self._notes.extend(notes)

    def load_from_txt(self, file_path: str) -> None:
        """从 TXT 文件加载病程记录"""
        notes = load_progress_notes_from_txt(file_path)
        self._notes.extend(notes)

    def get_all(self) -> list[ProgressNote]:
        """获取所有病程记录"""
        return list(self._notes)

    def get_by_id(self, note_id: str) -> Optional[ProgressNote]:
        """根据 ID 获取病程记录"""
        for note in self._notes:
            if note.id == note_id:
                return note
        return None

    def get_notes_by_patient(self, patient_id: str) -> list[ProgressNote]:
        """
        根据患者 ID 获取所有病程记录

        Args:
            patient_id: 患者ID

        Returns:
            该患者的所有病程记录，按时间排序
        """
        notes = [n for n in self._notes if n.patient_id == patient_id]
        notes.sort(key=lambda x: x.note_time)
        return notes

    def get_notes_by_doctor(self, doctor_id: str) -> list[ProgressNote]:
        """
        根据医生 ID 获取所有病程记录

        Args:
            doctor_id: 医生ID

        Returns:
            该医生的所有病程记录，按时间排序
        """
        notes = [n for n in self._notes if n.doctor_id == doctor_id]
        notes.sort(key=lambda x: x.note_time)
        return notes

    def get_notes_by_time_range(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[ProgressNote]:
        """
        根据时间范围获取病程记录

        Args:
            start_time: 开始时间（包含），如果为 None 则不限制开始
            end_time: 结束时间（包含），如果为 None 则不限制结束

        Returns:
            时间范围内的病程记录列表
        """
        notes = self._notes

        if start_time is not None:
            notes = [n for n in notes if n.note_time >= start_time]

        if end_time is not None:
            notes = [n for n in notes if n.note_time <= end_time]

        notes.sort(key=lambda x: x.note_time)
        return notes

    def get_notes_by_patient_and_time_range(
        self,
        patient_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[ProgressNote]:
        """
        根据患者 ID 和时间范围获取病程记录

        Args:
            patient_id: 患者ID
            start_time: 开始时间（包含）
            end_time: 结束时间（包含）

        Returns:
            符合条件的病程记录列表
        """
        notes = self.get_notes_by_patient(patient_id)

        if start_time is not None:
            notes = [n for n in notes if n.note_time >= start_time]

        if end_time is not None:
            notes = [n for n in notes if n.note_time <= end_time]

        return notes

    def get_patient_ids(self) -> list[str]:
        """获取所有患者 ID（去重）"""
        return list(set(n.patient_id for n in self._notes))

    def get_doctor_ids(self) -> list[str]:
        """获取所有医生 ID（去重）"""
        return list(set(n.doctor_id for n in self._notes))

    def get_note_count(self) -> int:
        """获取病程记录总数"""
        return len(self._notes)

    def get_patient_count(self) -> int:
        """获取患者总数"""
        return len(self.get_patient_ids())

    def get_section_count(self) -> int:
        """获取段落总数"""
        return sum(len(n.sections) for n in self._notes)

    def get_section_count_by_type(self) -> dict[str, int]:
        """获取各类型段落数量统计"""
        stats = {}
        for note in self._notes:
            for section in note.sections:
                stats[section.section_type] = stats.get(section.section_type, 0) + 1
        return stats

    def get_notes_with_intent_claims(self) -> list[ProgressNote]:
        """获取包含治疗意图声明的病程记录"""
        return [n for n in self._notes if len(n.intent_claims) > 0]

    def search_in_content(self, keyword: str, case_sensitive: bool = False) -> list[ProgressNote]:
        """
        在病程记录内容中搜索关键词

        Args:
            keyword: 搜索关键词
            case_sensitive: 是否区分大小写

        Returns:
            包含关键词的病程记录列表
        """
        if not case_sensitive:
            keyword = keyword.lower()

        results = []
        for note in self._notes:
            found = False
            for section in note.sections:
                content = section.content if case_sensitive else section.content.lower()
                if keyword in content:
                    found = True
                    break
            if found:
                results.append(note)

        return results
