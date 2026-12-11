"""Read-only catalog: games, products, payment types and routes."""

from .models import CHANNEL_PAYMENT_METHODS, Channel, Game, PaymentMethod


def catalog():
    games = Game.objects.prefetch_related("products").all()
    methods = PaymentMethod.objects.filter(is_active=True)
    active_codes = {m.code for m in methods}
    return {
        "games": [
            {
                "code": g.code,
                "name": g.name,
                "currency": g.currency_name,
                "products": [
                    {"code": p.code, "name": p.name, "price": p.price}
                    for p in g.products.all()
                    if p.is_active
                ],
            }
            for g in games
        ],
        "payment_methods": [{"code": m.code, "name": m.name, "max_amount": m.max_amount} for m in methods],
        "channels": [
            {
                "code": c.value,
                "name": c.label,
                "payment_methods": [code for code in CHANNEL_PAYMENT_METHODS[c] if code in active_codes],
            }
            for c in Channel
        ],
    }
