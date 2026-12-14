from django.conf import settings
from django.db import models


class Role(models.TextChoices):
    PLAYER = "player", "Player"
    OPS = "ops", "Ops"
    FINANCE = "finance", "Finance"


class Profile(models.Model):
    """Store profile attached to a Django user. balance is the store wallet, in rupiah."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PLAYER)
    phone = models.CharField(max_length=20, blank=True, help_text="Dummy number only")
    balance = models.IntegerField(default=0, help_text="Store wallet balance, IDR")
    is_synthetic = models.BooleanField(
        default=False, help_text="Account used by the synthetic transaction check; left out of reports"
    )

    class Meta:
        ordering = ["user__username"]

    def __str__(self):
        return f"{self.user.username} ({self.role})"

    @property
    def masked_phone(self):
        return f"{self.phone[:4]}****{self.phone[-3:]}" if len(self.phone) >= 8 else self.phone


class Partner(models.Model):
    """A source: the partner or aggregator that delivers the voucher codes."""

    code = models.SlugField(max_length=30, unique=True)
    name = models.CharField(max_length=60)
    simulate_outage = models.BooleanField(default=False, help_text="Demo only: deliveries from this partner fail")

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.name


class Game(models.Model):
    code = models.SlugField(max_length=30, unique=True)
    name = models.CharField(max_length=60)
    currency_name = models.CharField(max_length=30, help_text="In-game currency, e.g. Permata")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    """A top-up package, e.g. 300 Permata for Rp 70.000."""

    code = models.SlugField(max_length=30, unique=True)
    game = models.ForeignKey(Game, on_delete=models.PROTECT, related_name="products")
    partner = models.ForeignKey(Partner, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=60)
    price = models.PositiveIntegerField(help_text="IDR")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["game__name", "price"]

    def __str__(self):
        return f"{self.game.name} {self.name}"


class PaymentMethod(models.Model):
    """A payment type: pulsa (airtime), e-wallet, virtual account, or the store balance."""

    code = models.SlugField(max_length=30, unique=True)
    name = models.CharField(max_length=60)
    max_amount = models.PositiveIntegerField(null=True, blank=True, help_text="Maximum per transaction, IDR")
    is_active = models.BooleanField(default=True)
    simulate_outage = models.BooleanField(default=False, help_text="Demo only: payments with this method time out")

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.name


class Channel(models.TextChoices):
    """A route: where the player buys."""

    APP = "app", "Aplikasi"
    WEB = "web", "Web"
    USSD = "ussd", "USSD"
    OUTLET = "outlet", "Outlet"


# Which payment types each route sells. Anything else is "n/a" in the synthetic check.
CHANNEL_PAYMENT_METHODS = {
    Channel.APP: ["pulsa", "ewallet", "va", "balance"],
    Channel.WEB: ["pulsa", "ewallet", "va", "balance"],
    Channel.USSD: ["pulsa"],
    Channel.OUTLET: ["pulsa", "ewallet"],
}


class Promo(models.Model):
    """A cashback promo code. The cashback goes to the store balance after a delivered top-up."""

    code = models.CharField(max_length=30, unique=True, help_text="Upper case, e.g. HEMAT10")
    name = models.CharField(max_length=80)
    cashback_percent = models.PositiveSmallIntegerField()
    max_cashback = models.PositiveIntegerField(help_text="IDR")
    min_purchase = models.PositiveIntegerField(default=0, help_text="IDR")
    quota = models.PositiveIntegerField(help_text="Total claims allowed for all players")
    max_claims_per_player = models.PositiveIntegerField(default=1)
    valid_from = models.DateField()
    valid_until = models.DateField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.code


class OrderStatus(models.TextChoices):
    DELIVERED = "delivered", "Berhasil"
    FAILED = "failed", "Gagal"
    REFUNDED = "refunded", "Di-refund"


class Order(models.Model):
    """One top-up. Payment and delivery happen at once: the order is delivered or failed."""

    player = models.ForeignKey(Profile, on_delete=models.PROTECT, related_name="orders")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="orders")
    channel = models.CharField(max_length=20, choices=Channel.choices)
    payment_method = models.ForeignKey(PaymentMethod, on_delete=models.PROTECT, related_name="orders")
    price = models.PositiveIntegerField(help_text="IDR, copied from the product at purchase")
    status = models.CharField(max_length=20, choices=OrderStatus.choices)
    failure_reason = models.CharField(max_length=40, blank=True)
    voucher_code = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    promo = models.ForeignKey(Promo, null=True, blank=True, on_delete=models.PROTECT, related_name="orders")
    cashback = models.PositiveIntegerField(default=0, help_text="IDR credited to the store balance")
    refund_amount = models.PositiveIntegerField(default=0, help_text="IDR returned to the store balance")
    refund_reason = models.CharField(max_length=200, blank=True)
    refunded_by = models.ForeignKey(
        Profile, null=True, blank=True, on_delete=models.PROTECT, related_name="refunded_orders"
    )
    refunded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Order #{self.pk} {self.product.code} {self.status}"


class PromoClaim(models.Model):
    """A promo used on a delivered order."""

    promo = models.ForeignKey(Promo, on_delete=models.PROTECT, related_name="claims")
    player = models.ForeignKey(Profile, on_delete=models.PROTECT, related_name="promo_claims")
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="promo_claim")
    cashback = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class SyntheticRun(models.Model):
    """One run of the synthetic transaction check across partner × route × payment type."""

    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    target = models.CharField(max_length=200, help_text="'in-process' or the base URL that was checked")
    checked = models.PositiveIntegerField(default=0)
    failed = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-started_at", "-id"]

    @property
    def ok(self):
        return self.failed == 0


class SyntheticOutcome(models.TextChoices):
    OK = "ok", "OK"
    FAILED = "failed", "Gagal"
    NOT_SOLD = "na", "n/a"


class SyntheticResult(models.Model):
    run = models.ForeignKey(SyntheticRun, on_delete=models.CASCADE, related_name="results")
    partner = models.ForeignKey(Partner, on_delete=models.CASCADE)
    channel = models.CharField(max_length=20, choices=Channel.choices)
    payment_method = models.ForeignKey(PaymentMethod, on_delete=models.CASCADE)
    outcome = models.CharField(max_length=10, choices=SyntheticOutcome.choices)
    detail = models.CharField(max_length=200, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["payment_method__code", "partner__code", "channel"]


class Alert(models.Model):
    """An open problem found by the synthetic check. One open alert at a time; it closes when a run passes."""

    source = models.CharField(max_length=40, default="synthetic_check")
    severity = models.CharField(max_length=20, default="critical")
    title = models.CharField(max_length=200)
    detail = models.TextField(blank=True)
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField()
    times_seen = models.PositiveIntegerField(default=1)
    resolved_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(Profile, null=True, blank=True, on_delete=models.SET_NULL)
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-first_seen_at", "-id"]

    @property
    def is_open(self):
        return self.resolved_at is None


class SmsMessage(models.Model):
    """The stub SMS gateway: messages are stored and shown at /sms (demo mode) instead of being sent."""

    phone = models.CharField(max_length=20, db_index=True)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"SMS to {self.phone}"


class Otp(models.Model):
    """A one-time login code sent by SMS. Valid for a few minutes; deleted once used."""

    phone = models.CharField(max_length=20, db_index=True)
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)


class LoginAttempt(models.Model):
    """One row per OTP request or check, for the per-phone rate limit."""

    phone = models.CharField(max_length=20, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
