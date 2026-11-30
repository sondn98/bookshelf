from typing import Any

from django.db import migrations


def create(apps: Any, schema_editor: Any) -> None:
    Section = apps.get_model("blog", "Section")
    Section.objects.get_or_create(
        is_system=True, defaults={"name": "Uncategorized", "slug": "uncategorized", "position": 0}
    )


def remove(apps: Any, schema_editor: Any) -> None:
    apps.get_model("blog", "Section").objects.filter(is_system=True).delete()


class Migration(migrations.Migration):
    dependencies = [("blog", "0002_post_search_fts")]

    operations = [migrations.RunPython(create, remove)]
