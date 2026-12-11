from django import template

register = template.Library()


@register.filter
def rp(value):
    """15000 -> 'Rp 15.000'."""
    try:
        return "Rp " + f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return value
