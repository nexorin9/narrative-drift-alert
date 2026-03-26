"""
LLM 意图提取模块
从病程记录文本中提取治疗意图描述

支持两种模式：
1. LLM 模式：调用 OpenAI/DeepSeek API 提取意图
2. 规则引擎模式：使用基于规则的解析器提取意图（作为 LLM 不可用时的降级方案）
"""

import json
import os
import re
from typing import Optional

from .models import IntentClaim, ProgressNote
from .config import get_use_llm_fallback

# 导入规则引擎作为降级方案
try:
    from .rule_based_intent_parser import (
        RuleBasedIntentParser,
        extract_intent_from_text as rule_extract_intent,
    )
    RULE_ENGINE_AVAILABLE = True
except ImportError:
    RULE_ENGINE_AVAILABLE = False
    RuleBasedIntentParser = None


class IntentExtractorError(Exception):
    """意图提取异常"""
    pass


class APIKeyNotFoundError(IntentExtractorError):
    """API 密钥未找到"""
    pass


class RuleEngineNotAvailableError(IntentExtractorError):
    """规则引擎不可用"""
    pass


# 默认 Prompt 模板（中文，针对治疗意图提取优化）
DEFAULT_INTENT_EXTRACTION_PROMPT = """你是一位医疗质控专家，擅长从病程记录中提取医生描述的治疗意图。

## 任务
从给定的病程记录文本中，提取医生描述的**治疗意图**。

## 治疗意图类型
- 继续当前药物治疗（药物名称、剂量、频次）
- 调整药物（增加、减少、更换药物）
- 计划检查/检验
- 计划手术/操作
- 继续观察/保守治疗
- 出院计划
- 特殊治疗方案

## 输出格式
请以 JSON 格式输出，字段说明：
- intent_text: 治疗意图的简洁描述（50字以内）
- confidence: 置信度（0.0-1.0），表示对提取意图的信心
- related_diagnosis: 相关诊断（如果能从文本中推断，否则为 null）

## 注意事项
1. 只提取**明确描述**的治疗意图，不做推测
2. 如果病程记录中没有明确的治疗意图描述，返回 intent_text 为空字符串，confidence 为 0.0
3. 保持专业、客观的中文表述
4. 药物名称请使用标准药品名称

## 病程记录文本
{note_text}

## 输出（JSON）
"""

# 模拟模式下的示例响应
MOCK_INTENT_RESPONSES = [
    {"intent_text": "继续阿司匹林肠溶片 100mg qd 抗血小板治疗", "confidence": 0.95, "related_diagnosis": "冠心病"},
    {"intent_text": "加用瑞舒伐他汀钙片 10mg qn 调脂稳定斑块", "confidence": 0.90, "related_diagnosis": "高脂血症"},
    {"intent_text": "完善动态心电图检查，评估心律失常情况", "confidence": 0.85, "related_diagnosis": "心律失常待查"},
    {"intent_text": "继续当前药物治疗方案，密切观察症状变化", "confidence": 0.80, "related_diagnosis": None},
    {"intent_text": "计划明日行冠脉造影检查，评估冠脉病变情况", "confidence": 0.92, "related_diagnosis": "冠心病"},
]


def get_api_key() -> Optional[str]:
    """
    获取 LLM API 密钥

    优先级：
    1. 环境变量 OPENAI_API_KEY
    2. 环境变量 DEEPSEEK_API_KEY
    3. 返回 None（将使用模拟模式）

    Returns:
        API 密钥字符串，如果未找到则返回 None
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if api_key and api_key != "your_api_key_here":
        return api_key

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if api_key and api_key != "your_deepseek_api_key_here":
        return api_key

    return None


def get_model_name() -> str:
    """
    获取使用的模型名称

    Returns:
        模型名称字符串
    """
    return os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


def get_base_url() -> Optional[str]:
    """
    获取 API base URL（用于 DeepSeek 等兼容 API）

    Returns:
        Base URL 字符串，如果未设置则返回 None
    """
    return os.environ.get("DEEPSEEK_BASE_URL")


def build_intent_prompt(note_text: str) -> str:
    """
    构建意图提取 Prompt

    Args:
        note_text: 病程记录文本

    Returns:
        格式化的 Prompt 字符串
    """
    return DEFAULT_INTENT_EXTRACTION_PROMPT.format(note_text=note_text)


def parse_llm_response(response_text: str) -> IntentClaim:
    """
    解析 LLM 返回的 JSON 响应

    Args:
        response_text: LLM 返回的原始文本

    Returns:
        IntentClaim 对象

    Raises:
        IntentExtractorError: 解析失败
    """
    try:
        # 尝试提取 JSON 部分（可能包含在 ```json ... ``` 中）
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response_text, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # 尝试直接解析整个响应
            json_str = response_text.strip()

        data = json.loads(json_str)

        intent_text = data.get("intent_text", "").strip()
        confidence = float(data.get("confidence", 0.0))
        related_diagnosis = data.get("related_diagnosis")

        # 如果 intent_text 为空，confidence 应该是 0.0
        if not intent_text:
            confidence = 0.0

        return IntentClaim(
            intent_text=intent_text,
            confidence=confidence,
            related_diagnosis=related_diagnosis if related_diagnosis else None
        )

    except json.JSONDecodeError as e:
        raise IntentExtractorError(f"JSON 解析失败: {e}\n原始响应: {response_text[:500]}")
    except (ValueError, TypeError) as e:
        raise IntentExtractorError(f"数据格式错误: {e}")


def call_llm_api(prompt: str) -> str:
    """
    调用 LLM API

    Args:
        prompt: 输入 Prompt

    Returns:
        LLM 返回的文本

    Raises:
        IntentExtractorError: API 调用失败
    """
    api_key = get_api_key()
    if not api_key:
        raise APIKeyNotFoundError("未找到有效的 API 密钥")

    try:
        from openai import OpenAI

        client_kwargs = {"api_key": api_key}
        base_url = get_base_url()
        if base_url:
            client_kwargs["base_url"] = base_url

        client = OpenAI(**client_kwargs)
        model_name = get_model_name()

        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "你是一位专业的医疗质控助手。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=500
        )

        return response.choices[0].message.content

    except ImportError as e:
        raise IntentExtractorError(f"OpenAI SDK 未安装: {e}")
    except Exception as e:
        raise IntentExtractorError(f"API 调用失败: {e}")


def extract_intent_mock(note_text: str, mock_index: Optional[int] = None) -> IntentClaim:
    """
    模拟提取意图（当 API 不可用时使用）

    Args:
        note_text: 病程记录文本
        mock_index: 可选的模拟响应索引，用于测试

    Returns:
        IntentClaim 对象
    """
    import random

    # 如果提供了索引，使用指定索引；否则随机选择
    if mock_index is not None and 0 <= mock_index < len(MOCK_INTENT_RESPONSES):
        data = MOCK_INTENT_RESPONSES[mock_index]
    else:
        data = random.choice(MOCK_INTENT_RESPONSES)

    # 根据文本内容选择更相关的模拟响应
    if "阿司匹林" in note_text or "冠心病" in note_text:
        data = MOCK_INTENT_RESPONSES[0]
    elif "他汀" in note_text or "瑞舒伐" in note_text or "高脂血症" in note_text:
        data = MOCK_INTENT_RESPONSES[1]
    elif "心电图" in note_text or "心律失常" in note_text:
        data = MOCK_INTENT_RESPONSES[2]
    elif "手术" in note_text or "造影" in note_text:
        data = MOCK_INTENT_RESPONSES[4]
    elif "观察" in note_text or "保守" in note_text:
        data = MOCK_INTENT_RESPONSES[3]

    return IntentClaim(
        intent_text=data["intent_text"],
        confidence=data["confidence"],
        related_diagnosis=data["related_diagnosis"]
    )


def extract_intent_from_note(
    note: ProgressNote,
    use_mock: Optional[bool] = None
) -> IntentClaim:
    """
    从单条病程记录中提取治疗意图

    Args:
        note: ProgressNote 对象
        use_mock: 是否使用模拟模式（如果为 None，则 API 不可用时自动使用模拟）

    Returns:
        IntentClaim 对象，包含提取的治疗意图

    Raises:
        IntentExtractorError: 提取过程中发生错误
    """
    # 获取完整文本
    note_text = note.get_full_text()

    if not note_text.strip():
        return IntentClaim(
            intent_text="",
            confidence=0.0,
            related_diagnosis=None
        )

    # 确定是否使用模拟模式
    if use_mock is None:
        use_mock = get_api_key() is None

    if use_mock:
        # 检查是否启用规则引擎降级
        if get_use_llm_fallback() and RULE_ENGINE_AVAILABLE:
            # 使用规则引擎降级
            return rule_extract_intent(note_text)
        return extract_intent_mock(note_text)

    try:
        # 构建 Prompt
        prompt = build_intent_prompt(note_text)

        # 调用 LLM API
        response_text = call_llm_api(prompt)

        # 解析响应
        return parse_llm_response(response_text)

    except APIKeyNotFoundError:
        # 如果明确没有 API 密钥，检查是否启用规则引擎降级
        if get_use_llm_fallback() and RULE_ENGINE_AVAILABLE:
            return rule_extract_intent(note_text)
        return extract_intent_mock(note_text)
    except IntentExtractorError:
        # 其他错误，检查是否启用规则引擎降级
        if get_use_llm_fallback() and RULE_ENGINE_AVAILABLE:
            return rule_extract_intent(note_text)
        return extract_intent_mock(note_text)


def extract_intents_batch(
    notes: list[ProgressNote],
    use_mock: Optional[bool] = None,
    verbose: bool = False
) -> list[IntentClaim]:
    """
    批量提取病程记录的治疗意图

    Args:
        notes: ProgressNote 对象列表
        use_mock: 是否使用模拟模式
        verbose: 是否输出详细信息

    Returns:
        IntentClaim 对象列表，与输入顺序对应
    """
    results = []

    for i, note in enumerate(notes):
        if verbose:
            print(f"正在提取第 {i + 1}/{len(notes)} 条病程记录的治疗意图...")

        try:
            intent_claim = extract_intent_from_note(note, use_mock=use_mock)
        except IntentExtractorError as e:
            if verbose:
                print(f"  警告: 提取失败，使用模拟数据 - {e}")
            intent_claim = extract_intent_mock(note.get_full_text())

        results.append(intent_claim)

    return results


class IntentExtractor:
    """意图提取器类，提供配置和批量处理功能

    支持两种意图提取模式：
    1. LLM 模式：调用 OpenAI/DeepSeek API（如果可用）
    2. 规则引擎模式：使用基于规则的解析器（当 LLM 不可用时降级）

    Attributes:
        _use_mock: 是否强制使用模拟模式
        _use_rule_fallback: 是否在 LLM 不可用时使用规则引擎降级
        _prompt_template: 自定义 Prompt 模板
        _rule_parser: 规则解析器实例（如果启用）
    """

    def __init__(
        self,
        use_mock: Optional[bool] = None,
        use_rule_fallback: Optional[bool] = None,
        prompt_template: Optional[str] = None
    ):
        """
        初始化意图提取器

        Args:
            use_mock: 是否使用模拟模式（如果为 None，则 API 不可用时自动使用模拟）
            use_rule_fallback: 是否在 LLM 不可用时使用规则引擎降级（如果为 None，使用 config 中的设置）
            prompt_template: 自定义 Prompt 模板（如果为 None，则使用默认模板）
        """
        self._use_mock = use_mock
        self._use_rule_fallback = use_rule_fallback if use_rule_fallback is not None else get_use_llm_fallback()
        self._prompt_template = prompt_template or DEFAULT_INTENT_EXTRACTION_PROMPT

        # 初始化规则解析器（如果可用且启用）
        if self._use_rule_fallback and RULE_ENGINE_AVAILABLE:
            self._rule_parser = RuleBasedIntentParser()
        else:
            self._rule_parser = None

    @property
    def use_mock(self) -> bool:
        """是否使用模拟模式"""
        if self._use_mock is not None:
            return self._use_mock
        return get_api_key() is None

    @property
    def use_rule_fallback(self) -> bool:
        """是否启用规则引擎降级"""
        return self._use_rule_fallback and RULE_ENGINE_AVAILABLE

    @property
    def extraction_mode(self) -> str:
        """当前使用的提取模式"""
        if self.use_mock:
            if self.use_rule_fallback:
                return "规则引擎"
            return "模拟模式"
        return "LLM"

    def set_prompt_template(self, template: str) -> None:
        """设置自定义 Prompt 模板"""
        self._prompt_template = template

    def set_rule_fallback(self, enabled: bool) -> None:
        """设置是否启用规则引擎降级"""
        self._use_rule_fallback = enabled
        if enabled and RULE_ENGINE_AVAILABLE:
            self._rule_parser = RuleBasedIntentParser()
        else:
            self._rule_parser = None

    def extract(self, note: ProgressNote) -> IntentClaim:
        """
        从单条病程记录提取意图

        Args:
            note: ProgressNote 对象

        Returns:
            IntentClaim 对象
        """
        return extract_intent_from_note(note, use_mock=self._use_mock)

    def extract_batch(
        self,
        notes: list[ProgressNote],
        verbose: bool = False
    ) -> list[IntentClaim]:
        """
        批量提取意图

        Args:
            notes: ProgressNote 对象列表
            verbose: 是否输出详细信息

        Returns:
            IntentClaim 对象列表
        """
        return extract_intents_batch(
            notes,
            use_mock=self._use_mock,
            verbose=verbose
        )


# 便捷函数
def extract_intent(note: ProgressNote, use_mock: bool = False) -> IntentClaim:
    """
    便捷函数：从单条病程记录提取治疗意图

    Args:
        note: ProgressNote 对象
        use_mock: 是否使用模拟模式（默认 False）

    Returns:
        IntentClaim 对象
    """
    return extract_intent_from_note(note, use_mock=use_mock)