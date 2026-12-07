from pathlib import Path
from tempfile import NamedTemporaryFile

from django.core.management.base import BaseCommand
from PIL import Image, ImageOps

from store.catalog.models import Product
from store.storefront.responsive_images import image_paths


class Command(BaseCommand):
    help = "Build 360 px WebP alternatives for local storefront product images."

    def handle(self, *args, **options):
        built = 0
        for product in Product.objects.filter(is_active=True, is_visible=True).iterator():
            paths = image_paths(product.display_image_url)
            if not paths:
                continue
            source, target, _ = paths
            if target.is_file() or not source.is_file():
                continue
            try:
                with Image.open(source) as original:
                    if original.width <= 360:
                        continue
                    image = ImageOps.exif_transpose(original)
                    image.thumbnail((360, 720))
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with NamedTemporaryFile(dir=target.parent, delete=False) as temporary:
                        temp_path = Path(temporary.name)
                        try:
                            image.save(temporary, "WEBP", quality=76)
                        except Exception:
                            temporary.close()
                            temp_path.unlink(missing_ok=True)
                            raise
                    try:
                        temp_path.replace(target)
                    finally:
                        temp_path.unlink(missing_ok=True)
                    built += 1
            except (OSError, Image.DecompressionBombError, ValueError):
                self.stderr.write("Skipped one unreadable product image.")
        self.stdout.write(f"Built {built} mobile images.")
