"""Category and Product CRUD, duplicate SKU, and reassignment tests."""


def test_product_creation_duplicate_sku_and_soft_delete(client, staff_headers):
    cat = client.post(
        "/api/categories",
        headers=staff_headers,
        json={"category_name": "Electronics", "description": "Electronic devices"},
    )
    assert cat.status_code == 201
    cat_id = cat.get_json()["data"]["category_id"]

    prod = client.post(
        "/api/products",
        headers=staff_headers,
        json={
            "category_id": cat_id,
            "sku": "elec-001",
            "product_name": "Wireless Mouse",
            "purchase_price": 12.50,
            "selling_price": 25.00,
            "reorder_level": 5,
            "initial_stock": 20,
        },
    )
    assert prod.status_code == 201
    prod_data = prod.get_json()["data"]
    assert prod_data["sku"] == "ELEC-001"
    assert prod_data["available_quantity"] == 20
    assert prod_data["stock_status"] == "In Stock"

    # Duplicate SKU prevented
    dup = client.post(
        "/api/products",
        headers=staff_headers,
        json={
            "category_id": cat_id,
            "sku": "ELEC-001",
            "product_name": "Another Mouse",
            "purchase_price": 10,
            "selling_price": 20,
        },
    )
    assert dup.status_code == 409

    # Soft-deactivate product
    deact = client.delete(
        f"/api/products/{prod_data['product_id']}", headers=staff_headers
    )
    assert deact.status_code == 200
    assert deact.get_json()["data"]["is_active"] is False


def test_category_deletion_blocked_without_reassignment(client, staff_headers):
    c1 = client.post(
        "/api/categories", headers=staff_headers, json={"category_name": "Hardware"}
    ).get_json()["data"]
    c2 = client.post(
        "/api/categories", headers=staff_headers, json={"category_name": "Peripherals"}
    ).get_json()["data"]

    p = client.post(
        "/api/products",
        headers=staff_headers,
        json={
            "category_id": c1["category_id"],
            "sku": "HW-100",
            "product_name": "Mechanical Keyboard",
            "purchase_price": 40,
            "selling_price": 75,
        },
    )
    assert p.status_code == 201
    prod_id = p.get_json()["data"]["product_id"]

    # Blocked while active product exists
    blocked = client.delete(
        f"/api/categories/{c1['category_id']}", headers=staff_headers
    )
    assert blocked.status_code == 409

    # Allowed when safely reassigned
    reassigned = client.delete(
        f"/api/categories/{c1['category_id']}?reassign_to={c2['category_id']}",
        headers=staff_headers,
    )
    assert reassigned.status_code == 200
    assert reassigned.get_json()["data"]["is_active"] is False

    updated_prod = client.get(
        f"/api/products/{prod_id}", headers=staff_headers
    ).get_json()["data"]
    assert updated_prod["category_id"] == c2["category_id"]
