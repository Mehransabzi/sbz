from django.core.cache import cache
from rapidfuzz.distance import DamerauLevenshtein

from store.catalog.models import Product
from store.catalog.search.normalization import normalize, query_tokens

from .cache import catalog_cache_version


def _suggestion_rows():
    key = f"sbz:storefront:suggestion-rows:{catalog_cache_version()}"
    try:
        rows = cache.get(key)
    except Exception:
        rows = None
    if rows is not None:
        return rows

    rows = []
    columns = ("pk", "name", "category", "chortke_code", "source_code", "accounting_code", "barcode")
    products = Product.objects.filter(is_active=True, is_visible=True).order_by("name", "pk")
    for pk, name, category, *codes in products.values_list(*columns):
        normalized = normalize(name)
        rows.append((
            pk, normalized, category.casefold(), tuple(normalized.split()),
            tuple(normalize(code).replace(" ", "") for code in codes if code),
        ))
    try:
        cache.set(key, rows, 90)
    except Exception:
        pass
    return rows


def suggest_products(query, category, limit=6):
    term = normalize(query)
    if not term:
        return "matches", []
    tokens = query_tokens(query)[:6] or term.split()[:6]
    compact = term.replace(" ", "")
    category = category.casefold()
    ranked = []
    for pk, name, group, words, codes in _suggestion_rows():
        preferred = not category or group == category
        if compact in codes:
            match, score = 2, 5
        elif name.startswith(term):
            match, score = 2, 4
        elif len(compact) >= 2 and any(code.startswith(compact) for code in codes):
            match, score = 2, 3
        elif all(any(word.startswith(token) for word in words) for token in tokens):
            match, score = 2, 2
        elif len(term) >= 2 and term in name:
            match, score = 2, 1
        else:
            scores = []
            for token in tokens:
                if token.isdigit():
                    scores.append(float(token in words))
                    continue
                scores.append(max((
                    1.0 if word.startswith(token) else
                    DamerauLevenshtein.normalized_similarity(token, word, score_cutoff=.6)
                    for word in words if len(token) >= 2
                ), default=0.0))
            score = sum(scores) / len(tokens)
            match = int(score >= .45)
        ranked.append((-match, not preferred, -score, name, pk))

    if not ranked:
        return "matches", []
    ranked.sort()
    best_match = ranked[0][0]
    kind = {-2: "matches", -1: "nearby", 0: "alternatives"}[best_match]
    return kind, [row[-1] for row in ranked[:limit] if row[0] == best_match]
