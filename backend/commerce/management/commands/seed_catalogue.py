from django.core.management.base import BaseCommand

from commerce.models import Product


class Command(BaseCommand):
    help = "Add the four demo products if they are missing."

    def handle(self, *args, **options):
        data = (
            ("headphones", "Studio Wireless Headphones", "Audio", 38500, 8, "Padded wireless over-ear headphones."),
            ("speaker", "Pocket Bluetooth Speaker", "Audio", 24000, 12, "Compact wireless speaker for a desk or travel bag."),
            ("powerbank", "Compact 10,000 mAh Power Bank", "Charging", 18500, 15, "Portable battery for compatible devices."),
            ("backpack", "Canvas Commuter Backpack", "Accessories", 29500, 6, "Canvas bag with adjustable shoulder straps."),
        )
        for slug, name, category, price, stock, description in data:
            Product.objects.get_or_create(slug=slug, defaults=dict(
                name=name, category=category, price=price, stock=stock, description=description, image_key=slug,
            ))
        self.stdout.write(self.style.SUCCESS("Demo catalogue is ready."))
