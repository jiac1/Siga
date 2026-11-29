"""Configuración para pruebas automatizadas."""
import os

os.environ.setdefault("DEBUG", "True")
os.environ.setdefault("SUITE_SSO_SECRET", "pruebas-" + "x" * 40)
# El .env local de desarrollo (raíz del repo) suele traer SUITE_MODE=suite; las pruebas parten en
# standalone como en CI y las de modo suite lo activan con override_settings.
os.environ.setdefault("SUITE_MODE", "standalone")

from .settings import *  # noqa: E402,F401,F403
