from .permissions import can_order, prices_hidden


def customer_access(request):
    hidden = prices_hidden()
    approved = can_order(request.user)
    return {"can_order": approved, "prices_hidden": hidden, "can_view_prices": approved and not hidden}
