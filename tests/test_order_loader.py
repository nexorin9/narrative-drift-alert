"""
测试 HIS 医嘱数据读取模块
"""

import pytest
import os
import sys
import tempfile
import json
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.order_loader import (
    load_orders_from_csv, load_orders_from_json,
    OrderRepository, OrderLoaderError, ValidationError
)
from src.models import Order, OrderType, OrderStatus


class TestLoadOrdersFromCSV:
    """测试从 CSV 加载医嘱数据"""

    def test_load_valid_csv(self):
        """测试加载有效的 CSV 文件"""
        csv_content = """id,patient_id,doctor_id,order_time,content,order_type,status
O001,P001,D001,2024-01-15 10:00:00,阿司匹林 100mg qd,medication,pending
O002,P001,D001,2024-01-15 11:00:00,血常规,examination,executed"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            csv_path = f.name

        try:
            orders = load_orders_from_csv(csv_path)
            assert len(orders) == 2
            assert orders[0].id == "O001"
            assert orders[0].patient_id == "P001"
            assert orders[0].order_type == "medication"
            assert orders[1].id == "O002"
        finally:
            os.unlink(csv_path)

    def test_load_csv_file_not_found(self):
        """测试加载不存在的 CSV 文件"""
        with pytest.raises(OrderLoaderError, match="文件不存在"):
            load_orders_from_csv("/nonexistent/path/orders.csv")

    def test_load_csv_missing_required_field(self):
        """测试 CSV 缺少必填字段"""
        csv_content = """id,patient_id,doctor_id,order_time,content,order_type
O001,P001,D001,2024-01-15 10:00:00,阿司匹林,medication"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            csv_path = f.name

        try:
            with pytest.raises(ValidationError, match="缺少必填字段"):
                load_orders_from_csv(csv_path)
        finally:
            os.unlink(csv_path)

    def test_load_csv_invalid_order_type(self):
        """测试 CSV 包含无效的医嘱类型"""
        csv_content = """id,patient_id,doctor_id,order_time,content,order_type,status
O001,P001,D001,2024-01-15 10:00:00,阿司匹林,invalid_type,pending"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            csv_path = f.name

        try:
            with pytest.raises(ValidationError, match="无效的医嘱类型"):
                load_orders_from_csv(csv_path)
        finally:
            os.unlink(csv_path)

    def test_load_csv_invalid_status(self):
        """测试 CSV 包含无效的医嘱状态"""
        csv_content = """id,patient_id,doctor_id,order_time,content,order_type,status
O001,P001,D001,2024-01-15 10:00:00,阿司匹林,medication,invalid_status"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            csv_path = f.name

        try:
            with pytest.raises(ValidationError, match="无效的医嘱状态"):
                load_orders_from_csv(csv_path)
        finally:
            os.unlink(csv_path)


class TestLoadOrdersFromJSON:
    """测试从 JSON 加载医嘱数据"""

    def test_load_valid_json(self):
        """测试加载有效的 JSON 文件"""
        json_data = [
            {
                "id": "O001",
                "patient_id": "P001",
                "doctor_id": "D001",
                "order_time": "2024-01-15 10:00:00",
                "content": "阿司匹林 100mg qd",
                "order_type": "medication",
                "status": "pending"
            },
            {
                "id": "O002",
                "patient_id": "P001",
                "doctor_id": "D001",
                "order_time": "2024-01-15 11:00:00",
                "content": "血常规",
                "order_type": "examination",
                "status": "executed"
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False)
            json_path = f.name

        try:
            orders = load_orders_from_json(json_path)
            assert len(orders) == 2
            assert orders[0].id == "O001"
            assert orders[0].order_type == "medication"
            assert orders[1].id == "O002"
        finally:
            os.unlink(json_path)

    def test_load_json_file_not_found(self):
        """测试加载不存在的 JSON 文件"""
        with pytest.raises(OrderLoaderError, match="文件不存在"):
            load_orders_from_json("/nonexistent/path/orders.json")

    def test_load_json_invalid_root_type(self):
        """测试 JSON 根元素不是数组"""
        json_data = {"error": "not an array"}

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(json_data, f)
            json_path = f.name

        try:
            with pytest.raises(ValidationError, match="根元素必须是数组"):
                load_orders_from_json(json_path)
        finally:
            os.unlink(json_path)


class TestOrderRepository:
    """测试医嘱数据仓储类"""

    def test_repository_add_order(self):
        """测试添加单条医嘱"""
        repo = OrderRepository()
        order = Order(
            id="O001",
            patient_id="P001",
            doctor_id="D001",
            order_time=datetime(2024, 1, 15, 10, 0, 0),
            content="阿司匹林",
            order_type=OrderType.MEDICATION,
            status=OrderStatus.PENDING
        )
        repo.add_order(order)
        assert repo.get_order_count() == 1

    def test_repository_add_orders(self):
        """测试批量添加医嘱"""
        repo = OrderRepository()
        orders = [
            Order(
                id=f"O00{i}",
                patient_id="P001",
                doctor_id="D001",
                order_time=datetime(2024, 1, 15, 10, i, 0),
                content=f"医嘱{i}",
                order_type=OrderType.MEDICATION,
                status=OrderStatus.PENDING
            )
            for i in range(1, 4)
        ]
        repo.add_orders(orders)
        assert repo.get_order_count() == 3

    def test_get_orders_by_patient(self):
        """测试按患者 ID 查询医嘱"""
        repo = OrderRepository()
        orders = [
            Order(id="O001", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 10, 0, 0),
                  content="医嘱1", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O002", patient_id="P002", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 11, 0, 0),
                  content="医嘱2", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O003", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 12, 0, 0),
                  content="医嘱3", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
        ]
        repo.add_orders(orders)

        p001_orders = repo.get_orders_by_patient("P001")
        assert len(p001_orders) == 2

    def test_get_orders_by_time_range(self):
        """测试按时间范围查询医嘱"""
        repo = OrderRepository()
        orders = [
            Order(id="O001", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 10, 10, 0, 0),
                  content="医嘱1", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O002", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 10, 0, 0),
                  content="医嘱2", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O003", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 20, 10, 0, 0),
                  content="医嘱3", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
        ]
        repo.add_orders(orders)

        start = datetime(2024, 1, 12)
        end = datetime(2024, 1, 18)
        filtered = repo.get_orders_by_time_range(start, end)
        assert len(filtered) == 1
        assert filtered[0].id == "O002"

    def test_get_orders_by_type(self):
        """测试按医嘱类型查询"""
        repo = OrderRepository()
        orders = [
            Order(id="O001", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 10, 0, 0),
                  content="阿司匹林", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O002", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 11, 0, 0),
                  content="血常规", order_type=OrderType.LABORATORY, status=OrderStatus.PENDING),
        ]
        repo.add_orders(orders)

        med_orders = repo.get_orders_by_type(OrderType.MEDICATION)
        assert len(med_orders) == 1
        assert med_orders[0].content == "阿司匹林"

    def test_get_patient_ids(self):
        """测试获取所有患者 ID"""
        repo = OrderRepository()
        orders = [
            Order(id="O001", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 10, 0, 0),
                  content="医嘱1", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O002", patient_id="P002", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 11, 0, 0),
                  content="医嘱2", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O003", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 12, 0, 0),
                  content="医嘱3", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
        ]
        repo.add_orders(orders)

        patient_ids = repo.get_patient_ids()
        assert len(patient_ids) == 2
        assert "P001" in patient_ids
        assert "P002" in patient_ids

    def test_get_order_count_by_type(self):
        """测试按类型统计医嘱数量"""
        repo = OrderRepository()
        orders = [
            Order(id="O001", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 10, 0, 0),
                  content="医嘱1", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O002", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 11, 0, 0),
                  content="医嘱2", order_type=OrderType.MEDICATION, status=OrderStatus.PENDING),
            Order(id="O003", patient_id="P001", doctor_id="D001",
                  order_time=datetime(2024, 1, 15, 12, 0, 0),
                  content="医嘱3", order_type=OrderType.LABORATORY, status=OrderStatus.PENDING),
        ]
        repo.add_orders(orders)

        counts = repo.get_order_count_by_type()
        assert counts["medication"] == 2
        assert counts["laboratory"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
