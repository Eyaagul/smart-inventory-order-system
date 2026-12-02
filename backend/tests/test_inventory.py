"""Inventory stock-in, stock-out, adjustment, and negative stock prevention tests."""


def _create_product(client, headers, initial_stock=10, reorder_level=5):
    cat = client.post(
        "/api/categories",
        headers=headers,
        json={"category_name": "Inventory Cat"},
    ).get_json()["data"]
    prod = client.post(
        "/api/products",
        headers=headers,
        json={
            "category_id": cat["category_id"],
            "sku": "INV-001",
            "product_name": "USB-C Hub",
            "purchase_price": 15,
            "selling_price": 30,
            "reorder_level": reorder_level,
            "initial_stock": initial_stock,
        },
    ).get_json()["data"]
    return prod["product_id"]


def test_stock_in_stock_out_adjustment_and_negative_prevention(client, staff_headers):
    pid = _create_product(client, staff_headers, initial_stock=10, reorder_level=5)

    # Stock In +15 -> 25
    res_in = client.post(
        "/api/inventory/stock-in",
        headers=staff_headers,
        json={"product_id": pid, "quantity": 15, "reason": "Supplier delivery"},
    )
    assert res_in.status_code == 200
    assert res_in.get_json()["data"]["inventory"]["available_quantity"] == 25
    assert res_in.get_json()["data"]["movement"]["movement_type"] == "STOCK_IN"

    # Stock Out -21 -> 4 (Low Stock since <= 5)
    res_out = client.post(
        "/api/inventory/stock-out",
        headers=staff_headers,
        json={"product_id": pid, "quantity": 21, "reason": "Warehouse transfer"},
    )
    assert res_out.status_code == 200
    inv_out = res_out.get_json()["data"]["inventory"]
    assert inv_out["available_quantity"] == 4
    assert inv_out["stock_status"] == "Low Stock"

    # Negative stock prevented on stock-out
    neg_out = client.post(
        "/api/inventory/stock-out",
        headers=staff_headers,
        json={"product_id": pid, "quantity": 10, "reason": "Too much"},
    )
    assert neg_out.status_code == 409

    # Manual adjustment requires reason and forbids negative
    no_reason = client.post(
        "/api/inventory/adjustment",
        headers=staff_headers,
        json={"product_id": pid, "new_quantity": 2, "reason": ""},
    )
    assert no_reason.status_code == 400

    neg_adj = client.post(
        "/api/inventory/adjustment",
        headers=staff_headers,
        json={"product_id": pid, "quantity_change": -10, "reason": "Damage"},
    )
    assert neg_adj.status_code == 409

    good_adj = client.post(
        "/api/inventory/adjustment",
        headers=staff_headers,
        json={"product_id": pid, "new_quantity": 0, "reason": "Cycle count audit"},
    )
    assert good_adj.status_code == 200
    assert good_adj.get_json()["data"]["inventory"]["stock_status"] == "Out of Stock"

    # Verify movement history logged all 4 transitions (initial + in + out + adjust)
    moves = client.get(
        f"/api/inventory/movements?product_id={pid}", headers=staff_headers
    )
    assert moves.status_code == 200
    assert moves.get_json()["meta"]["total"] == 4
