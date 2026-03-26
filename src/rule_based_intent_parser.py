"""
基于规则的意图解析模块
当 LLM API 不可用时，使用规则引擎提取病程记录中的治疗意图

这是一种确定性方法，不依赖外部 API，通过正则表达式和词典匹配来提取意图。
"""

import re
from typing import Optional

from .models import IntentClaim, ProgressNote


class RuleBasedIntentParserError(Exception):
    """规则解析异常"""
    pass


# 药物名称词典（按类别组织）
DRUG_DICTIONARY = {
    # 抗血小板药
    "抗血小板": ["阿司匹林", "氯吡格雷", "替格瑞洛", "替罗非班", "双嘧达莫", "西洛他唑"],
    # 他汀类
    "调脂": ["瑞舒伐他汀", "阿托伐他汀", "辛伐他汀", "匹伐他汀", "普伐他汀", "洛伐他汀", "氟伐他汀"],
    # β受体阻滞剂
    "降压": ["美托洛尔", "比索洛尔", "卡维地洛", "拉贝洛尔", "阿替洛尔", "普萘洛尔",
             "贝那普利", "福辛普利", "培哚普利", "卡托普利", "依那普利", "赖诺普利",
             "缬沙坦", "坎地沙坦", "奥美沙坦", "氯沙坦", "厄贝沙坦", "替米沙坦",
             "氨氯地平", "硝苯地平", "非洛地平", "左氨氯地平", "拉西地平", "贝尼地平"],
    # 利尿剂
    "利尿": ["呋塞米", "螺内酯", "氢氯噻嗪", "托拉塞米", "布美他尼", "吲达帕胺"],
    # 降糖药
    "降糖": ["二甲双胍", "格列美脲", "格列齐特", "格列吡嗪", "格列喹酮", "瑞格列奈", "那格列奈",
             "阿卡波糖", "伏格列波糖", "西格列汀", "沙格列汀", "维格列汀", "利格列汀",
             "胰岛素", "赖脯胰岛素", "门冬胰岛素", "甘精胰岛素", "地特胰岛素", "德谷胰岛素"],
    # 抗生素
    "抗感染": ["头孢", "青霉素", "阿莫西林", "红霉素", "左氧氟沙星", "莫西沙星", "阿奇霉素",
              "克拉霉素", "罗红霉素", "头孢呋辛", "头孢曲松", "头孢哌酮", "头孢克肟"],
    # 质子泵抑制剂
    "护胃": ["奥美拉唑", "兰索拉唑", "泮托拉唑", "雷贝拉唑", "埃索美拉唑", "艾司奥美拉唑"],
    # 镇静药
    "镇静": ["地西泮", "艾司唑仑", "阿普唑仑", "唑吡坦", "佐匹克隆", "右佐匹克隆", "氯硝西泮"],
    # 镇痛药
    "镇痛": ["曲马多", "吗啡", "芬太尼", "杜冷丁", "哌替啶", "可待因", "布洛芬", "对乙酰氨基酚"],
    # 抗凝药
    "抗凝": ["肝素", "低分子肝素", "华法林", "利伐沙班", "达比加群", "阿哌沙班", "依度沙班"],
    # 硝酸酯类
    "扩冠": ["硝酸甘油", "单硝酸异山梨酯", "硝酸异山梨酯", "速效救心丸", "复方丹参"],
    # 中药注射剂
    "辅助": ["丹参酮", "川芎嗪", "黄芪", "红花", "银杏叶", "血栓通", "疏血通"],
}

# 展平药物词典为列表
ALL_DRUGS = []
DRUG_CATEGORY_MAP = {}  # 药物名称 -> 类别
for category, drugs in DRUG_DICTIONARY.items():
    for drug in drugs:
        ALL_DRUGS.append(drug)
        DRUG_CATEGORY_MAP[drug] = category

# 按长度降序排列药物名称（优先匹配长名称）
ALL_DRUGS.sort(key=len, reverse=True)

# 检查/检验关键词
EXAM_KEYWORDS = [
    "心电图", "动态心电图", "心超", "超声心动图", "心脏超声", "心室晚电位",
    "冠脉造影", "冠脉CT", "冠脉 CTA", "CTA", "CT", "MRI", "核磁共振",
    "胸片", "胸部X线", "胸腹CT", "腹部B超", "肝胆胰脾B超", "泌尿系B超",
    "血常规", "尿常规", "便常规", "生化", "凝血功能", "心肌酶谱",
    "BNP", "NT-proBNP", "TnI", "TnT", "肌钙蛋白", "CK", "CK-MB", "LDH", "AST", "ALT",
    "肝功能", "肾功能", "电解质", "血糖", "糖化血红蛋白", "血脂",
    "血气分析", "D-二聚体", "血沉", "C反应蛋白", "降钙素原",
    "病原学检查", "培养", "药敏", "心包穿刺", "胸腔穿刺", "腹腔穿刺",
]

# 手术/操作关键词
SURGERY_KEYWORDS = [
    "手术", "开胸", "搭桥", "冠脉搭桥", "CABG", "冠状动脉旁路移植",
    "支架植入", "PCI", "经皮冠状动脉介入", "起搏器植入", "起搏器",
    "射频消融", "导管消融", "电复律", "电除颤",
    "造影", "介入", "冠脉介入",
    "换瓣", "瓣膜置换", "主动脉瓣置换", "二尖瓣置换",
    "搭桥手术", "心外科手术",
]

# 治疗意图模式（正则表达式）
INTENT_PATTERNS = {
    # 继续当前药物治疗
    "continue": [
        (r"继续([^\s，。,；;]+?(?:片|胶囊|注射液|针|丸|颗粒|口服液))(?:[\s，。,；;]|$)", "continue_drug"),
        (r"继续使用([^\s，。,；;]+?(?:片|胶囊|注射液|针|丸|颗粒|口服液))", "continue_drug"),
        (r"维持当前方案", "continue_plan"),
        (r"按原方案继续", "continue_plan"),
        (r"目前方案不变", "continue_plan"),
        (r"继续当前治疗", "continue_plan"),
        (r"继续原方案", "continue_plan"),
        (r"继续原有用药", "continue_drug"),
    ],
    # 增加药物
    "add": [
        (r"加用([^\s，。,；;]+?(?:片|胶囊|注射液|针|丸|颗粒|口服液))", "add_drug"),
        (r"联合使用([^\s，。,；;]+?(?:片|胶囊|注射液|针|丸|颗粒|口服液))", "add_drug"),
        (r"新增([^\s，。,；;]+?(?:片|胶囊|注射液|针|丸|颗粒|口服液))", "add_drug"),
        (r"加用(.+?)治疗", "add_drug"),
        (r"联合(.+?)治疗", "add_drug"),
    ],
    # 调整/减少药物
    "adjust": [
        (r"减少?([^\s，。,；;]+?(?:片|胶囊|注射液|针))", "adjust_drug"),
        (r"停用([^\s，。,；;]+?(?:片|胶囊|注射液|针|丸|颗粒|口服液))", "stop_drug"),
        (r"下调([^\s，。,；;]+?(?:片|胶囊|注射液|针))", "adjust_drug"),
        (r"上调([^\s，。,；;]+?(?:片|胶囊|注射液|针))", "adjust_drug"),
    ],
    # 计划检查
    "plan_exam": [
        (r"计划(明日|今日|择期)?行?(.+?检查)", "plan_exam"),
        (r"完善(.+?检查)", "plan_exam"),
        (r"行(.+?检查)", "plan_exam"),
        (r"预约(.+?检查)", "plan_exam"),
        (r"安排(.+?检查)", "plan_exam"),
        (r"复查(.+?(?:功能|酶|蛋白|抗原|抗体|指标))", "plan_exam"),
    ],
    # 计划手术
    "plan_surgery": [
        (r"计划(明日|今日|择期)?行?(.+?手术)", "plan_surgery"),
        (r"拟行(.+?手术)", "plan_surgery"),
        (r"准备行(.+?手术)", "plan_surgery"),
        (r"安排(.+?手术)", "plan_surgery"),
    ],
    # 出院计划
    "discharge": [
        (r"拟于.*?日出院", "discharge_plan"),
        (r"准?备?出院", "discharge_plan"),
        (r"近期出院", "discharge_plan"),
        (r"择期出院", "discharge_plan"),
    ],
}


def extract_drug_from_text(text: str) -> tuple[Optional[str], Optional[str]]:
    """
    从文本中提取药物名称和类别

    Args:
        text: 文本内容

    Returns:
        (药物名称, 药物类别) 或 (None, None)
    """
    if not text:
        return None, None

    # 优先匹配长名称
    for drug in ALL_DRUGS:
        if drug in text:
            return drug, DRUG_CATEGORY_MAP.get(drug, "其他")

    return None, None


def extract_exam_from_text(text: str) -> Optional[str]:
    """
    从文本中提取检查/检验名称

    Args:
        text: 文本内容

    Returns:
        检查名称或 None
    """
    if not text:
        return None

    for keyword in EXAM_KEYWORDS:
        if keyword in text:
            return keyword

    return None


def extract_surgery_from_text(text: str) -> Optional[str]:
    """
    从文本中提取手术/操作名称

    Args:
        text: 文本内容

    Returns:
        手术名称或 None
    """
    if not text:
        return None

    for keyword in SURGERY_KEYWORDS:
        if keyword in text:
            return keyword

    return None


def parse_intent_by_pattern(text: str) -> tuple[Optional[str], float]:
    """
    使用正则表达式模式解析意图

    Args:
        text: 病程记录文本

    Returns:
        (意图描述, 置信度)
    """
    if not text:
        return None, 0.0

    # 按优先级检查各类型意图
    # 1. 检查手术计划（最高优先级）
    for pattern, intent_type in INTENT_PATTERNS["plan_surgery"]:
        match = re.search(pattern, text)
        if match:
            groups = match.groups()
            if groups and any(groups):
                # 提取手术名称
                surgery = extract_surgery_from_text(text)
                if surgery:
                    return f"计划{surgery}", 0.95
                # 从匹配中提取
                for g in groups:
                    if g and g.strip():
                        surgery = extract_surgery_from_text(g)
                        if surgery:
                            return f"计划{surgery}", 0.95
                        if any(kw in g for kw in ["手术", "造影", "支架", "搭桥"]):
                            return f"计划{groups[1] if len(groups) > 1 else g}", 0.90

    # 2. 检查检查计划
    for pattern, intent_type in INTENT_PATTERNS["plan_exam"]:
        match = re.search(pattern, text)
        if match:
            groups = match.groups()
            for g in groups:
                if g and g.strip():
                    exam = extract_exam_from_text(g)
                    if exam:
                        return f"计划{exam}", 0.90
                    if any(kw in g for kw in EXAM_KEYWORDS):
                        return f"计划{groups[1] if len(groups) > 1 else g}", 0.85

    # 3. 检查药物调整
    for pattern, intent_type in INTENT_PATTERNS["add"]:
        match = re.search(pattern, text)
        if match:
            drug, category = extract_drug_from_text(match.group(1) if match.group(1) else text)
            if drug:
                return f"加用{drug}", 0.85

    for pattern, intent_type in INTENT_PATTERNS["adjust"]:
        match = re.search(pattern, text)
        if match:
            drug, category = extract_drug_from_text(match.group(1) if match.group(1) else text)
            if drug:
                intent_word = "停用" if "停" in pattern else "调整"
                return f"{intent_word}{drug}", 0.80

    # 4. 检查继续用药
    for pattern, intent_type in INTENT_PATTERNS["continue"]:
        match = re.search(pattern, text)
        if match:
            groups = match.groups()
            # 只有有捕获组且组内有效的才提取药物名称
            if groups and groups[0]:
                drug, category = extract_drug_from_text(groups[0])
                if drug:
                    return f"继续{drug}", 0.90
            if intent_type == "continue_plan":
                return "继续当前治疗方案", 0.75

    # 5. 检查出院计划
    for pattern, intent_type in INTENT_PATTERNS["discharge"]:
        match = re.search(pattern, text)
        if match:
            return "计划出院", 0.85

    # 6. 基于关键词推断意图
    # 检查是否提及抗血小板治疗
    if any(drug in text for drug in DRUG_DICTIONARY.get("抗血小板", [])):
        return "继续抗血小板治疗", 0.70

    # 检查是否提及调脂治疗
    if any(drug in text for drug in DRUG_DICTIONARY.get("调脂", [])):
        return "继续调脂治疗", 0.70

    # 检查是否提及降压治疗
    if any(drug in text for drug in DRUG_DICTIONARY.get("降压", [])):
        return "继续降压治疗", 0.70

    # 检查是否提及降糖治疗
    if any(drug in text for drug in DRUG_DICTIONARY.get("降糖", [])):
        return "继续降糖治疗", 0.70

    # 检查是否提及抗凝治疗
    if any(drug in text for drug in DRUG_DICTIONARY.get("抗凝", [])):
        return "继续抗凝治疗", 0.70

    # 检查观察意图
    if any(kw in text for kw in ["继续观察", "密切观察", "随访", "复查"]):
        return "继续观察随访", 0.60

    return None, 0.0


def extract_intent_from_text(text: str) -> IntentClaim:
    """
    从病程记录文本中提取治疗意图（基于规则）

    Args:
        text: 病程记录文本内容

    Returns:
        IntentClaim 对象
    """
    if not text or not text.strip():
        return IntentClaim(
            intent_text="",
            confidence=0.0,
            related_diagnosis=None
        )

    # 首先尝试模式匹配
    intent_text, confidence = parse_intent_by_pattern(text)

    if intent_text and confidence > 0:
        return IntentClaim(
            intent_text=intent_text,
            confidence=confidence,
            related_diagnosis=None  # 规则引擎不推断诊断
        )

    # 如果模式匹配失败，尝试基于关键词的简单推断
    # 检查是否提及任何药物
    drug, category = extract_drug_from_text(text)
    if drug:
        return IntentClaim(
            intent_text=f"使用{drug}",
            confidence=0.50,
            related_diagnosis=None
        )

    # 检查是否提及任何检查
    exam = extract_exam_from_text(text)
    if exam:
        return IntentClaim(
            intent_text=f"计划{exam}",
            confidence=0.50,
            related_diagnosis=None
        )

    # 无法提取有效意图
    return IntentClaim(
        intent_text="",
        confidence=0.0,
        related_diagnosis=None
    )


def extract_intent_from_note(note: ProgressNote) -> IntentClaim:
    """
    从病程记录中提取治疗意图（基于规则）

    Args:
        note: ProgressNote 对象

    Returns:
        IntentClaim 对象
    """
    # 获取完整文本
    note_text = note.get_full_text()

    return extract_intent_from_text(note_text)


def extract_intents_batch(notes: list[ProgressNote], verbose: bool = False) -> list[IntentClaim]:
    """
    批量提取病程记录的治疗意图（基于规则）

    Args:
        notes: ProgressNote 对象列表
        verbose: 是否输出详细信息

    Returns:
        IntentClaim 对象列表
    """
    results = []

    for i, note in enumerate(notes):
        if verbose:
            print(f"正在提取第 {i + 1}/{len(notes)} 条病程记录的意图（规则引擎）...")

        try:
            intent_claim = extract_intent_from_note(note)
        except Exception as e:
            if verbose:
                print(f"  警告: 提取失败 - {e}")
            intent_claim = IntentClaim(
                intent_text="",
                confidence=0.0,
                related_diagnosis=None
            )

        results.append(intent_claim)

    return results


class RuleBasedIntentParser:
    """基于规则的意图解析器类"""

    def __init__(self):
        """初始化规则解析器"""
        pass

    def extract(self, note: ProgressNote) -> IntentClaim:
        """
        从单条病程记录提取意图

        Args:
            note: ProgressNote 对象

        Returns:
            IntentClaim 对象
        """
        return extract_intent_from_note(note)

    def extract_batch(self, notes: list[ProgressNote], verbose: bool = False) -> list[IntentClaim]:
        """
        批量提取意图

        Args:
            notes: ProgressNote 对象列表
            verbose: 是否输出详细信息

        Returns:
            IntentClaim 对象列表
        """
        return extract_intents_batch(notes, verbose)


# 便捷函数
def parse_intent(note: ProgressNote) -> IntentClaim:
    """
    便捷函数：从病程记录提取治疗意图（基于规则）

    Args:
        note: ProgressNote 对象

    Returns:
        IntentClaim 对象
    """
    return extract_intent_from_note(note)
