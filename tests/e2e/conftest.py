"""Pruebas de extremo a extremo (E2E) de SIGA-DSS con Playwright.

Levantan la Suite completa con el mismo orquestador de desarrollo
(`scripts/dev/suite.py iniciar`), que replica la topología de AWS en un solo
dominio, y la recorren con un navegador real (Chromium).

Requisitos (una vez):
    pip install -r requirements-dev.txt -r requirements-e2e.txt
    python -m playwright install chromium
    python scripts/dev/suite.py preparar

Ejecución:
    python -m pytest tests/e2e

Variables opcionales:
    E2E_BASE_URL     usar una Suite ya iniciada (no la levanta ni la detiene)
    E2E_SITIO_URL    URL del sitio público de SIGA (por defecto :8090)
    E2E_EMAIL        cuenta con la que ingresar (por defecto SUITE_ADMIN_EMAIL)
    E2E_PASSWORD     su contraseña (por defecto SUITE_ADMIN_PASSWORD del .env)
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts" / "dev"))

import suite  # noqa: E402  (orquestador de desarrollo: reutiliza su lectura de .env)

suite.cargar_env()

BASE_URL = os.environ.get("E2E_BASE_URL", f"http://localhost:{suite.PUERTO_GATEWAY}").rstrip("/")
SITIO_URL = os.environ.get("E2E_SITIO_URL", f"http://localhost:{suite.PUERTO_SITIO}").rstrip("/")
SALUD = [
    f"{BASE_URL}/core/salud/",
    f"{BASE_URL}/mapa-calor/salud/",
    f"{BASE_URL}/estres-malla/salud/",
    f"{BASE_URL}/index.html",
    f"{SITIO_URL}/",
]


def _responde(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            return r.status == 200
    except OSError:
        return False


def _esperar(urls: list[str], segundos: int = 120) -> None:
    limite = time.time() + segundos
    pendientes = list(urls)
    while pendientes and time.time() < limite:
        pendientes = [u for u in pendientes if not _responde(u)]
        if pendientes:
            time.sleep(1)
    if pendientes:
        raise RuntimeError(f"La Suite no respondió a tiempo: {pendientes}")


def _detener(proc: subprocess.Popen) -> None:
    """Detiene el orquestador y todos los servicios que lanzó."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, check=False)
    else:
        os.killpg(proc.pid, signal.SIGTERM)
    try:
        proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(scope="session")
def suite_url():
    """URL de la Suite en ejecución; la levanta si no se indicó E2E_BASE_URL."""
    if os.environ.get("E2E_BASE_URL"):
        _esperar(SALUD, segundos=30)
        yield BASE_URL
        return
    if all(_responde(u) for u in SALUD):
        pytest.exit(
            f"Ya hay una Suite escuchando en {BASE_URL}. Deténla o ejecuta con E2E_BASE_URL={BASE_URL}.",
            returncode=2,
        )
    log = open(RAIZ / "tests" / "e2e" / "suite-e2e.log", "w", encoding="utf-8")  # noqa: SIM115
    extra = {"start_new_session": True} if os.name != "nt" else {}
    proc = subprocess.Popen(
        [sys.executable, str(RAIZ / "scripts" / "dev" / "suite.py"), "iniciar", "--sin-navegador"],
        cwd=RAIZ,
        stdout=log,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        **extra,
    )
    try:
        _esperar(SALUD)
        yield BASE_URL
    finally:
        _detener(proc)
        log.close()


@pytest.fixture(scope="session")
def sitio_url(suite_url):
    return SITIO_URL


@pytest.fixture(scope="session")
def credenciales():
    email = os.environ.get("E2E_EMAIL") or os.environ.get("SUITE_ADMIN_EMAIL", "admin@unab.cl")
    clave = os.environ.get("E2E_PASSWORD") or os.environ.get("SUITE_ADMIN_PASSWORD")
    if not clave:
        pytest.skip("Define E2E_PASSWORD o SUITE_ADMIN_PASSWORD (.env) para las pruebas con sesión.")
    return email, clave


@pytest.fixture(scope="session")
def estado_sesion(browser, suite_url, credenciales, tmp_path_factory):
    """Inicia sesión una vez por la pantalla real de ingreso y guarda las cookies."""
    email, clave = credenciales
    contexto = browser.new_context()
    pagina = contexto.new_page()
    pagina.goto(f"{suite_url}/core/ingresar/")
    pagina.get_by_label("Correo").fill(email)
    pagina.get_by_label("Contraseña").fill(clave)
    pagina.get_by_role("button", name="Ingresar").click()
    pagina.wait_for_url(f"{suite_url}/**")
    assert "/core/ingresar/" not in pagina.url, "No se pudo iniciar sesión con las credenciales E2E"
    ruta = tmp_path_factory.mktemp("sesion") / "estado.json"
    contexto.storage_state(path=str(ruta))
    contexto.close()
    return str(ruta)


@pytest.fixture
def pagina(browser, estado_sesion):
    """Página con sesión iniciada (escritorio)."""
    contexto = browser.new_context(storage_state=estado_sesion, viewport={"width": 1280, "height": 800})
    p = contexto.new_page()
    yield p
    contexto.close()


@pytest.fixture
def pagina_anonima(browser, suite_url):
    contexto = browser.new_context(viewport={"width": 1280, "height": 800})
    p = contexto.new_page()
    yield p
    contexto.close()


def abrir(p, url: str) -> None:
    """Navega y espera a que la app termine de pintar (sin depender de networkidle)."""
    p.goto(url, wait_until="load")
    p.wait_for_load_state("domcontentloaded")
    p.wait_for_timeout(600)
