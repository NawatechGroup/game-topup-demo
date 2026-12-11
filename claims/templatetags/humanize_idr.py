from django import template

register = template.Library()


@register.filter
def idr(value):
    """150000 -> 'IDR 150,000'."""
    try:
        return f"IDR {int(value):,}"
    except (TypeError, ValueError):
        return value
