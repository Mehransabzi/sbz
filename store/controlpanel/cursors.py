from dataclasses import dataclass

from django.core import signing
from django.db.models import Q


@dataclass
class CursorPage:
    rows: list
    previous: str = ""
    next: str = ""

    def __iter__(self):
        return iter(self.rows)


def cursor_page(request, rows, ordering, size, scope):
    scope = [request.path, scope]
    token = request.GET.get("cursor", "")[:2000]
    reverse = False
    boundary = None
    if token:
        try:
            stored_scope, reverse, boundary = signing.loads(token, salt="panel-keyset", max_age=86400)
            if stored_scope != scope or len(boundary) != len(ordering):
                boundary, reverse = None, False
        except (signing.BadSignature, ValueError, TypeError):
            boundary, reverse = None, False
    if boundary:
        seek = Q()
        equal = {}
        for field, value in zip(ordering, boundary):
            name = field.lstrip("-")
            greater = field.startswith("-") == reverse
            comparison = "gt" if greater else "lt"
            seek |= Q(**equal, **{f"{name}__{comparison}": value})
            equal[name] = value
        rows = rows.filter(seek)
    direction = [field[1:] if field.startswith("-") else "-" + field for field in ordering] if reverse else ordering
    results = list(rows.order_by(*direction)[:size + 1])
    more = len(results) > size
    results = results[:size]
    if reverse:
        results.reverse()

    def key(row, backwards):
        values = []
        for field in ordering:
            value = getattr(row, field.lstrip("-"))
            values.append(value.isoformat() if hasattr(value, "isoformat") else value)
        return signing.dumps([scope, backwards, values], salt="panel-keyset")

    return CursorPage(
        results,
        key(results[0], True) if results and (more if reverse else boundary) else "",
        key(results[-1], False) if results and (boundary if reverse else more) else "",
    )
