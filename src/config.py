"""
配置模块
提供系统配置项和全局设置
"""

import os
from pathlib import Path


# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent


# LLM 配置
LLM_CONFIG = {
    # 是否启用 LLM 回退方案（当 LLM 调用失败时使用规则引擎）
    "use_llm_fallback": True,
    # LLM API 密钥来源
    "api_key_env_vars": ["OPENAI_API_KEY", "DEEPSEEK_API_KEY"],
    # 默认模型
    "default_model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
    # DeepSeek API Base URL
    "deepseek_base_url": os.environ.get("DEEPSEEK_BASE_URL"),
}


# 规则引擎配置
RULE_ENGINE_CONFIG = {
    # 是否启用规则引擎作为主要意图提取方案
    "enable_rule_engine": True,
    # 规则引擎置信度阈值
    "confidence_threshold": 0.5,
}


# 数据对齐配置
ALIGNMENT_CONFIG = {
    # 默认时间窗口（天）
    "default_time_window_days": 7,
    # 最大时间窗口（天）
    "max_time_window_days": 30,
}


# 漂移检测配置
DRIFT_DETECTION_CONFIG = {
    # 严重程度阈值
    "high_severity_types": ["surgery_missed", "exam_missed", "omission"],
    "medium_severity_types": ["drug_change", "drug_dose_change"],
    "low_severity_types": ["time_conflict"],
}


# 报告配置
REPORT_CONFIG = {
    # 默认输出格式
    "default_format": "txt",
    # 支持的格式
    "supported_formats": ["txt", "json", "both"],
}


def get_use_llm_fallback() -> bool:
    """
    获取是否启用 LLM 回退方案的配置

    Returns:
        bool: 是否启用回退方案
    """
    return LLM_CONFIG.get("use_llm_fallback", True)


def set_use_llm_fallback(enable: bool) -> None:
    """
    设置是否启用 LLM 回退方案

    Args:
        enable: 是否启用
    """
    LLM_CONFIG["use_llm_fallback"] = enable


def get_rule_engine_enabled() -> bool:
    """
    获取是否启用规则引擎的配置

    Returns:
        bool: 是否启用规则引擎
    """
    return RULE_ENGINE_CONFIG.get("enable_rule_engine", True)


def get_api_key_from_env() -> str | None:
    """
    从环境变量获取 API 密钥

    Returns:
        API 密钥字符串，如果未找到则返回 None
    """
    for env_var in LLM_CONFIG.get("api_key_env_vars", []):
        api_key = os.environ.get(env_var)
        if api_key and api_key != "your_api_key_here":
            return api_key
    return None


def is_llm_available() -> bool:
    """
    检查 LLM API 是否可用

    Returns:
        bool: API 密钥是否可用
    """
    return get_api_key_from_env() is not None