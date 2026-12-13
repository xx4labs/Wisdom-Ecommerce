import uuid

from django import forms
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import get_object_or_404, redirect
from django.http import HttpResponse
from django.views.decorators.http import require_POST
from django.utils.http import url_has_allowed_host_and_scheme

from .models import Order, Product, ProductPhoto
from .payment_views import order_page
from .presentation import cart_data, order_summary, product_data, storefront
from .services import CheckoutError, place_order


class CheckoutForm(forms.Form):
    address = forms.CharField(label="Delivery address", max_length=300, widget=forms.Textarea(attrs={"rows": 3}))
    token = forms.UUIDField(widget=forms.HiddenInput)


def catalogue(request):
    products = Product.objects.filter(active=True)
    categories = sorted(set(products.values_list("category", flat=True)))
    query = request.GET.get("q", "").strip()[:100]
    category = request.GET.get("category", "")
    if category in categories:
        products = products.filter(category=category)
    if query:
        products = products.filter(name__icontains=query)
    return storefront(request, "catalogue", {"products": [product_data(p) for p in products], "categories": categories,
                     "query": query, "category": category})


def product_photo(request, pk):
    photos = ProductPhoto.objects.all()
    if not request.user.has_perm("store.view_product"):
        photos = photos.filter(product__active=True)
    photo = get_object_or_404(photos, pk=pk)
    return HttpResponse(bytes(photo.content), content_type="image/webp", headers={"Cache-Control": "private, no-store"})


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, active=True)
    return storefront(request, "product", product_data(product))


class StoreLogin(LoginView):
    def render_to_response(self, context, **kwargs):
        return storefront(self.request, "login", {"next": self.get_redirect_url(), "username": self.request.POST.get("username", "")},
                          form=context["form"])


def register(request):
    target = request.GET.get("next", "")
    if not url_has_allowed_host_and_scheme(target, {request.get_host()}, require_https=request.is_secure()):
        target = ""
    if request.user.is_authenticated:
        return redirect(target or "catalogue")
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect(target or "catalogue")
    return storefront(request, "register", {"next": target, "username": request.POST.get("username", "")}, form=form)


def cart_lines(cart):
    return [
        (product, cart[str(product.pk)], product.price * cart[str(product.pk)])
        for product in Product.objects.filter(pk__in=cart, active=True)
    ]


def cart_detail(request):
    cart = request.session.get("cart", {})
    lines = cart_lines(cart)
    available = {str(line[0].pk) for line in lines}
    return storefront(request, "cart", cart_data(lines, cart.keys() - available))


@require_POST
def change_cart(request, pk):
    cart = request.session.get("cart", {})
    key = str(pk)
    operation = request.POST.get("operation")
    if operation == "remove":
        cart.pop(key, None)
    else:
        product = get_object_or_404(Product, pk=pk, active=True)
        if operation == "add":
            quantity = cart.get(key, 0) + 1
            if quantity > min(product.stock, 99):
                messages.error(request, "That quantity is unavailable.")
                return redirect("cart")
            cart[key] = quantity
        elif operation == "subtract" and key in cart:
            cart[key] -= 1
            if not cart[key]:
                del cart[key]
    request.session["cart"] = cart
    request.session.pop("checkout_quote", None)
    return redirect("cart")


@login_required
def checkout(request):
    cart = request.session.get("cart", {})
    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            token = form.cleaned_data["token"]
            previous = Order.objects.filter(customer=request.user, checkout_token=token).first()
            if previous:
                return redirect("order", reference=previous.reference)
            quote = request.session.get("checkout_quote", {})
            if quote.get("token") != str(token) or quote.get("cart") != cart:
                messages.error(request, "Your checkout changed. Please review it again.")
            else:
                try:
                    order = place_order(request.user, token, form.cleaned_data["address"], cart, quote["prices"])
                except CheckoutError as error:
                    messages.error(request, str(error))
                else:
                    request.session.pop("cart", None)
                    request.session.pop("checkout_quote", None)
                    return redirect("order", reference=order.reference)
            return redirect("checkout")
    else:
        lines = cart_lines(cart)
        if not lines or len(lines) != len(cart):
            messages.error(request, "Please review your cart before checking out.")
            return redirect("cart")
        prices = {str(product.pk): str(product.price) for product, _, _ in lines}
        quote = request.session.get("checkout_quote")
        if not quote or quote["cart"] != cart or quote["prices"] != prices:
            quote = {"token": str(uuid.uuid4()), "cart": cart, "prices": prices}
            request.session["checkout_quote"] = quote
        form = CheckoutForm(initial={"token": quote["token"]})
    lines = cart_lines(cart)
    return storefront(request, "checkout", {**cart_data(lines, []), "token": str(form["token"].value() or ""),
                                   "address": form["address"].value() or ""}, form=form)


@login_required
def orders(request):
    rows = Order.objects.filter(customer=request.user)
    return storefront(request, "orders", {"orders": [order_summary(o) for o in rows]})


@login_required
def order_detail(request, reference):
    order = get_object_or_404(Order.objects.prefetch_related("items__product"), reference=reference, customer=request.user)
    return order_page(request, order)
