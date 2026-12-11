from app.models import OrderStatus, UserRole


def test_buyer_cannot_access_factory_inventory(client, make_user, auth_header):
    buyer = make_user(UserRole.buyer)
    response = client.get("/api/v1/inventory/materials", headers=auth_header(buyer))
    assert response.status_code == 403


def test_buyer_only_sees_own_orders(client, make_buyer, make_order, auth_header):
    buyer_a, profile_a = make_buyer("buyer-a")
    _, profile_b = make_buyer("buyer-b")
    own_order = make_order(profile_a, OrderStatus.approved)
    make_order(profile_b, OrderStatus.approved)

    response = client.get("/api/v1/orders", headers=auth_header(buyer_a))
    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [own_order.id]

    other_order_response = client.get(
        f"/api/v1/orders/{make_order(profile_b, OrderStatus.approved).id}",
        headers=auth_header(buyer_a),
    )
    assert other_order_response.status_code == 404


def test_missing_token_is_rejected(client):
    response = client.get("/api/v1/inventory/stock")
    assert response.status_code == 401
