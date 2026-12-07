from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote, urlsplit

from django.conf import settings


def image_paths(url):
    parsed = urlsplit(url)
    prefix = settings.MEDIA_URL.rstrip("/") + "/product-images/"
    if parsed.netloc or parsed.scheme or not parsed.path.startswith(prefix):
        return None
    relative = unquote(parsed.path[len(prefix):])
    root = (Path(settings.MEDIA_ROOT) / "product-images").resolve()
    source = (root / relative).resolve()
    if not source.is_relative_to(root) or source.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        return None
    name = sha256(relative.encode()).hexdigest() + ".webp"
    return source, Path(settings.MEDIA_ROOT) / "responsive-products" / name, settings.MEDIA_URL.rstrip("/") + "/responsive-products/" + name
