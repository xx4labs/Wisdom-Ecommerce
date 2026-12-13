import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from .models import Order, OrderEvent, Product
from .services import CheckoutError, cancel_order, place_order


def sample_product():
    return Product.objects.create(name="Speaker", slug="speaker", category="Audio",
                                  price="24000.00", stock=1)


class StoreFlowTests(TestCase):
    def setUp(self):
        self.product = sample_product()

    def test_registration_checkout_replay_and_private_order(self):
        response = self.client.post(reverse("register"), {
            "username": "customer", "password1": "Meridian!9754", "password2": "Meridian!9754",
        })
        self.assertRedirects(response, reverse("catalogue"))
        self.assertContains(self.client.get(reverse("catalogue")), "Speaker")
        product = self.client.get(reverse("product", args=["speaker"]))
        self.assertTemplateUsed(product, "base.html")
        self.assertEqual(product.context["initial_page"]["data"]["stock"], 1)
        self.client.post(reverse("change_cart", args=[self.product.pk]), {"operation": "add"})
        cart = self.client.get(reverse("cart")).context["initial_page"]
        self.assertEqual(cart["data"]["lines"][0]["quantity"], 1)
        self.client.get(reverse("checkout"))
        token = self.client.session["checkout_quote"]["token"]
        payload = {"token": token, "address": "Demo address, Makurdi", "total": "1"}
        response = self.client.post(reverse("checkout"), payload)
        order = Order.objects.get()
        url = reverse("order", args=[order.reference])
        self.assertRedirects(response, url)
        self.assertRedirects(self.client.post(reverse("checkout"), payload), url)
        self.assertContains(self.client.get(reverse("orders")), "Awaiting payment")
        self.assertEqual(order.total, Decimal("24000.00"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 0)
        stranger = get_user_model().objects.create_user(username="stranger")
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

    def test_csrf_and_stock_release(self):
        strict_client = Client(enforce_csrf_checks=True)
        self.assertEqual(strict_client.post(reverse("change_cart", args=[self.product.pk]),
                                           {"operation": "add"}).status_code, 403)
        user = get_user_model().objects.create_user(username="customer")
        staff = get_user_model().objects.create_superuser(username="staff", password="Demo!239x")
        key = str(self.product.pk)
        order = place_order(user, uuid.uuid4(), "Demo", {key: 1}, {key: "24000.00"})
        self.client.force_login(staff)
        result = self.client.post(reverse("admin:store_order_changelist"), {
            "action": "cancel_selected", "_selected_action": [order.pk],
        })
        self.assertEqual(result.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertFalse(cancel_order(order.pk, staff))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 1)
        self.assertEqual(OrderEvent.objects.filter(order=order, action="cancelled").count(), 1)


class ConcurrentCheckoutTests(TransactionTestCase):
    def test_one_customer_can_reserve_last_unit(self):
        product = sample_product()
        users = [get_user_model().objects.create_user(username=name) for name in ("first", "second")]
        key = str(product.pk)
        barrier = threading.Barrier(2, timeout=5)

        def checkout(user):
            close_old_connections()
            try:
                barrier.wait()
                place_order(user, uuid.uuid4(), "Demo", {key: 1}, {key: "24000.00"})
                return True
            except CheckoutError:
                return False
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(checkout, users)), [False, True])
        product.refresh_from_db()
        self.assertEqual(product.stock, 0)
        self.assertEqual(Order.objects.count(), 1)
