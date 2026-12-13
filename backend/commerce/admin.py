from django.contrib import admin

from .models import Order, OrderEvent, OrderItem, PaymentAttempt, Product
from .services import cancel_order

admin.site.site_header = "Wisdom Store Administration"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "price", "stock", "active")
    list_filter = ("active", "category")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}

    def save_model(self, request, obj, form, change):
        if change:
            obj.save(update_fields=form.changed_data)
        else:
            super().save_model(request, obj, form, change)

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
