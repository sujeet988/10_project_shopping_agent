def test_search_applies_price_and_organic_filters(catalog):
    products = catalog.search_products("honey", max_price=15, is_organic=True)
    assert products
    assert all(p["price"] <= 15 and p["is_organic"] for p in products)


def test_rating_is_the_average_of_reviews(catalog):
    assert catalog.get_ratings([1]) == [{"product_id": 1, "average_rating": 4.62, "review_count": 4}]


def test_rating_of_unknown_product_is_empty(catalog):
    assert catalog.get_ratings([999])[0]["review_count"] == 0


def test_order_is_saved_with_current_price(catalog):
    order = catalog.place_order(1)
    assert order == {"order_id": 1, "name": "Organic Raw Honey", "price": 14.99}


def test_order_for_unknown_product_returns_none(catalog):
    assert catalog.place_order(999) is None
