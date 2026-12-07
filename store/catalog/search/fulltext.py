from django.db import OperationalError, connections

DIGIT_VARIANTS = [str.maketrans("0123456789", digits) for digits in ("۰۱۲۳۴۵۶۷۸۹", "٠١٢٣٤٥٦٧٨٩")]


def indexed_matches(queryset, tokens, *, partial=False):
    connection = connections[queryset.db]
    if connection.vendor != "sqlite":
        return []
    terms = []
    for token in dict.fromkeys(tokens):
        if token.isalnum():
            variants = dict.fromkeys([token, *(token.translate(table) for table in DIGIT_VARIANTS)])
            terms.append("(" + " OR ".join(f'"{value}"*' for value in variants) + ")")
    if not terms:
        return []
    expression = (" OR " if partial else " AND ").join(terms)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT rowid FROM catalog_product_fts WHERE catalog_product_fts MATCH %s "
                "ORDER BY bm25(catalog_product_fts, 10, 5, 1, 1, 12, 12, 12, 12), rowid",
                [expression],
            )
            ids = [row[0] for row in cursor.fetchall()]
    except OperationalError as error:
        if "no such table: catalog_product_fts" not in str(error):
            raise
        return []
    if not ids:
        return []
    eligible = set(queryset.filter(pk__in=ids).values_list("pk", flat=True))
    return [pk for pk in ids if pk in eligible]
