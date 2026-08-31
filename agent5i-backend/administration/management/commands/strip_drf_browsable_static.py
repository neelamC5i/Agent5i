import shutil
from pathlib import Path

import rest_framework
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    requires_system_checks = []

    help = (
        "Remove DRF browsable API static: STATIC_ROOT copy and the copy shipped inside "
        "the rest_framework package. The latter is required when DEBUG=True because "
        "runserver serves static via AppDirectoriesFinder from site-packages."
    )

    def handle(self, *args, **options):
        root = Path(settings.STATIC_ROOT)
        static_target = root / "rest_framework"
        if static_target.is_dir():
            shutil.rmtree(static_target)
            self.stdout.write(self.style.SUCCESS(f"Removed {static_target}"))
        else:
            self.stdout.write(f"No STATIC_ROOT tree: {static_target}")

        pkg_target = (
            Path(rest_framework.__file__).resolve().parent / "static" / "rest_framework"
        )
        if pkg_target.is_dir():
            shutil.rmtree(pkg_target)
            self.stdout.write(self.style.SUCCESS(f"Removed packaged DRF static: {pkg_target}"))
        else:
            self.stdout.write(f"No packaged DRF static dir: {pkg_target}")
