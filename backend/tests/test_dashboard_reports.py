"""Dashboard and SQL-aggregated reporting endpoint tests."""


def test_dashboard_and_reports_exclude_cancelled_orders(client, staff_headers):
    cat = client.post(
        "/api/categories", headers=staff_headers, json={"category_name": "Gadgets"}
    ).get_json()["data"]
    prod = client.post(
        "/api/products",
        headers=staff_headers,
        json={
            "category_id": cat["category_id"],
            "sku": "GAD-1",
            "product_name": "Smart Plug",
            "purchase_price": 10.00,
            "selling_price": 25.00,
            "reorder_level": 5,
            "initial_stock": 10,
        },
    ).get_json()["data"]
    cust = client.post(
        "/api/customers",
        headers=staff_headers,
        json={
            "customer_name": "Bob Smith",
            "email": "bob@example.com",
            "phone": "555-222-3333",
        },
    ).get_json()["data"]

    # Active order (3 * 25 = 75)
    o1 = client.post(
        "/api/orders",
        headers=staff_headers,
        json={
            "customer_id": cust["customer_id"],
            "items": [{"product_id": prod["product_id"], "quantity": 3}],
        },
    ).get_json()["data"]
    client.patch(
        f"/api/orders/{o1['order_id']}/status",
        headers=staff_headers,
        json={"order_status": "Completed"},
    )

    # Cancelled order (2 * 25 = 50 -> must not count in sales)
    o2 = client.post(
        "/api/orders",
        headers=staff_headers,
        json={
            "customer_id": cust["customer_id"],
            "items": [{"product_id": prod["product_id"], "quantity": 2}],
        },
    ).get_json()["data"]
    client.post(f"/api/orders/{o2['order_id']}/cancel", headers=staff_headers)

    summary = client.get("/api/dashboard/summary", headers=staff_headers)
    assert summary.status_code == 200
    kpis = summary.get_json()["data"]["kpis"]
    assert kpis["total_products"] == 1
    assert kpis["total_available_stock"] == 7
    assert kpis["total_orders"] == 2
    assert kpis["total_sales"] == 75.0

    sales_report = client.get("/api/reports/sales?period=monthly", headers=staff_headers)
    assert sales_report.status_code == 200
    assert sales_report.get_json()["data"]["summary"]["total_revenue"] == 75.0

    inv_report = client.get("/api/reports/inventory", headers=staff_headers)
    assert inv_report.status_code == 200
    val = inv_report.get_json()["data"]["valuation"]
    assert val["total_units"] == 7
    assert val["total_cost_value"] == 70.0
    assert val["total_retail_value"] == 175.0

    top_products = client.get("/api/reports/top-products", headers=staff_headers)
    assert top_products.status_code == 200
    assert top_products.get_json()["data"][0]["units_sold"] == 3

    cust_report = client.get("/api/reports/customer-purchases", headers=staff_headers)
    assert cust_report.status_code == 200
    assert cust_report.get_json()["data"][0]["total_spent"] == 75.0
