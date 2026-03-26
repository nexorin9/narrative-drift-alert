"""
Python-Node.js 桥接模块
提供 Python 分析引擎与 Node.js CLI 之间的接口
"""

import json
import subprocess
import sys
from typing import Any, Dict, Optional


class PythonBridge:
    """Python 分析引擎调用桥接器"""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose

    def run_analysis(
        self,
        orders_path: str,
        notes_path: str,
        output_path: str = "./drift_report",
        department: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        运行完整的漂移分析流程

        Args:
            orders_path: 医嘱数据文件路径
            notes_path: 病程记录文件路径
            output_path: 输出报告目录
            department: 可选的科室过滤

        Returns:
            分析结果字典
        """
        args = [
            sys.executable, "-m", "src.main_pipeline",
            "--orders", orders_path,
            "--notes", notes_path,
            "--output", output_path,
            "--format", "json"
        ]

        if department:
            args.extend(["--department", department])

        if self.verbose:
            args.append("--verbose")

        if self.verbose:
            print(f"[PythonBridge] Running: {' '.join(args)}")

        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            cwd=self._get_project_root()
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Analysis failed with code {result.returncode}: {result.stderr}"
            )

        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError:
            if self.verbose:
                print(f"[PythonBridge] Non-JSON output: {result.stdout}")
            return {"status": "success", "message": result.stdout}

    def run_demo(self, output_path: str = "./drift_report") -> Dict[str, Any]:
        """
        运行演示模式

        Args:
            output_path: 输出报告目录

        Returns:
            演示结果字典
        """
        args = [
            sys.executable, "-m", "src.main_pipeline",
            "--demo",
            "--output", output_path,
            "--format", "json"
        ]

        if self.verbose:
            args.append("--verbose")
            print(f"[PythonBridge] Running demo: {' '.join(args)}")

        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            cwd=self._get_project_root()
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Demo failed with code {result.returncode}: {result.stderr}"
            )

        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError:
            if self.verbose:
                print(f"[PythonBridge] Non-JSON output: {result.stdout}")
            return {"status": "success", "message": result.stdout}

    def _get_project_root(self) -> str:
        """获取项目根目录"""
        # 假设这个文件在 src/ 目录下
        current_file = __file__
        return current_file.replace("\\", "/").split("/src/")[0]

    def check_environment(self) -> Dict[str, bool]:
        """
        检查运行环境

        Returns:
            环境检查结果字典
        """
        checks = {
            "python_available": sys.executable is not None,
            "pandas_available": self._check_module("pandas"),
            "openai_available": self._check_module("openai"),
        }
        return checks

    def _check_module(self, module_name: str) -> bool:
        """检查模块是否可用"""
        try:
            __import__(module_name)
            return True
        except ImportError:
            return False


# 供 CLI 调用的便捷函数
def run_analysis_cli(
    orders: str,
    notes: str,
    output: str = "./drift_report",
    department: Optional[str] = None,
    verbose: bool = False
) -> str:
    """
    供 Node.js CLI 调用的分析入口

    Returns:
        JSON 格式的分析结果
    """
    bridge = PythonBridge(verbose=verbose)
    result = bridge.run_analysis(orders, notes, output, department)
    return json.dumps(result, ensure_ascii=False, indent=2)


def run_demo_cli(output: str = "./drift_report", verbose: bool = False) -> str:
    """
    供 Node.js CLI 调用的演示入口

    Returns:
        JSON 格式的演示结果
    """
    bridge = PythonBridge(verbose=verbose)
    result = bridge.run_demo(output)
    return json.dumps(result, ensure_ascii=False, indent=2)


def check_env_cli() -> str:
    """
    供 Node.js CLI 调用的环境检查

    Returns:
        JSON 格式的环境检查结果
    """
    bridge = PythonBridge()
    result = bridge.check_environment()
    return json.dumps(result, ensure_ascii=False, indent=2)
