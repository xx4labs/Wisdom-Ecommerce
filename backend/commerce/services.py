from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F

from .models import Order, OrderEvent, OrderItem, Product


class CheckoutError(ValueError):
    pass


@transaction.atomic
def place_order(customer, token, address, cart, quoted_prices):
    get_user_model().objects.select_for_update().get(pk=customer.pk)
    previous = Order.objects.filter(customer=customer, checkout_token=token).first()
    if previous:
        return previous
    products = list(Product.objects.select_for_update().filter(pk__in=cart, active=True).order_by("pk"))
    if not products or len(products) != len(cart):
        raise CheckoutError("Your cart contains an unavailable product. Please review it.")
    total = 0
    for product in products:
        quantity = cart[str(product.pk)]
        if not 1 <= quantity <= min(99, product.stock):
            raise CheckoutError(f"Only {product.stock} units of {product.name} are available.")
        if str(product.price) != quoted_prices.get(str(product.pk)):
            raise CheckoutError("A price changed. Please review the updated total.")
        total += product.price * quantity

    order = Order.objects.create(customer=customer, checkout_token=token, address=address, total=total)
    for product in products:
        quantity = cart[str(product.pk)]
        OrderItem.objects.create(order=order, product=product, name=product.name,
                                 quantity=quantity, unit_price=product.price)
        Product.objects.filter(pk=product.pk).update(stock=F("stock") - quantity)
    OrderEvent.objects.create(order=order, actor=customer, action="created")
    return order


@transaction.atomic
def cancel_order(order_id, actor, *, expired_before=None):
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status != Order.Status.PENDING:
        return False
    if expired_before is not None and order.created > expired_before:
        return False
    for item in order.items.order_by("product_id"):
        Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status"])
    OrderEvent.objects.create(order=order, actor=actor, action="expired" if expired_before else "cancelled")
    return True
