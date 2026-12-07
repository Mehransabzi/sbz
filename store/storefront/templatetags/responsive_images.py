from django import template

from ..responsive_images import image_paths

register = template.Library()


@register.simple_tag
def mobile_product_image(url):
    paths = image_paths(url)
    return paths[2] if paths and paths[1].is_file() else ""
