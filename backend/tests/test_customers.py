"""Customer management and validation tests."""


def test_customer_validation_and_crud(client, staff_headers):
    # Invalid email rejected
    bad_email = client.post(
        "/api/customers",
        headers=staff_headers,
        json={
            "customer_name": "Acme Corp",
            "email": "not-an-email",
            "phone": "+1-555-123-4567",
        },
    )
    assert bad_email.status_code == 400

    # Invalid phone rejected
    bad_phone = client.post(
        "/api/customers",
        headers=staff_headers,
        json={
            "customer_name": "Acme Corp",
            "email": "billing@acme.com",
            "phone": "12",
        },
    )
    assert bad_phone.status_code == 400

    # Valid customer creation
    created = client.post(
        "/api/customers",
        headers=staff_headers,
        json={
            "customer_name": "Acme Corp",
            "email": "Billing@Acme.com",
            "phone": "+1 (555) 123-4567",
            "address": "100 Market St",
        },
    )
    assert created.status_code == 201
    cust = created.get_json()["data"]
    assert cust["email"] == "billing@acme.com"

    # Detail includes purchase summary & order history
    detail = client.get(
        f"/api/customers/{cust['customer_id']}", headers=staff_headers
    )
    assert detail.status_code == 200
    d_data = detail.get_json()["data"]
    assert d_data["purchase_summary"]["total_orders"] == 0
    assert d_data["order_history"] == []
