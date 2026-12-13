import hmac
import json
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import paystack
from .models import Order, OrderEvent, PaymentAttempt
from .services import place_order
from .tests import sample_product


@override_settings(PAYSTACK_SECRET_KEY="sk_test_unit", SECURE_SSL_REDIRECT=False)
class PaymentFlowTests(TestCase):
    def setUp(self):
        self.customer = get_user_model().objects.create_user(username="shopper")
        self.client.force_login(self.customer)
        self.product = sample_product()
        key = str(self.product.pk)
        self.order = place_order(self.customer, uuid.uuid4(), "Demo", {key: 1}, {key: "24000.00"})
        self.pay_url = reverse("pay_order", args=[self.order.reference])
        self.detail = reverse("order", args=[self.order.reference])
        self.hosted = "https://checkout.paystack.com/unit"

    def begin(self):
        def response(path, payload):
            self.assertEqual(path, "initialize")
            self.assertEqual(payload["amount"], 2400000)
            self.assertEqual(payload["currency"], "NGN")
            self.assertEqual(payload["email"], "shopper@example.org")
            return {"reference": payload["reference"], "authorization_url": self.hosted}

        with patch.object(paystack, "request_data", side_effect=response):
            result = self.client.post(self.pay_url, {"email": "shopper@example.org", "amount": "1"})
        self.assertRedirects(result, self.hosted, fetch_redirect_response=False)
        return PaymentAttempt.objects.filter(order=self.order).first()

    def success(self, attempt, **updates):
        return {"reference": str(attempt.reference), "status": "success", "amount": 2400000,
                "currency": "NGN", "domain": "test", **updates}

    def webhook(self, attempt, *, signed=True):
        body = json.dumps({"event": "charge.success", "data": {"reference": str(attempt.reference)}}).encode()
        signature = hmac.digest(b"sk_test_unit", body, "sha512").hex() if signed else ""
        return Client(enforce_csrf_checks=True).post(reverse("paystack_webhook"), body,
                                                     content_type="application/json",
                                                     HTTP_X_PAYSTACK_SIGNATURE=signature)

    def test_signed_delivery_without_browser_and_duplicate_confirmation(self):
        attempt = self.begin()
        self.assertEqual(self.begin(), attempt)
        with patch.object(paystack, "verify", return_value=self.success(attempt)):
            self.assertEqual(self.webhook(attempt).status_code, 200)
            self.assertEqual(self.webhook(attempt).status_code, 200)
            self.client.get(reverse("payment_return"), {"reference": attempt.reference})
        receipt = self.client.get(self.detail).context["initial_page"]["data"]["receipt"]
        self.assertEqual(str(receipt["reference"]), str(attempt.reference))
        self.assertEqual(OrderEvent.objects.filter(action="payment_verified").count(), 1)
        self.assertEqual(self.order.payments.count(), 1)

    def test_invalid_signature_and_no_cross_customer_confirmation(self):
        attempt = self.begin()
        self.client.force_login(get_user_model().objects.create_user(username="other"))
        with patch.object(paystack, "verify") as verify:
            self.assertEqual(self.webhook(attempt, signed=False).status_code, 403)
            self.assertEqual(self.client.get(reverse("payment_return"), {"reference": attempt.reference}).status_code, 404)
            self.assertEqual(self.client.post(self.pay_url).status_code, 404)
            verify.assert_not_called()

    def test_wrong_amount_requires_review(self):
        attempt = self.begin()
        with patch.object(paystack, "verify", return_value=self.success(attempt, amount=1)):
            self.webhook(attempt)
        attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(attempt.status, "review")
        self.assertEqual(self.order.status, "pending")
        self.assertNotContains(self.client.get(self.detail), "Pay now")

    def test_wrong_currency_requires_review(self):
        attempt = self.begin()
        with patch.object(paystack, "verify", return_value=self.success(attempt, currency="USD")):
            self.assertEqual(self.webhook(attempt).status_code, 200)
        self.assertTrue(OrderEvent.objects.filter(payment=attempt, action="payment_mismatch").exists())
        self.assertFalse(Order.objects.filter(pk=self.order.pk, status="paid").exists())

    def test_verified_failure_allows_new_attempt_on_same_reservation(self):
        first = self.begin()
        with patch.object(paystack, "verify", return_value=self.success(first, status="failed")):
            self.client.get(reverse("payment_return"), {"reference": first.reference})
        second = self.begin()
        self.assertNotEqual(first.reference, second.reference)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 0)

    def test_failed_initialization_can_retry_without_losing_the_first_reference(self):
        with patch.object(paystack, "initialize", side_effect=paystack.GatewayUnavailable):
            self.assertRedirects(self.client.post(self.pay_url, {"email": "shopper@example.org"}), self.detail)
        first = self.order.payments.get()
        second = self.begin()
        self.assertEqual(first.status, "failed")
        self.assertNotEqual(first.reference, second.reference)
        self.assertEqual(self.order.payments.count(), 2)

    def test_expiry_releases_once_and_late_payment_gets_staff_review(self):
        attempt = self.begin()
        Order.objects.filter(pk=self.order.pk).update(created=timezone.now() - timedelta(hours=1))
        call_command("expire_reservations", verbosity=0)
        call_command("expire_reservations", verbosity=0)
        with patch.object(paystack, "verify", return_value=self.success(attempt)):
            self.webhook(attempt)
        self.order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 1)
        self.assertEqual(self.order.status, "cancelled")
        self.assertTrue(OrderEvent.objects.filter(payment=attempt, action="extra_or_late_payment").exists())

    def test_unavailable_verification_is_retryable_and_wrong_reference_never_pays(self):
        attempt = self.begin()
        with patch.object(paystack, "verify", side_effect=paystack.GatewayUnavailable):
            self.assertEqual(self.webhook(attempt).status_code, 503)
        with patch.object(paystack, "verify", return_value=self.success(attempt, reference=str(uuid.uuid4()))):
            self.assertEqual(self.webhook(attempt).status_code, 503)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "pending")
