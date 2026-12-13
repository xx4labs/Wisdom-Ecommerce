from django.test import Client, TestCase

from .jwt_auth import COOKIE
from .tests import sample_product


class StorefrontTokenTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.get("/api/auth/csrf/")
        self.account = {"username": "shopper", "password1": "Field-Market-593!", "password2": "Field-Market-593!"}

    def post(self, path, data=None, **headers):
        return self.client.post(path, data or {}, HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value, **headers)

    def test_cart_checkout_and_private_orders(self):
        product = sample_product()
        self.post(f"/cart/{product.pk}/", {"operation": "add"})
        token = self.post("/api/auth/register/", self.account).json()["access"]
        headers = {"HTTP_ACCEPT": "application/json", "HTTP_AUTHORIZATION": "Bearer " + token}
        self.assertEqual(self.client.get("/orders/", HTTP_ACCEPT="application/json").status_code, 401)
        quote = self.client.get("/checkout/", **headers).json()["data"]
        self.assertEqual(quote["lines"][0]["quantity"], 1)
        order = self.post("/checkout/", {"token": quote["token"], "address": "Demo address"}, **headers).url
        bearer_client = Client()
        self.assertEqual(bearer_client.get(order, **headers).json()["user"]["name"], "shopper")
        other = self.post("/api/auth/register/", {**self.account, "username": "other"}).json()["access"]
        self.assertEqual(bearer_client.get(order, HTTP_AUTHORIZATION="Bearer " + other).status_code, 404)

    def test_cookie_rotation_csrf_and_sign_in(self):
        self.assertEqual(self.client.post("/api/auth/register/", self.account).status_code, 403)
        initial = self.post("/api/auth/register/", self.account)
        original = initial.cookies[COOKIE].value
        self.assertTrue(initial.cookies[COOKIE]["httponly"])
        self.assertNotIn("refresh", initial.json())
        self.assertEqual(self.post("/api/auth/register/", self.account).status_code, 400)
        rotated = self.post("/api/auth/refresh/")
        self.assertEqual(rotated.status_code, 200)
        new = rotated.cookies[COOKIE].value
        self.assertNotEqual(original, new)
        self.client.cookies[COOKIE] = original
        self.assertEqual(self.post("/api/auth/refresh/").status_code, 401)
        self.client.cookies[COOKIE] = new
        self.assertEqual(self.post("/api/auth/logout/").status_code, 200)
        self.client.cookies[COOKIE] = new
        self.assertEqual(self.post("/api/auth/refresh/").status_code, 401)
        credentials = {"username": "shopper", "password": self.account["password1"]}
        self.assertEqual(self.post("/api/auth/login/", {**credentials, "password": "incorrect"}).status_code, 400)
        self.assertIn("access", self.post("/api/auth/login/", credentials).json())
