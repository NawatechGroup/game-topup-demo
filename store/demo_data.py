"""Dummy data for the demo and the tests. Made-up games, partners, people and numbers."""

DEMO_PASSWORD = "demo-pass-123"

PARTNERS = [
    # code, name
    ("mitra-a", "Mitra A"),
    ("mitra-b", "Mitra B"),
    ("mitra-c", "Mitra C"),
]

GAMES = [
    # code, name, in-game currency
    ("nusantara-quest", "Nusantara Quest", "Permata"),
    ("kart-kilat", "Kart Kilat", "Koin"),
    ("arena-mistik", "Arena Mistik", "Kristal"),
]

PRODUCTS = [
    # code, game, partner, name, price (IDR)
    ("nq-60", "nusantara-quest", "mitra-a", "60 Permata", 15_000),
    ("nq-300", "nusantara-quest", "mitra-a", "300 Permata", 70_000),
    ("nq-1500", "nusantara-quest", "mitra-a", "1500 Permata", 330_000),
    ("kk-100", "kart-kilat", "mitra-b", "100 Koin", 10_000),
    ("kk-550", "kart-kilat", "mitra-b", "550 Koin", 50_000),
    ("kk-1000", "kart-kilat", "mitra-b", "1000 Koin", 90_000),
    ("am-50", "arena-mistik", "mitra-c", "50 Kristal", 12_000),
    ("am-500", "arena-mistik", "mitra-c", "500 Kristal", 110_000),
]

PAYMENT_METHODS = [
    # code, name, max per transaction (IDR)
    ("pulsa", "Pulsa", 250_000),
    ("ewallet", "E-wallet", None),
    ("va", "Virtual account", None),
    ("balance", "Saldo toko", None),
]

PROMOS = [
    # code, name, cashback %, max cashback, min purchase, quota, max claims per player, valid from/until (days from today)
    ("HEMAT10", "Cashback 10% untuk semua game", 10, 10_000, 50_000, 1_000, 1, -7, 30),
    ("KILAT20", "Cashback 20% Kart Kilat, kuota terbatas", 20, 5_000, 10_000, 3, 1, -1, 14),
    ("LAMA50", "Promo yang sudah berakhir", 50, 20_000, 0, 100, 1, -30, -1),
]

USERS = [
    # username, first name, role, dummy phone, balance, active, synthetic
    ("andi", "Andi", "player", "081200000001", 50_000, True, False),
    ("eka", "Eka", "player", "081200000002", 0, True, False),
    ("budi", "Budi", "ops", "081200000003", 0, True, False),
    ("citra", "Citra", "finance", "081200000004", 0, True, False),
    # Locked account: shows how the QA agent reports an environment issue.
    ("dewi", "Dewi", "player", "081200000005", 0, False, False),
    # Used by the synthetic transaction check.
    ("probe", "Synthetic probe", "player", "081200000099", 10_000_000, True, True),
]


def load(stdout=None):
    """Create or reset the demo data. Safe to run again; it resets balances and outage switches."""
    from django.contrib.auth import get_user_model

    import datetime

    from django.utils import timezone

    from .models import Game, PaymentMethod, Partner, Product, Profile, Promo

    partners = {}
    for code, name in PARTNERS:
        partners[code], _ = Partner.objects.update_or_create(
            code=code, defaults={"name": name, "simulate_outage": False}
        )
    games = {}
    for code, name, currency in GAMES:
        games[code], _ = Game.objects.update_or_create(code=code, defaults={"name": name, "currency_name": currency})
    for code, game, partner, name, price in PRODUCTS:
        Product.objects.update_or_create(
            code=code,
            defaults={"game": games[game], "partner": partners[partner], "name": name, "price": price, "is_active": True},
        )
    for code, name, max_amount in PAYMENT_METHODS:
        PaymentMethod.objects.update_or_create(
            code=code,
            defaults={"name": name, "max_amount": max_amount, "is_active": True, "simulate_outage": False},
        )

    today = timezone.localdate()
    for code, name, percent, max_cashback, min_purchase, quota, per_player, start, end in PROMOS:
        Promo.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "cashback_percent": percent,
                "max_cashback": max_cashback,
                "min_purchase": min_purchase,
                "quota": quota,
                "max_claims_per_player": per_player,
                "valid_from": today + datetime.timedelta(days=start),
                "valid_until": today + datetime.timedelta(days=end),
                "is_active": True,
            },
        )

    User = get_user_model()
    for username, first_name, role, phone, balance, active, synthetic in USERS:
        user, _ = User.objects.get_or_create(username=username)
        user.first_name = first_name
        user.email = f"{username}@example.com"
        user.is_active = active
        user.set_password(DEMO_PASSWORD)
        user.save()
        Profile.objects.update_or_create(
            user=user, defaults={"role": role, "phone": phone, "balance": balance, "is_synthetic": synthetic}
        )

    if stdout is not None:
        stdout.write(
            f"Loaded {len(GAMES)} games, {len(PRODUCTS)} products, {len(PARTNERS)} partners, "
            f"{len(PAYMENT_METHODS)} payment types, {len(PROMOS)} promos and {len(USERS)} users (password: {DEMO_PASSWORD})."
        )
