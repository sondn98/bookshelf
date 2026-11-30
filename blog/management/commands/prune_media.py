from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from blog.media import prune_orphans


class Command(BaseCommand):
    help = "Delete uploaded images that no post references and that are older than 24 hours."

    def handle(self, *args: Any, **options: Any) -> None:
        with transaction.atomic():
            count = prune_orphans()
        self.stdout.write(f"Removed {count} unreferenced image(s).")
