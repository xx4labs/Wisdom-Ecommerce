from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path

from . import jwt_auth, payment_views, views

urlpatterns = [
    path("api/auth/csrf/", jwt_auth.csrf),
    path("api/auth/register/", jwt_auth.register),
    path("api/auth/login/", jwt_auth.sign_in),
    path("api/auth/refresh/", jwt_auth.refresh),
    path("api/auth/logout/", jwt_auth.sign_out),
    path("", views.catalogue, name="catalogue"),
    path("product-photos/<int:pk>/", views.product_photo, name="product_photo"),
    path("products/<slug:slug>/", views.product_detail, name="product"),
    path("register/", views.register, name="register"),
    path("login/", views.StoreLogin.as_view(), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("cart/", views.cart_detail, name="cart"),
    path("cart/<int:pk>/", views.change_cart, name="change_cart"),
    path("checkout/", views.checkout, name="checkout"),
    path("orders/", views.orders, name="orders"),
    path("orders/<uuid:reference>/", views.order_detail, name="order"),
    path("orders/<uuid:reference>/pay/", payment_views.begin, name="pay_order"),
    path("payments/return/", payment_views.payment_return, name="payment_return"),
    path("payments/webhook/", payment_views.webhook, name="paystack_webhook"),
    path("admin/", admin.site.urls),
]
