import django.db.models.deletion
from django.db import migrations, models


def move_products_to_items(apps, schema_editor):
    Order = apps.get_model("store", "Order")
    OrderItem = apps.get_model("store", "OrderItem")
    for order in Order.objects.select_related("product").iterator():
        OrderItem.objects.create(
            order=order,
            product=order.product,
            name=order.product.name,
            price=order.price,
            voucher_code=order.voucher_code,
            refund_amount=order.refund_amount,
            refunded_at=order.refunded_at,
            refunded_by_id=order.refunded_by_id,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("store", "0006_phone_login_and_sms"),
    ]

    operations = [
        migrations.CreateModel(
            name="OrderItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(help_text="Product name at purchase, e.g. 300 Permata", max_length=60)),
                ("price", models.PositiveIntegerField(help_text="IDR at purchase")),
                ("voucher_code", models.CharField(blank=True, max_length=40)),
                ("refund_amount", models.PositiveIntegerField(default=0, help_text="IDR returned for this item")),
                ("refunded_at", models.DateTimeField(blank=True, null=True)),
                (
                    "order",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="store.order"),
                ),
                (
                    "product",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, related_name="order_items", to="store.product"
                    ),
                ),
                (
                    "refunded_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="refunded_items",
                        to="store.profile",
                    ),
                ),
            ],
            options={"ordering": ["id"]},
        ),
        migrations.RunPython(move_products_to_items, migrations.RunPython.noop),
        migrations.RemoveField(model_name="order", name="product"),
        migrations.RemoveField(model_name="order", name="voucher_code"),
        migrations.AlterField(
            model_name="order",
            name="price",
            field=models.PositiveIntegerField(help_text="IDR, total of the items at purchase"),
        ),
        migrations.AlterField(
            model_name="order",
            name="refund_amount",
            field=models.PositiveIntegerField(default=0, help_text="IDR returned to the store balance, all items"),
        ),
    ]
