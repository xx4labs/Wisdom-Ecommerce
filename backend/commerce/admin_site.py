from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig
from django.shortcuts import redirect


class StoreAdminConfig(AdminConfig):
    default_site = "commerce.admin_site.StoreAdminSite"


class StoreAdminSite(AdminSite):
    site_header = "Wisdom Store"
    site_title = "Wisdom Store staff"
    login_template = "admin/staff_login.html"

    def index(self, request, extra_context=None):
        if not request.user.is_superuser and request.user.has_perm("store.view_product"):
            return redirect("admin:store_product_changelist")
        return super().index(request, extra_context)
