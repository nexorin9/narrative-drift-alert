"""
HIS 医嘱数据读取模块
支持从 CSV/JSON 文件读取医嘱数据
"""

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import Order, OrderStatus, OrderType


class OrderLoaderError(Exception):
    """医嘱数据加载异常"""
    pass


class ValidationError(OrderLoaderError):
    """数据验证异常"""
    pass


def load_orders_from_csv(file_path: str) -> list[Order]:
    """
    从 CSV 文件读取医嘱数据

    CSV 格式要求（第一行必须为表头）：
    id,patient_id,doctor_id,order_time,content,order_type,status

    Args:
        file_path: CSV 文件路径

    Returns:
        Order 对象列表

    Raises:
        OrderLoaderError: 文件读取或解析失败
        ValidationError: 数据验证失败
    """
    try:
        path = Path(file_path)
        if not path.exists():
            raise OrderLoaderError(f"文件不存在: {file_path}")

        orders = []
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row_num, row in enumerate(reader, start=2):
                try:
                    order = _parse_order_row(row)
                    orders.append(order)
                except ValidationError as e:
                    raise ValidationError(f"第 {row_num} 行数据验证失败: {e}")

        return orders

    except csv.Error as e:
        raise OrderLoaderError(f"CSV 解析失败: {e}")
    except IOError as e:
        raise OrderLoaderError(f"文件读取失败: {e}")


def load_orders_from_json(file_path: str) -> list[Order]:
    """
    从 JSON 文件读取医嘱数据

    JSON 格式：
    [
        {
            "id": "...",
            "patient_id": "...",
            "doctor_id": "...",
            "order_time": "YYYY-MM-DD HH:MM:SS",
            "content": "...",
            "order_type": "medication|examination|laboratory|procedure|nursing|diet|other",
            "status": "pending|executed|cancelled|completed"
        },
        ...
    ]

    Args:
        file_path: JSON 文件路径

    Returns:
        Order 对象列表

    Raises:
        OrderLoaderError: 文件读取或解析失败
        ValidationError: 数据验证失败
    """
    try:
        path = Path(file_path)
        if not path.exists():
            raise OrderLoaderError(f"文件不存在: {file_path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, list):
            raise ValidationError("JSON 根元素必须是数组")

        orders = []
        for idx, item in enumerate(data):
            if not isinstance(item, dict):
                raise ValidationError(f"第 {idx} 项不是对象")

            try:
                order = _parse_order_dict(item)
                orders.append(order)
            except (ValidationError, ValueError, TypeError) as e:
                raise ValidationError(f"第 {idx} 项数据解析失败: {e}")

        return orders

    except json.JSONDecodeError as e:
        raise OrderLoaderError(f"JSON 解析失败: {e}")
    except IOError as e:
        raise OrderLoaderError(f"文件读取失败: {e}")


def _parse_order_row(row: dict) -> Order:
    """解析 CSV 行数据"""
    # 验证必填字段
    required_fields = ["id", "patient_id", "doctor_id", "order_time", "content", "order_type", "status"]
    for field in required_fields:
        if field not in row or not row[field].strip():
            raise ValidationError(f"缺少必填字段: {field}")

    # 解析时间
    try:
        order_time = datetime.strptime(row["order_time"].strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            order_time = datetime.strptime(row["order_time"].strip(), "%Y-%m-%d")
        except ValueError:
            raise ValidationError(f"无效的时间格式: {row['order_time']}")

    # 解析医嘱类型
    try:
        order_type = OrderType(row["order_type"].strip().lower())
    except ValueError:
        valid_types = [t.value for t in OrderType]
        raise ValidationError(f"无效的医嘱类型: {row['order_type']}，有效值: {valid_types}")

    # 解析医嘱状态
    try:
        status = OrderStatus(row["status"].strip().lower())
    except ValueError:
        valid_statuses = [s.value for s in OrderStatus]
        raise ValidationError(f"无效的医嘱状态: {row['status']}，有效值: {valid_statuses}")

    return Order(
        id=row["id"].strip(),
        patient_id=row["patient_id"].strip(),
        doctor_id=row["doctor_id"].strip(),
        department=row["department"].strip() if row.get("department") and row["department"].strip() else None,
        hospital=row["hospital"].strip() if row.get("hospital") and row["hospital"].strip() else None,
        order_time=order_time,
        content=row["content"].strip(),
        order_type=order_type,
        status=status
    )


def _parse_order_dict(data: dict) -> Order:
    """解析 JSON 字典数据"""
    # 验证必填字段
    required_fields = ["id", "patient_id", "doctor_id", "order_time", "content", "order_type", "status"]
    for field in required_fields:
        if field not in data or not data[field]:
            raise ValidationError(f"缺少必填字段: {field}")

    # 解析时间
    try:
        if isinstance(data["order_time"], str):
            order_time = datetime.strptime(data["order_time"].strip(), "%Y-%m-%d %H:%M:%S")
        else:
            order_time = data["order_time"]
    except ValueError:
        try:
            order_time = datetime.strptime(str(data["order_time"]).strip(), "%Y-%m-%d")
        except ValueError:
            raise ValidationError(f"无效的时间格式: {data['order_time']}")

    # 解析医嘱类型
    try:
        order_type = OrderType(str(data["order_type"]).strip().lower())
    except ValueError:
        valid_types = [t.value for t in OrderType]
        raise ValidationError(f"无效的医嘱类型: {data['order_type']}，有效值: {valid_types}")

    # 解析医嘱状态
    try:
        status = OrderStatus(str(data["status"]).strip().lower())
    except ValueError:
        valid_statuses = [s.value for s in OrderStatus]
        raise ValidationError(f"无效的医嘱状态: {data['status']}，有效值: {valid_statuses}")

    return Order(
        id=str(data["id"]).strip(),
        patient_id=str(data["patient_id"]).strip(),
        doctor_id=str(data["doctor_id"]).strip(),
        department=str(data["department"]).strip() if data.get("department") and str(data["department"]).strip() else None,
        hospital=str(data["hospital"]).strip() if data.get("hospital") and str(data["hospital"]).strip() else None,
        order_time=order_time,
        content=str(data["content"]).strip(),
        order_type=order_type,
        status=status
    )


class OrderRepository:
    """医嘱数据仓储类，提供查询接口"""

    def __init__(self, orders: Optional[list[Order]] = None):
        """
        初始化仓储

        Args:
            orders: Order 对象列表，如果为 None 则为空仓储
        """
        self._orders: list[Order] = orders if orders is not None else []

    def add_order(self, order: Order) -> None:
        """添加单条医嘱"""
        self._orders.append(order)

    def add_orders(self, orders: list[Order]) -> None:
        """批量添加医嘱"""
        self._orders.extend(orders)

    def load_from_csv(self, file_path: str) -> None:
        """从 CSV 文件加载医嘱数据"""
        orders = load_orders_from_csv(file_path)
        self._orders.extend(orders)

    def load_from_json(self, file_path: str) -> None:
        """从 JSON 文件加载医嘱数据"""
        orders = load_orders_from_json(file_path)
        self._orders.extend(orders)

    def get_all(self) -> list[Order]:
        """获取所有医嘱"""
        return list(self._orders)

    def get_by_id(self, order_id: str) -> Optional[Order]:
        """根据 ID 获取医嘱"""
        for order in self._orders:
            if order.id == order_id:
                return order
        return None

    def get_orders_by_patient(self, patient_id: str) -> list[Order]:
        """
        根据患者 ID 获取所有医嘱

        Args:
            patient_id: 患者ID

        Returns:
            该患者的所有医嘱，按时间排序
        """
        orders = [o for o in self._orders if o.patient_id == patient_id]
        orders.sort(key=lambda x: x.order_time)
        return orders

    def get_orders_by_doctor(self, doctor_id: str) -> list[Order]:
        """
        根据医生 ID 获取所有医嘱

        Args:
            doctor_id: 医生ID

        Returns:
            该医生的所有医嘱，按时间排序
        """
        orders = [o for o in self._orders if o.doctor_id == doctor_id]
        orders.sort(key=lambda x: x.order_time)
        return orders

    def get_orders_by_time_range(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Order]:
        """
        根据时间范围获取医嘱

        Args:
            start_time: 开始时间（包含），如果为 None 则不限制开始
            end_time: 结束时间（包含），如果为 None 则不限制结束

        Returns:
            时间范围内的医嘱列表
        """
        orders = self._orders

        if start_time is not None:
            orders = [o for o in orders if o.order_time >= start_time]

        if end_time is not None:
            orders = [o for o in orders if o.order_time <= end_time]

        orders.sort(key=lambda x: x.order_time)
        return orders

    def get_orders_by_patient_and_time_range(
        self,
        patient_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Order]:
        """
        根据患者 ID 和时间范围获取医嘱

        Args:
            patient_id: 患者ID
            start_time: 开始时间（包含）
            end_time: 结束时间（包含）

        Returns:
            符合条件的医嘱列表
        """
        orders = self.get_orders_by_patient(patient_id)

        if start_time is not None:
            orders = [o for o in orders if o.order_time >= start_time]

        if end_time is not None:
            orders = [o for o in orders if o.order_time <= end_time]

        return orders

    def get_orders_by_type(self, order_type: OrderType) -> list[Order]:
        """
        根据医嘱类型获取医嘱

        Args:
            order_type: 医嘱类型

        Returns:
            该类型的所有医嘱
        """
        type_value = order_type.value if isinstance(order_type, OrderType) else order_type
        return [o for o in self._orders if o.order_type == type_value]

    def get_orders_by_status(self, status: OrderStatus) -> list[Order]:
        """
        根据医嘱状态获取医嘱

        Args:
            status: 医嘱状态

        Returns:
            该状态的所有医嘱
        """
        status_value = status.value if isinstance(status, OrderStatus) else status
        return [o for o in self._orders if o.status == status_value]

    def get_orders_by_department(self, department: str) -> list[Order]:
        """
        根据科室获取医嘱

        Args:
            department: 科室名称

        Returns:
            该科室的所有医嘱
        """
        return [o for o in self._orders if o.department == department]

    def get_orders_by_hospital(self, hospital: str) -> list[Order]:
        """
        根据院区获取医嘱

        Args:
            hospital: 院区名称

        Returns:
            该院区的所有医嘱
        """
        return [o for o in self._orders if o.hospital == hospital]

    def get_departments(self) -> list[str]:
        """获取所有科室（去重）"""
        return list(set(o.department for o in self._orders if o.department))

    def get_hospitals(self) -> list[str]:
        """获取所有院区（去重）"""
        return list(set(o.hospital for o in self._orders if o.hospital))

    def get_patient_ids(self) -> list[str]:
        """获取所有患者 ID（去重）"""
        return list(set(o.patient_id for o in self._orders))

    def get_doctor_ids(self) -> list[str]:
        """获取所有医生 ID（去重）"""
        return list(set(o.doctor_id for o in self._orders))

    def get_order_count(self) -> int:
        """获取医嘱总数"""
        return len(self._orders)

    def get_patient_count(self) -> int:
        """获取患者总数"""
        return len(self.get_patient_ids())

    def get_order_count_by_type(self) -> dict[str, int]:
        """获取各类型医嘱数量统计"""
        stats = {}
        for order in self._orders:
            type_value = order.order_type.value if hasattr(order.order_type, 'value') else str(order.order_type)
            stats[type_value] = stats.get(type_value, 0) + 1
        return stats

    def get_order_count_by_status(self) -> dict[str, int]:
        """获取各状态医嘱数量统计"""
        stats = {}
        for order in self._orders:
            status_value = order.status.value if hasattr(order.status, 'value') else str(order.status)
            stats[status_value] = stats.get(status_value, 0) + 1
        return stats
