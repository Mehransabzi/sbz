from django.db import migrations


TABLE = "catalog_product_fts"
COLUMNS = ("name", "category", "description", "description_override", "chortke_code", "source_code", "accounting_code", "barcode")
FOLD = tuple(zip("يكآأإؤئةۀ‌ـ", "یکاااویهه  "))


def values(prefix=""):
    expressions = []
    for name in COLUMNS:
        source = prefix + name
        for original, replacement in FOLD:
            source = f"replace({source}, '{original}', '{replacement}')"
        expressions.append(source)
    return ", ".join(expressions)


def create_index(apps, editor):
    if editor.connection.vendor != "sqlite":
        return
    columns = ", ".join(COLUMNS)
    editor.execute(f"CREATE VIRTUAL TABLE {TABLE} USING fts5({columns})")
    editor.execute(f"INSERT INTO {TABLE}(rowid, {columns}) SELECT id, {values()} FROM catalog_product")
    insert = f"INSERT INTO {TABLE}(rowid, {columns}) VALUES (new.id, {values('new.')});"
    delete = f"DELETE FROM {TABLE} WHERE rowid = old.id;"
    editor.execute(f"CREATE TRIGGER {TABLE}_insert AFTER INSERT ON catalog_product BEGIN {insert} END")
    editor.execute(f"CREATE TRIGGER {TABLE}_delete AFTER DELETE ON catalog_product BEGIN {delete} END")
    changed = " OR ".join(f"old.{name} IS NOT new.{name}" for name in COLUMNS)
    editor.execute(f"CREATE TRIGGER {TABLE}_update AFTER UPDATE OF {columns} ON catalog_product WHEN {changed} BEGIN {delete} {insert} END")


def drop_index(apps, editor):
    if editor.connection.vendor == "sqlite":
        for operation in ("insert", "delete", "update"):
            editor.execute(f"DROP TRIGGER IF EXISTS {TABLE}_{operation}")
        editor.execute(f"DROP TABLE IF EXISTS {TABLE}")


class Migration(migrations.Migration):
    dependencies = [("catalog", "0009_product_chortke_id_product_source_code")]
    operations = [migrations.RunPython(create_index, drop_index)]
