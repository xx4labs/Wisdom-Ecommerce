from io import BytesIO

from django import forms
from django.contrib import admin
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import Order, OrderEvent, OrderItem, PaymentAttempt, Product, ProductPhoto
from .presentation import image_url
from .services import cancel_order

class ProductPhotoInput(forms.FileInput):
    template_name = "commerce/widgets/product_photo.html"

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["current_photo"] = getattr(self, "current_photo", None)
        return context


class ProductForm(forms.ModelForm):
    photo = forms.FileField(required=False, label="Upload photo",
                            widget=ProductPhotoInput(attrs={"accept": "image/jpeg,image/png,image/webp",
                                                            "aria-describedby": "photo-requirements"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and "photo" in self.fields:
            self.fields["photo"].widget.current_photo = image_url(self.instance)

    class Meta:
        model = Product
        fields = ("name", "slug", "category", "description", "price", "stock", "active")
        labels = {"price": "Price (₦)", "stock": "Units in stock", "active": "Published"}
        help_texts = {"active": "Published products appear in the storefront.",
                      "slug": "Used in the product’s web address."}

    def clean_photo(self):
        upload = self.cleaned_data["photo"]
        if not upload:
            return None
        if upload.size > 4 * 1024 * 1024:
            raise forms.ValidationError("Choose a photo smaller than 4 MB.")
        try:
            with Image.open(upload, formats=("JPEG", "PNG", "WEBP")) as image:
                if image.width * image.height > 16_000_000:
                    raise forms.ValidationError("Choose a photo under 16 megapixels.")
                image = ImageOps.exif_transpose(image)
                image.thumbnail((1280, 1280))
                output = BytesIO()
                image.save(output, "WEBP", quality=85, exif=b"", icc_profile=None)
                return output.getvalue()
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
            raise forms.ValidationError("Choose a readable JPEG, PNG or WebP photo.") from error


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductForm
    list_display = ("name", "category", "catalogue_price", "stock", "published")
    fieldsets = (
        ("Product photo", {"fields": ("photo",)}),
        ("Product details", {"fields": (("name", "category"), "description", "slug")}),
        ("Price and inventory", {"fields": (("price", "stock"), "active")}),
    )
    list_filter = ("active", "category")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}

    class Media:
        js = ("staff/photo.js",)

    @admin.display(description="Price (₦)", ordering="price")
    def catalogue_price(self, product):
        return f"{product.price:,.2f}"

    @admin.display(boolean=True, ordering="active")
    def published(self, product):
        return product.active

    def save_model(self, request, obj, form, change):
        photo = form.cleaned_data.get("photo")
        changed = set(form.changed_data) - {"photo"}
        if photo:
            obj.image_key = "uploaded"
            changed.add("image_key")
        if change:
            obj.save(update_fields=changed)
        else:
            super().save_model(request, obj, form, change)
        if photo:
            ProductPhoto.objects.update_or_create(product=obj, defaults={"content": photo})

    def has_delete_permission(self, request, obj=None):
        return False


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    fields = readonly_fields = ("name", "product", "quantity", "unit_price")
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class PaymentInline(OrderItemInline):
    model = PaymentAttempt
    fields = readonly_fields = ("reference", "amount_kobo", "currency", "status", "created", "updated")


class EventInline(OrderItemInline):
    model = OrderEvent
    fields = readonly_fields = ("created", "action", "payment", "actor")
    ordering = ("created", "pk")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("reference", "customer", "status", "total", "created")
    readonly_fields = list_display + ("address",)
    list_filter = ("status",)
    search_fields = ("reference", "customer__username")
    inlines = (OrderItemInline, PaymentInline, EventInline)
    actions = ("cancel_selected",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(permissions=["change"], description="Cancel selected pending orders and release stock")
    def cancel_selected(self, request, queryset):
        cancelled = sum(cancel_order(pk, request.user) for pk in queryset.values_list("pk", flat=True))
        self.message_user(request, f"Orders cancelled: {cancelled}")


@admin.register(OrderEvent)
class OrderEventAdmin(admin.ModelAdmin):
    list_display = ("order", "actor", "action", "created")
    readonly_fields = list_display

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
