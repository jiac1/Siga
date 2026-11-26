"""Extrae las mallas UNAB embebidas en la app Malla curricular a JSON.

Reemplaza a services/portal/scripts/extraer_mallas.js (requería Node.js y
rutas absolutas de otro equipo). Lee los datos de cada carrera desde
services/portal/apps/malla/datos/<slug>.json (fuente de verdad de la app
Malla curricular, que los muestra con la plantilla única ver.html) y escribe:

  services/portal/shared/mallas/<slug>.json + index.json   (catálogo del portal)
  services/estres-malla/static/mallas/                      (copia para Estrés de Malla
                                                             en modo independiente)

Uso:  python scripts/catalogo/extraer_mallas_unab.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DATOS_MALLA = RAIZ / "services" / "portal" / "apps" / "malla" / "datos"
SALIDA = RAIZ / "services" / "portal" / "shared" / "mallas"
COPIA_ESTRES = RAIZ / "services" / "estres-malla" / "static" / "mallas"

# Orden en que se muestran las carreras. Nombre, plan, título profesional,
# régimen, áreas y palabras clave salen de la config de cada <slug>.json.
CARRERAS = [
    "automatizacion-robotica",
    "civil-electrica",
    "civil-informatica",
    "computacion-informatica",
    "industrial",
    "civil",
    "civil-minas",
    "construccion",
    "civil-industrial",
    "civil-industrial-2-0",
]


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    indice = []
    for slug in CARRERAS:
        ruta = DATOS_MALLA / f"{slug}.json"
        if not ruta.exists():
            print("Sin datos de malla para", slug, "en", ruta, file=sys.stderr)
            return 1
        malla = json.loads(ruta.read_text(encoding="utf-8"))
        cfg, cursos = malla["config"], malla["cursos"]
        nombre, badge = cfg["titulo"], cfg["plan"]
        semestres = {c["semestre"] for c in cursos}
        total = sum(c.get("creditos") or 0 for c in cursos)
        datos = {
            "slug": slug,
            "nombre": nombre,
            "badge": badge,
            "href": f"ver.html?c={slug}",
            "nCursos": len(cursos),
            "nSemestres": len(semestres),
            "totalCreditos": total,
            "cursos": [
                {
                    "codigo": c["codigo"],
                    "nombre": c["nombre"],
                    "semestre": c["semestre"],
                    "creditos": c.get("creditos"),
                    "area": c.get("area") or "",
                    "lane": c.get("lane"),
                    "requisitos": c.get("requisitos") or [],
                }
                for c in cursos
            ],
        }
        (SALIDA / f"{slug}.json").write_text(
            json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        indice.append(
            {
                "slug": slug,
                "nombre": nombre,
                "badge": badge,
                "nCursos": len(cursos),
                "nSemestres": len(semestres),
                "totalCreditos": total,
                "regimen": cfg.get("regimen", "semestral"),
                "unidadCreditos": cfg.get("unidadCreditos") or "",
                "tituloProfesional": cfg.get("tituloProfesional", ""),
                "regimenTexto": cfg.get("regimenTexto", ""),
                "palabrasClave": cfg.get("palabrasClave", ""),
                "areas": [{"nombre": a["nombre"], "color": a["color"]} for a in cfg["areas"]],
            }
        )
        print(f"OK {slug}: {len(cursos)} cursos, {len(semestres)} semestres")
    (SALIDA / "index.json").write_text(json.dumps(indice, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if COPIA_ESTRES.exists():
        shutil.rmtree(COPIA_ESTRES)
    shutil.copytree(SALIDA, COPIA_ESTRES)
    print("Catálogo UNAB escrito en", SALIDA.relative_to(RAIZ), "y copiado a", COPIA_ESTRES.relative_to(RAIZ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
