from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .tests import sample_product


class StorefrontRepresentationTests(TestCase):
    def setUp(self):
        self.product = sample_product()
        self.customer = get_user_model().objects.create_user(username="shopper")

    def test_navigation_and_csrf_protected_cart(self):
        client = Client(enforce_csrf_checks=True, headers={"accept": "application/json"})
        response = client.get(reverse("catalogue"))
        page = response.json()
        self.assertEqual(page["data"]["products"][0]["price"], "24000.00")
        self.assertIn("Accept", response["Vary"])
        self.assertIn("no-store", response["Cache-Control"])
        change = reverse("change_cart", args=[self.product.pk])
        self.assertEqual(client.post(change, {"operation": "add"}).status_code, 403)
        result = client.post(change, {"operation": "add"}, HTTP_X_CSRFTOKEN=page["csrf"], follow=True)
        self.assertEqual(result.json()["cartCount"], 1)
        self.assertEqual(result.json()["data"]["total"], "24000.00")

    def test_account_next_returns_to_checkout_and_keeps_cart(self):
        client = Client(headers={"accept": "application/json"})
        client.post(reverse("change_cart", args=[self.product.pk]), {"operation": "add"})
        signin = client.get(reverse("checkout"), follow=True).json()
        self.assertEqual(signin["page"], "login")
        self.assertEqual(signin["data"]["next"], "/checkout/")
        checkout = client.post("/register/?next=/checkout/", {
            "username": "firstbuyer", "password1": "Meridian!9754", "password2": "Meridian!9754",
        }, follow=True).json()
        self.assertEqual(checkout["page"], "checkout")
        self.assertEqual(checkout["cartCount"], 1)
        order = client.post("/checkout/", {"address": "Example", "token": checkout["data"]["token"]}, follow=True).json()
        self.assertEqual(order["data"]["total"], "24000.00")
        self.assertIsNone(order["data"]["receipt"])
        self.assertEqual(order["cartCount"], 0)
        client.force_login(self.customer)
        self.assertEqual(client.get(order["url"]).status_code, 404)

    def test_direct_urls_have_safe_bootstrap_and_form_errors(self):
        self.product.name = "</script><strong>Example</strong>"
        self.product.save(update_fields=["name"])
        html = self.client.get(reverse("product", args=[self.product.slug])).content.decode()
        self.assertIn('id="store-page"', html)
        self.assertNotIn(self.product.name, html)
        response = self.client.post(reverse("login"), {"username": "unknown", "password": "invalid"},
                                    HTTP_ACCEPT="application/json")
        self.assertIn("__all__", response.json()["data"]["errors"])
