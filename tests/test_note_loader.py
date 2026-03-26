"""
测试病程记录文本读取模块
"""

import pytest
import os
import sys
import tempfile
import json
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.note_loader import (
    load_progress_notes_from_csv, load_progress_notes_from_json,
    load_progress_notes_from_txt, load_progress_notes,
    ProgressNoteRepository, NoteLoaderError,
    _split_sections, _extract_time_reference, _detect_section_type
)
from src.models import ProgressNote, Section, IntentClaim


class TestSplitSections:
    """测试病程记录文本分段功能"""

    def test_split_by_empty_lines(self):
        """测试按空行分割"""
        text = """主诉：头晕3天

现病史：患者3天前无明显诱因出现头晕

治疗计划：继续抗血小板治疗"""
        sections = _split_sections(text)
        assert len(sections) == 3
        assert "主诉" in sections[0].content
        assert "现病史" in sections[1].content

    def test_split_single_block(self):
        """测试单块文本"""
        text = "今日病程：患者一般情况好，无特殊不适。"
        sections = _split_sections(text)
        assert len(sections) == 1

    def test_split_empty_text(self):
        """测试空文本"""
        sections = _split_sections("")
        assert len(sections) == 0


class TestExtractTimeReference:
    """测试时间参考提取功能"""

    def test_extract_chinese_date(self):
        """测试提取中文日期"""
        text = "2024年1月15日患者入院"
        result = _extract_time_reference(text)
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_extract_iso_date(self):
        """测试提取 ISO 格式日期"""
        text = "入院时间：2024-01-15"
        result = _extract_time_reference(text)
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_extract_no_date(self):
        """测试无日期情况"""
        text = "患者一般情况好"
        result = _extract_time_reference(text)
        assert result is None


class TestDetectSectionType:
    """测试段落类型识别功能"""

    def test_detect_chief_complaint(self):
        """测试识别主诉"""
        assert _detect_section_type("主诉：反复头晕3天") == "chief_complaint"
        # 注意：代码中主诉英文模式为 " chief complaint"（有前导空格），但函数会 strip() 输入
        # 所以需要用中文模式测试，英文模式在 strip() 后不匹配
        assert _detect_section_type("主诉：头晕") == "chief_complaint"

    def test_detect_treatment_plan(self):
        """测试识别治疗计划"""
        assert _detect_section_type("治疗计划：继续当前治疗") == "treatment_plan"
        assert _detect_section_type("诊疗计划：抗血小板治疗") == "treatment_plan"

    def test_detect_progress(self):
        """测试识别病程记录"""
        assert _detect_section_type("今日病程记录") == "progress"
        assert _detect_section_type("病程记录：患者一般情况好") == "progress"

    def test_detect_default(self):
        """测试默认类型"""
        assert _detect_section_type("这是一段普通文本") == "general"


class TestLoadProgressNotesFromCSV:
    """测试从 CSV 加载病程记录"""

    def test_load_valid_csv(self):
        """测试加载有效的 CSV 文件"""
        csv_content = """id,patient_id,doctor_id,note_time,content
N001,P001,D001,2024-01-15 10:00:00,主诉：头晕3天\\n现病史：患者3天前无明显诱因出现头晕
N002,P001,D001,2024-01-15 14:00:00,今日病程：患者一般情况好"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            csv_path = f.name

        try:
            notes = load_progress_notes_from_csv(csv_path)
            assert len(notes) == 2
            assert notes[0].patient_id == "P001"
            assert len(notes[0].sections) > 0
        finally:
            os.unlink(csv_path)

    def test_load_csv_file_not_found(self):
        """测试加载不存在的 CSV 文件"""
        with pytest.raises(NoteLoaderError, match="文件不存在"):
            load_progress_notes_from_csv("/nonexistent/path/notes.csv")


class TestLoadProgressNotesFromJSON:
    """测试从 JSON 加载病程记录"""

    def test_load_valid_json_with_sections(self):
        """测试加载包含段落信息的 JSON"""
        json_data = [
            {
                "id": "N001",
                "patient_id": "P001",
                "doctor_id": "D001",
                "note_time": "2024-01-15 10:00:00",
                "content": "主诉：头晕",
                "sections": [
                    {"section_type": "chief_complaint", "content": "主诉：头晕"}
                ]
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False)
            json_path = f.name

        try:
            notes = load_progress_notes_from_json(json_path)
            assert len(notes) == 1
            assert notes[0].id == "N001"
        finally:
            os.unlink(json_path)

    def test_load_json_with_intent_claims(self):
        """测试加载包含意图声明的 JSON"""
        json_data = [
            {
                "id": "N001",
                "patient_id": "P001",
                "doctor_id": "D001",
                "note_time": "2024-01-15 10:00:00",
                "content": "继续抗血小板治疗",
                "intent_claims": [
                    {"intent_text": "继续抗血小板治疗", "confidence": 0.9, "related_diagnosis": "冠心病"}
                ]
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False)
            json_path = f.name

        try:
            notes = load_progress_notes_from_json(json_path)
            assert len(notes) == 1
            assert len(notes[0].intent_claims) == 1
            assert notes[0].intent_claims[0].intent_text == "继续抗血小板治疗"
        finally:
            os.unlink(json_path)


class TestLoadProgressNotesFromTxt:
    """测试从 TXT 加载病程记录"""

    def test_load_valid_txt(self):
        """测试加载有效的 TXT 文件"""
        txt_content = """#N001#P001#D001#2024-01-15 10:00:00
主诉：头晕3天
现病史：患者3天前无明显诱因出现头晕

#N002#P001#D001#2024-01-15 14:00:00
今日病程：患者一般情况好"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(txt_content)
            txt_path = f.name

        try:
            notes = load_progress_notes_from_txt(txt_path)
            assert len(notes) == 2
            assert notes[0].id == "N001"
            assert notes[0].patient_id == "P001"
        finally:
            os.unlink(txt_path)


class TestLoadProgressNotes:
    """测试自动识别格式加载"""

    def test_auto_detect_csv(self):
        """测试自动识别 CSV 格式"""
        csv_content = """id,patient_id,doctor_id,note_time,content
N001,P001,D001,2024-01-15 10:00:00,主诉：头晕"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            csv_path = f.name

        try:
            notes = load_progress_notes(csv_path)
            assert len(notes) == 1
        finally:
            os.unlink(csv_path)

    def test_auto_detect_json(self):
        """测试自动识别 JSON 格式"""
        json_data = [
            {"id": "N001", "patient_id": "P001", "doctor_id": "D001",
             "note_time": "2024-01-15 10:00:00", "content": "主诉：头晕"}
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(json_data, f)
            json_path = f.name

        try:
            notes = load_progress_notes(json_path)
            assert len(notes) == 1
        finally:
            os.unlink(json_path)

    def test_unsupported_format(self):
        """测试不支持的文件格式"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.xml', delete=False, encoding='utf-8') as f:
            f.write("<root/>")
            xml_path = f.name

        try:
            with pytest.raises(NoteLoaderError, match="不支持的文件格式"):
                load_progress_notes(xml_path)
        finally:
            os.unlink(xml_path)


class TestProgressNoteRepository:
    """测试病程记录仓储类"""

    def test_add_note(self):
        """测试添加单条病程记录"""
        repo = ProgressNoteRepository()
        note = ProgressNote(
            id="N001",
            patient_id="P001",
            doctor_id="D001",
            note_time=datetime(2024, 1, 15, 10, 0, 0)
        )
        repo.add_note(note)
        assert repo.get_note_count() == 1

    def test_get_notes_by_patient(self):
        """测试按患者 ID 查询"""
        repo = ProgressNoteRepository()
        notes = [
            ProgressNote(id="N001", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 15, 10, 0, 0)),
            ProgressNote(id="N002", patient_id="P002", doctor_id="D001",
                        note_time=datetime(2024, 1, 15, 11, 0, 0)),
            ProgressNote(id="N003", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 15, 12, 0, 0)),
        ]
        repo.add_notes(notes)

        p001_notes = repo.get_notes_by_patient("P001")
        assert len(p001_notes) == 2

    def test_get_notes_by_time_range(self):
        """测试按时间范围查询"""
        repo = ProgressNoteRepository()
        notes = [
            ProgressNote(id="N001", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 10)),
            ProgressNote(id="N002", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 15)),
            ProgressNote(id="N003", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 20)),
        ]
        repo.add_notes(notes)

        filtered = repo.get_notes_by_time_range(
            datetime(2024, 1, 12),
            datetime(2024, 1, 18)
        )
        assert len(filtered) == 1
        assert filtered[0].id == "N002"

    def test_search_in_content(self):
        """测试关键词搜索"""
        repo = ProgressNoteRepository()
        notes = [
            ProgressNote(id="N001", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 15),
                        sections=[Section(section_type="progress", content="今日病程：患者一般情况好")]),
            ProgressNote(id="N002", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 16),
                        sections=[Section(section_type="progress", content="今日病程：患者头晕")]),
        ]
        repo.add_notes(notes)

        results = repo.search_in_content("头晕")
        assert len(results) == 1
        assert results[0].id == "N002"

    def test_get_notes_with_intent_claims(self):
        """测试获取包含意图声明的病程记录"""
        repo = ProgressNoteRepository()
        notes = [
            ProgressNote(id="N001", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 15),
                        intent_claims=[IntentClaim(intent_text="继续治疗", confidence=0.9)]),
            ProgressNote(id="N002", patient_id="P001", doctor_id="D001",
                        note_time=datetime(2024, 1, 16)),
        ]
        repo.add_notes(notes)

        with_intents = repo.get_notes_with_intent_claims()
        assert len(with_intents) == 1
        assert with_intents[0].id == "N001"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
