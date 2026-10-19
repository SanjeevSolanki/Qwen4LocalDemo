def apply_discount(price, pct):
    # returns the price AFTER applying a pct% discount
    return price - price * pct / 100.0

def cart_total(items, discount_pct=0):
    # items: list of (unit_price, qty). Apply discount to the subtotal.
    subtotal = sum(p * q for p, q in items)
    return apply_discount(subtotal, discount_pct)

def cheapest(items):
    # return the lowest unit_price in items
    lo = items[0][0]
    for p, q in items:
        if p < lo:
            lo = p
    return lo
