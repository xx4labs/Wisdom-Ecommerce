from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from commerce.models import Order
from commerce.services import cancel_order


class Command(BaseCommand):
    help = "Release inventory for unpaid orders whose reservation window has elapsed."

    def handle(self, *args, **options):
        cutoff = timezone.now() - settings.PAYMENT_RESERVATION_TTL
        ids = Order.objects.filter(status=Order.Status.PENDING, created__lte=cutoff).values_list("pk", flat=True)
        count = sum(cancel_order(pk, None, expired_before=cutoff) for pk in ids.iterator())
        self.stdout.write(f"Expired reservations: {count}")
