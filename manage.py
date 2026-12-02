#!/usr/bin/env python
"""Utilidad de línea de comandos de Django."""

import os
import sys
from pathlib import Path


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    # Por omisión, la configuración segura (la de producción). Docker Compose
    # pone config.settings.dev en desarrollo.
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.base")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
