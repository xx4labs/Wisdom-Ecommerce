from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import paystack
from .models import Order, OrderEvent, PaymentAttempt
from .services import cancel_order


class PaymentUnavailable(ValueError):
    pass


def start(order_id, email, callback):
    cutoff = timezone.now() - settings.PAYMENT_RESERVATION_TTL
    if cancel_order(order_id, None, expired_before=cutoff):
        raise PaymentUnavailable("This reservation expired. Please place a new order.")
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.status != Order.Status.PENDING or order.payments.filter(status="review").exists():
            raise PaymentUnavailable("This order cannot accept another payment.")
        attempt, created = order.payments.get_or_create(status=PaymentAttempt.Status.PENDING, defaults={
            "email": email, "amount_kobo": int(order.total * 100),
        })
        if created:
            OrderEvent.objects.create(order=order, payment=attempt, actor=order.customer, action="payment_started")
        if attempt.checkout_url:
            return attempt.checkout_url
    # Persist our reference before calling Paystack. Retrying an uncertain
    # initialization always uses the same reference, including after a timeout.
    try:
        url = paystack.initialize(attempt, callback)
    except paystack.GatewayUnavailable:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order_id)
            attempt.refresh_from_db()
            if attempt.status == PaymentAttempt.Status.PENDING and not attempt.checkout_url:
                # An unissued hosted URL cannot be used through this storefront.
                # Keep its reference for any later provider notification.
                attempt.status = PaymentAttempt.Status.FAILED
                attempt.save(update_fields=["status", "updated"])
                OrderEvent.objects.create(order=order, payment=attempt, action="initialization_failed")
        raise
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        attempt.refresh_from_db()
        if order.status != Order.Status.PENDING or attempt.status != PaymentAttempt.Status.PENDING:
            raise PaymentUnavailable("The order changed. Check its payment status.")
        attempt.checkout_url = url
        attempt.save(update_fields=["checkout_url", "updated"])
    return url


def confirm(attempt):
    """Return True once a successful charge has been paid or flagged for staff."""
    terminal = (PaymentAttempt.Status.PAID, PaymentAttempt.Status.REVIEW)
    if attempt.status in terminal:
        return True
    data = paystack.verify(attempt)
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=attempt.order_id)
        attempt.refresh_from_db()
        if attempt.status in terminal:
            return True
        if data.get("reference") != str(attempt.reference) or data.get("domain") != "test":
            raise paystack.GatewayUnavailable
        status = data.get("status")
        if status in ("failed", "abandoned"):
            new_status, event = PaymentAttempt.Status.FAILED, "payment_failed"
        elif status == "success":
            if type(data.get("amount")) is not int or data["amount"] != attempt.amount_kobo or data.get("currency") != attempt.currency:
                new_status, event = PaymentAttempt.Status.REVIEW, "payment_mismatch"
            elif order.status != Order.Status.PENDING or order.payments.filter(status="review").exists():
                new_status, event = PaymentAttempt.Status.REVIEW, "extra_or_late_payment"
            else:
                new_status, event = PaymentAttempt.Status.PAID, "payment_verified"
                order.status = Order.Status.PAID
                order.save(update_fields=["status"])
        else:
            return False
        if attempt.status != new_status:
            attempt.status = new_status
            attempt.save(update_fields=["status", "updated"])
            OrderEvent.objects.create(order=order, payment=attempt, action=event)
        return new_status in terminal
