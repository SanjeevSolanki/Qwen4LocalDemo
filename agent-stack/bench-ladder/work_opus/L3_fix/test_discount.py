from discount import apply_discount, cart_total, cheapest
def test_apply_discount():
    assert apply_discount(100, 20) == 80
    assert apply_discount(50, 0) == 50
    assert apply_discount(200, 50) == 100
def test_cart_total():
    assert cart_total([(10,2),(5,4)], 0) == 40
    assert cart_total([(10,2),(5,4)], 10) == 36
def test_cheapest():
    assert cheapest([(10,1),(3,2),(7,1)]) == 3
