from decimal import Decimal

from django import template

register = template.Library()


@register.filter
def inr(value):
    """Format with Indian digit grouping: 1234567.5 -> ₹12,34,567.50"""
    amount = Decimal(value).quantize(Decimal("0.01"))
    sign = "-" if amount < 0 else ""
    whole, paise = f"{abs(amount):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"{sign}₹{','.join(groups + [tail])}.{paise}"
