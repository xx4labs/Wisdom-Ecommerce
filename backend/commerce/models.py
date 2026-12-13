import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class RefreshSession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()


class Product(models.Model):
    name = models.CharField(max_length=140)
    slug = models.SlugField(unique=True)
    category = models.CharField(max_length=40)
    description = models.TextField()
    price = models.DecimalField(max_digits=12, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    image_key = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.CheckConstraint(condition=Q(price__gt=0), name="product_price_positive")]

    def __str__(self):
        return self.name


class ProductPhoto(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, primary_key=True)
    content = models.BinaryField()


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting payment"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    checkout_token = models.UUIDField(editable=False)
    address = models.CharField(max_length=300)
    total = models.DecimalField(max_digits=16, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status, default=Status.PENDING)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
        constraints = [models.UniqueConstraint(fields=["customer", "checkout_token"], name="one_order_per_checkout")]

    def __str__(self):
        return str(self.reference)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    name = models.CharField(max_length=140)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

    @property
    def subtotal(self):
        return self.quantity * self.unit_price

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(quantity__gt=0), name="order_item_quantity_positive")]


class OrderEvent(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True)
    payment = models.ForeignKey("PaymentAttempt", on_delete=models.PROTECT, null=True)
    action = models.CharField(max_length=25)
    created = models.DateTimeField(auto_now_add=True)


class PaymentAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Confirming payment"
        FAILED = "failed", "Unsuccessful"
        PAID = "paid", "Payment received"
        REVIEW = "review", "Staff review required"

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    email = models.EmailField()
    amount_kobo = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="NGN")
    status = models.CharField(max_length=12, choices=Status, default=Status.PENDING)
    checkout_url = models.URLField(blank=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["order"], condition=Q(status="pending"), name="one_open_payment"),
            models.UniqueConstraint(fields=["order"], condition=Q(status="paid"), name="one_paid_attempt"),
        ]

    def __str__(self):
        return str(self.reference)
