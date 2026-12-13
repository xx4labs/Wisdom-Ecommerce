"""Represent the same Django view as an HTML entry page or React navigation data."""
from django.contrib.messages import get_messages
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.cache import patch_cache_control, patch_vary_headers


def image_url(product):
    if product.image_key == "uploaded":
        return reverse("product_photo", args=[product.pk])
    return static(f"{product.image_key}.webp") if product.image_key else None


def product_data(product):
    return {
        "id": product.pk, "name": product.name, "slug": product.slug,
        "category": product.category, "description": product.description,
        "price": product.price, "stock": product.stock, "image": image_url(product),
    }


def order_summary(order):
    return {
        "reference": order.reference, "status": order.status,
        "statusLabel": order.get_status_display(), "total": order.total, "created": order.created,
    }


def order_data(order, latest, receipt, can_pay):
    return {
        **order_summary(order), "address": order.address, "canPay": can_pay,
        "latest": {"status": latest.status, "reference": latest.reference, "email": latest.email} if latest else None,
        "receipt": {"reference": receipt.reference, "date": receipt.updated} if receipt else None,
        "lines": [{"name": item.name, "quantity": item.quantity, "subtotal": item.subtotal,
                   "image": image_url(item.product)} for item in order.items.all()],
    }


def cart_data(lines, unavailable):
    return {
        "lines": [{"product": product_data(product), "quantity": quantity, "subtotal": subtotal}
                  for product, quantity, subtotal in lines],
        "unavailable": sorted(unavailable), "total": sum(line[2] for line in lines),
    }


def storefront(request, page, data, *, form=None, status=200):
    if form is not None:
        data["errors"] = {name: list(errors) for name, errors in form.errors.items()}
    notices = list(get_messages(request))
    payload = {
        "page": page, "data": data, "url": request.get_full_path(), "csrf": get_token(request),
        "user": {"name": request.user.get_username(), "email": request.user.email,
                 "staff": request.user.is_staff} if request.user.is_authenticated else None,
        "cartCount": sum(request.session.get("cart", {}).values()),
        "messages": [str(message) for message in notices],
    }
    if request.headers.get("Accept") == "application/json":
        response = JsonResponse(payload, status=status)
    else:
        response = render(request, "base.html", {"initial_page": payload}, status=status)
    patch_vary_headers(response, ["Accept", "Cookie"])
    patch_cache_control(response, private=True, no_store=True)
    return response
