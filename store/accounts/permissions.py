def can_order(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_approved))


def prices_hidden():
    from store.controlpanel.models import SiteConfiguration
    return SiteConfiguration.objects.filter(pk=1, hide_prices=True).exists()


def can_view_prices(user):
    return can_order(user) and not prices_hidden()
