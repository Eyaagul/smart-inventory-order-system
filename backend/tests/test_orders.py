"""Order creation, insufficient stock rollback, price snapshot, and cancellation tests."""

from app.extensions import db
from app.models.inventory import Inventory
from app.models.order import Order
from app.models.stock_movement import StockMovement


def _setup_catalog_and_customer(client, headers):
    cat = client.post(
        "/api/categories", headers=headers, json={"category_name": "Office"}
    ).get_json()["data"]
    p1 = client.post(
        "/api/products",
        headers=headers,
        json={
            "category_id": cat["category_id"],
            "sku": "OFF-1",
            "product_name": "Desk Lamp",
            "purchase_price": 20.00,
            "selling_price": 50.00,
            "reorder_level": 2,
            "initial_stock": 10,
        },
    ).get_json()["data"]
    p2 = client.post(
        "/api/products",
        headers=headers,
        json={
            "category_id": cat["category_id"],
            "sku": "OFF-2",
            "product_name": "Monitor Stand",
            "purchase_price": 30.00,
            "selling_price": 80.00,
            "reorder_level": 2,
            "initial_stock": 5,
        },
    ).get_json()["data"]
    cust = client.post(
        "/api/customers",
        headers=headers,
        json={
            "customer_name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "555-010-2030",
        },
    ).get_json()["data"]
    return p1, p2, cust


def test_multi_product_order_and_price_snapshot(client, staff_headers):
    p1, p2, cust = _setup_catalog_and_customer(client, staff_headers)

    order_res = client.post(
        "/api/orders",
        headers=staff_headers,
        json={
            "customer_id": cust["customer_id"],
            "items": [
                {"product_id": p1["product_id"], "quantity": 2},
                {"product_id": p2["product_id"], "quantity": 1},
            ],
        },
    )
    assert order_res.status_code == 201
    order = order_res.get_json()["data"]
    assert order["total_amount"] == 180.00
    assert order["order_status"] == "Pending"
    assert len(order["items"]) == 2

    # Verify inventory deducted
    inv1 = Inventory.query.filter_by(product_id=p1["product_id"]).first()
    inv2 = Inventory.query.filter_by(product_id=p2["product_id"]).first()
    assert inv1.available_quantity == 8
    assert inv2.available_quantity == 4

    # Update product price afterwards — historical order must remain 180.00
    client.put(
        f"/api/products/{p1['product_id']}",
        headers=staff_headers,
        json={"selling_price": 99.00},
    )
    fetched = client.get(f"/api/orders/{order['order_id']}", headers=staff_headers)
    assert fetched.status_code == 200
    assert fetched.get_json()["data"]["total_amount"] == 180.00


def test_insufficient_inventory_rolls_back_entire_order(client, staff_headers):
    p1, p2, cust = _setup_catalog_and_customer(client, staff_headers)

    # p1 has enough (3 <= 10), p2 does NOT (99 > 5)
    failed = client.post(
        "/api/orders",
        headers=staff_headers,
        json={
            "customer_id": cust["customer_id"],
            "items": [
                {"product_id": p1["product_id"], "quantity": 3},
                {"product_id": p2["product_id"], "quantity": 99},
            ],
        },
    )
    assert failed.status_code == 409
    assert Order.query.count() == 0
    assert Inventory.query.filter_by(product_id=p1["product_id"]).first().available_quantity == 10
    assert Inventory.query.filter_by(product_id=p2["product_id"]).first().available_quantity == 5
    assert StockMovement.query.filter_by(movement_type="SALE").count() == 0


def test_transaction_rollback_on_unexpected_failure(client, staff_headers, monkeypatch):
    p1, p2, cust = _setup_catalog_and_customer(client, staff_headers)

    def broken_commit():
        raise RuntimeError("Simulated DB commit failure")

    monkeypatch.setattr(db.session, "commit", broken_commit)

    res = client.post(
        "/api/orders",
        headers=staff_headers,
        json={
            "customer_id": cust["customer_id"],
            "items": [{"product_id": p1["product_id"], "quantity": 2}],
        },
    )
    assert res.status_code == 500
    monkeypatch.undo()

    # Entire order & stock deduction must be rolled back
    assert Order.query.count() == 0
    assert Inventory.query.filter_by(product_id=p1["product_id"]).first().available_quantity == 10
    assert StockMovement.query.filter_by(movement_type="SALE").count() == 0


def test_order_cancellation_restores_stock_once_only(client, staff_headers):
    p1, p2, cust = _setup_catalog_and_customer(client, staff_headers)

    order = client.post(
        "/api/orders",
        headers=staff_headers,
        json={
            "customer_id": cust["customer_id"],
            "items": [
                {"product_id": p1["product_id"], "quantity": 4},
                {"product_id": p2["product_id"], "quantity": 2},
            ],
        },
    ).get_json()["data"]

    # Transition Pending -> Processing (still eligible for cancellation)
    proc = client.patch(
        f"/api/orders/{order['order_id']}/status",
        headers=staff_headers,
        json={"order_status": "Processing"},
    )
    assert proc.status_code == 200

    # Cancel order -> restores stock
    cancelled = client.post(
        f"/api/orders/{order['order_id']}/cancel",
        headers=staff_headers,
        json={"reason": "Customer requested cancellation"},
    )
    assert cancelled.status_code == 200
    assert cancelled.get_json()["data"]["order_status"] == "Cancelled"
    assert Inventory.query.filter_by(product_id=p1["product_id"]).first().available_quantity == 10
    assert Inventory.query.filter_by(product_id=p2["product_id"]).first().available_quantity == 5

    # Repeated cancellation must be rejected and NOT double-restore stock
    repeat = client.post(
        f"/api/orders/{order['order_id']}/cancel",
        headers=staff_headers,
    )
    assert repeat.status_code == 409
    assert Inventory.query.filter_by(product_id=p1["product_id"]).first().available_quantity == 10
    assert StockMovement.query.filter_by(movement_type="SALE_RETURN").count() == 2
