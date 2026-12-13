import hashlib
import hmac
import json
from uuid import UUID

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import payments, paystack
from .presentation import order_data, storefront
from .models import Order, PaymentAttempt


class PaymentForm(forms.Form):
    email = forms.EmailField(label="Payment email", max_length=254, widget=forms.EmailInput(attrs={"autocomplete": "email"}))


def order_page(request, order, form=None, status=200):
    attempts = order.payments.all()
    latest = attempts.first()
    receipt = attempts.filter(status="paid").first()
    can_pay = order.status == Order.Status.PENDING and not attempts.filter(status="review").exists()
    return storefront(request, "order", order_data(order, latest, receipt, can_pay), form=form, status=status)


@login_required
@require_POST
def begin(request, reference):
    order = get_object_or_404(Order, reference=reference, customer=request.user)
    form = PaymentForm(request.POST)
    if not form.is_valid():
        return order_page(request, order, form, status=400)
    if not settings.PAYSTACK_SECRET_KEY:
        messages.error(request, "Test payments are unavailable until the store configures Paystack.")
    else:
        try:
            path = reverse("payment_return")
            callback = settings.STOREFRONT_ORIGIN + path if settings.STOREFRONT_ORIGIN else request.build_absolute_uri(path)
            url = payments.start(order.pk, form.cleaned_data["email"], callback)
        except payments.PaymentUnavailable as error:
            messages.error(request, str(error))
        except paystack.GatewayUnavailable:
            messages.error(request, "Paystack could not open checkout. Check payment status, then try again.")
        else:
            return redirect(url)
    return redirect("order", reference=order.reference)


@login_required
@require_GET
def payment_return(request):
    try:
        reference = UUID(request.GET.get("reference", ""))
    except ValueError:
        return HttpResponse(status=400)
    attempt = get_object_or_404(PaymentAttempt.objects.select_related("order"), reference=reference, order__customer=request.user)
    try:
        payments.confirm(attempt)
    except paystack.GatewayUnavailable:
        messages.info(request, "Confirmation is pending. You can check payment status again shortly.")
    return redirect("order", reference=attempt.order.reference)


@csrf_exempt
@require_POST
def webhook(request):
    secret = settings.PAYSTACK_SECRET_KEY
    if not secret:
        return HttpResponse(status=503)
    signature = hmac.digest(secret.encode(), request.body, hashlib.sha512).hex()
    if not hmac.compare_digest(signature.encode(), request.headers.get("X-Paystack-Signature", "").encode()):
        return HttpResponse(status=403)
    try:
        event = json.loads(request.body)
        if not isinstance(event, dict):
            return HttpResponse(status=400)
        if event.get("event") != "charge.success":
            return HttpResponse(status=200)
        reference = UUID(str(event["data"]["reference"]))
    except (ValueError, TypeError, KeyError):
        return HttpResponse(status=400)
    attempt = PaymentAttempt.objects.filter(reference=reference).first()
    if attempt:
        try:
            if not payments.confirm(attempt):
                return HttpResponse(status=503)
        except paystack.GatewayUnavailable:
            return HttpResponse(status=503)
    return HttpResponse(status=200)
