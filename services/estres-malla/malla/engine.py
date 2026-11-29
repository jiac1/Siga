"""malla/engine.py — Motor de Estrés de malla (MallaIQ).

Cruza la estructura de la malla (grafo de prerrequisitos, Heileman et al., 2018) con la
aprobación histórica de las actas y entrega, por asignatura:

    b(v) factor de bloqueo, d(v) factor de retraso, c(v) = b(v) + d(v) complejidad,
    e(v) = c(v) · (1 − aprob(v)/100) índice de estrés combinado.

Solo se usan datos reales: una asignatura que no aparece en las actas queda «sin dato»
(no se le inventa un porcentaje) y no entra en promedios, conteos ni en e(v).
"""
import html
import json
import math
import re
import unicodedata
from datetime import datetime

import pandas as pd

# ── Mapa de áreas por prefijo de código (si la malla no trae columna de área) ──
AREAS_MAP = {
    "FMMP": "Cs. Básicas",   "CFIS": "Cs. Básicas",
    "FMSP": "Cs. Básicas",   "QUIM": "Cs. Básicas",
    "PTEC": "Programación",  "CINF": "Computación",
    "TDFI": "Ing. Software", "ING":  "Form. General",
    "ACAD": "Form. General", "CEG":  "Form. General",
}

FILAS_BUSQUEDA_ENCABEZADO = 60
TOP_RANKING = 10


class FormatoInvalido(ValueError):
    """Error de formato del archivo, con un mensaje que se puede mostrar tal cual al usuario."""


def area_de(codigo: str) -> str:
    for prefijo, area in AREAS_MAP.items():
        if str(codigo).startswith(prefijo):
            return area
    return "General"


def _norm(texto) -> str:
    """Minúsculas, sin tildes ni espacios sobrantes: «Créd. UNAB» → «cred. unab»."""
    t = unicodedata.normalize("NFD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().lower()


def _vacio(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or str(v).strip() in ("", "nan", "None")


_RE_CODIGO_ASIG = re.compile(r"^[A-Za-z]{2,}[A-Za-z0-9-]*\d[A-Za-z0-9-]*$")


def _es_codigo(valor) -> bool:
    return not _vacio(valor) and bool(_RE_CODIGO_ASIG.match(str(valor).strip()))


def _leer_hojas(path) -> dict:
    try:
        return pd.read_excel(path, sheet_name=None, header=None)
    except Exception as exc:  # archivo dañado, protegido o que no es Excel
        raise FormatoInvalido("No se pudo abrir el archivo: verifica que sea un Excel (.xlsx) válido.") from exc


def _buscar_encabezado(df: pd.DataFrame, requeridas: dict, opcionales: dict):
    """Busca en las primeras filas una fila de encabezados.

    `requeridas`/`opcionales` mapean nombre lógico → función(texto_normalizado) → bool.
    Devuelve (fila, {nombre_lógico: índice_columna}) o None.
    """
    for i in range(min(FILAS_BUSQUEDA_ENCABEZADO, len(df))):
        celdas = [_norm(v) if not _vacio(v) else "" for v in df.iloc[i].tolist()]
        cols = {}
        for nombre, coincide in {**requeridas, **opcionales}.items():
            j = next((j for j, c in enumerate(celdas) if c and j not in cols.values() and coincide(c)), None)
            if j is not None:
                cols[nombre] = j
        if all(n in cols for n in requeridas):
            return i, cols
    return None


# ─────────────────────────────────────────────────────────────────
# Lectura de malla
# ─────────────────────────────────────────────────────────────────
_COLS_MALLA_REQ = {
    "codigo": lambda c: c in ("codigo", "cod", "sigla") or c.startswith("codigo"),
    "nombre": lambda c: c.startswith("asignatura") or c in ("nombre", "nombre asignatura", "ramo", "curso"),
}
_COLS_MALLA_OPC = {
    "semestre": lambda c: c.startswith(("semestre", "nivel", "periodo", "trimestre")) or c == "sem",
    "creditos": lambda c: c.startswith("cred") or "creditos" in c or c == "sct",
    "prerrequisitos": lambda c: "requisito" in c or c.startswith("prereq"),
    "area": lambda c: c in ("area", "area de formacion", "linea"),
}


def leer_malla(path) -> pd.DataFrame:
    """Lee la malla curricular desde Excel.

    Busca la fila de encabezados (Código, Asignatura y, si están, Semestre, Créditos,
    Prerrequisitos, Área) en las primeras 60 filas de cada hoja, sin importar el orden de
    las columnas, mayúsculas ni tildes. El semestre puede venir en su propia columna o como
    filas de grupo («1er Semestre») intercaladas, como en el formato original de la UNAB.
    """
    for nombre_hoja, df in _leer_hojas(path).items():
        hallado = _buscar_encabezado(df, _COLS_MALLA_REQ, _COLS_MALLA_OPC)
        if hallado:
            break
    else:
        raise FormatoInvalido(
            "No se encontró la fila de encabezados de la malla. Debe tener al menos las columnas "
            "«Código» y «Asignatura» (y, si es posible, «Semestre», «Créditos» y «Prerrequisitos"
            "»). Descarga la plantilla para ver el formato.")

    fila_enc, cols = hallado
    avisos = []
    registros, vistos = [], set()
    sem_actual, fila_en_sem = None, 0

    for i in range(fila_enc + 1, len(df)):
        fila = df.iloc[i].tolist()

        def val(nombre, fila=fila):
            j = cols.get(nombre)
            return None if j is None or j >= len(fila) or _vacio(fila[j]) else fila[j]

        sem_celda = val("semestre")
        if sem_celda is not None:
            m = re.search(r"\d+", str(sem_celda))
            if m and int(m.group()) != sem_actual:
                sem_actual, fila_en_sem = int(m.group()), 0

        codigo = val("codigo")
        if not _es_codigo(codigo):
            # Fila de grupo («1er Semestre») sin columna de semestre: el número va en la primera celda
            if sem_celda is None and "semestre" not in cols:
                texto = " ".join(str(v) for v in fila if not _vacio(v))
                m = re.search(r"(\d+)\s*(?:er|do|ro|to|vo|no|mo|°|º)?\s*(?:semestre|nivel|trimestre)", _norm(texto))
                if m:
                    sem_actual, fila_en_sem = int(m.group(1)), 0
            continue

        codigo = str(codigo).strip().upper()
        if sem_actual is None:
            raise FormatoInvalido(
                f"La asignatura {codigo} no tiene semestre. Agrega una columna «Semestre» o filas de "
                "grupo como «1er Semestre» antes de sus asignaturas.")
        if codigo in vistos:
            avisos.append(f"La asignatura {codigo} aparece repetida en la malla; se usó la primera.")
            continue
        vistos.add(codigo)

        cred = pd.to_numeric(str(val("creditos") or "").replace(",", "."), errors="coerce")
        prereq = str(val("prerrequisitos") or "—").strip()
        area = val("area")
        registros.append({
            "semestre":       sem_actual,
            "fila":           fila_en_sem,
            "codigo":         codigo,
            "nombre":         str(val("nombre") or codigo).strip(),
            "creditos":       int(cred) if pd.notna(cred) else 0,
            "area":           str(area).strip() if area is not None else area_de(codigo),
            "prerrequisitos": prereq or "—",
        })
        fila_en_sem += 1

    if not registros:
        raise FormatoInvalido("La malla no tiene asignaturas: bajo los encabezados no hay códigos válidos "
                              "(por ejemplo CINF101).")

    out = pd.DataFrame(registros)
    out.attrs["avisos"] = [f"Malla: hoja «{nombre_hoja}», encabezados en la fila {fila_enc + 1}, "
                           f"{len(out)} asignaturas."] + avisos
    return out


def malla_desde_catalogo(cursos: list) -> pd.DataFrame:
    """
    Construye el mismo DataFrame que leer_malla(), pero a partir del catálogo
    compartido de mallas de la Suite (ver shared/mallas/<slug>.json) en vez
    de un Excel subido. Evita que el usuario tenga que descargar la malla de
    su carrera desde Malla curricular y volver a subirla acá.
    `cursos` es la lista `data["cursos"]` de ese JSON: cada item trae
    codigo/nombre/semestre/creditos/area/lane/requisitos.
    """
    registros = [{
        "semestre":       c["semestre"],
        "fila":           c.get("lane", 0),
        "codigo":         c["codigo"],
        "nombre":         c["nombre"],
        "creditos":       int(c.get("creditos") or 0),
        "area":           area_de(c["codigo"]) if not c.get("area") else c["area"],
        "prerrequisitos": ", ".join(c["requisitos"]) if c.get("requisitos") else "—",
    } for c in cursos]

    if not registros:
        raise ValueError("La malla elegida no tiene asignaturas.")

    return pd.DataFrame(registros)


# ─────────────────────────────────────────────────────────────────
# Lectura de actas
# ─────────────────────────────────────────────────────────────────
_RE_PERIODO = re.compile(r"(\d{6}|\d{4}-\d|\d{4})")


def _a_porcentaje(serie: pd.Series) -> pd.Series:
    """«38», «38%», «38,5» o 0.385 → 38.5 (si toda la columna viene en 0–1 se lleva a %)."""
    num = pd.to_numeric(serie.astype(str).str.replace("%", "", regex=False).str.replace(",", ".", regex=False)
                        .str.strip(), errors="coerce")
    validos = num.dropna()
    if len(validos) and validos.max() <= 1 and validos.gt(0).any():
        num = num * 100
    return num


def leer_actas(path) -> pd.DataFrame:
    """Lee las actas: código de asignatura y % de reprobación (o de aprobación) por período.

    Busca la fila de encabezados en las primeras 60 filas. Si hay varias columnas de
    reprobación con período (p. ej. «%reprobación 202510» y «%reprobación 202410») usa las
    dos más recientes y las promedia; si no traen período, las dos primeras.
    """
    requeridas = {"codigo": _COLS_MALLA_REQ["codigo"]}
    for nombre_hoja, df in _leer_hojas(path).items():
        hallado = _buscar_encabezado(df, requeridas, {})
        if not hallado:
            continue
        fila_enc, cols = hallado
        enc = [_norm(v) if not _vacio(v) else "" for v in df.iloc[fila_enc].tolist()]
        col_rep = [j for j, c in enumerate(enc) if "reprob" in c]
        col_apr = [j for j, c in enumerate(enc) if "aprob" in c and "reprob" not in c]
        if col_rep or col_apr:
            break
    else:
        raise FormatoInvalido(
            "No se encontraron las columnas de las actas. Debe haber una columna «Código» y al menos una "
            "de «% reprobación» (idealmente con el período, ej. «%reprobación 202510»). "
            "Descarga la plantilla para ver el formato.")

    crudo = [str(v) if not _vacio(v) else "" for v in df.iloc[fila_enc].tolist()]

    def periodo(j):
        m = _RE_PERIODO.search(crudo[j])
        return m.group(1) if m else None

    es_reprob = bool(col_rep)
    usadas = col_rep or col_apr
    if all(periodo(j) for j in usadas):
        usadas = sorted(usadas, key=lambda j: periodo(j), reverse=True)
    usadas = usadas[:2]

    datos = df.iloc[fila_enc + 1:]
    codigos = datos.iloc[:, cols["codigo"]]
    valores = {j: _a_porcentaje(datos.iloc[:, j]) for j in usadas}

    avisos = [f"Actas: hoja «{nombre_hoja}», encabezados en la fila {fila_enc + 1}; se usaron "
              + " y ".join(f"«{crudo[j].strip()}»" for j in usadas) + "."]
    registros, fuera_rango = [], []
    for pos, cod in enumerate(codigos.tolist()):
        if not _es_codigo(cod):
            continue
        cod = str(cod).strip().upper()
        presentes = []
        for j in usadas:
            v = valores[j].iloc[pos]
            if pd.isna(v):
                continue
            if not 0 <= v <= 100:
                fuera_rango.append(cod)
                continue
            presentes.append((j, float(v)))
        if not presentes:
            continue
        prom = sum(v for _, v in presentes) / len(presentes)
        pct = round(100 - prom, 1) if es_reprob else round(prom, 1)
        if len(presentes) == 2:
            fuente = f"Prom {crudo[presentes[0][0]].strip()}/{crudo[presentes[1][0]].strip()}"
        else:
            etiqueta = "reprob." if es_reprob else "aprob."
            fuente = f"{crudo[presentes[0][0]].strip()} · {presentes[0][1]:.1f}% {etiqueta}"
        registros.append({"codigo": cod, "pct_aprob": pct, "fuente": fuente, "es_estimado": False})

    if fuera_rango:
        avisos.append(f"Se ignoraron porcentajes fuera de 0–100 en: {', '.join(sorted(set(fuera_rango)))}.")
    if not registros:
        raise FormatoInvalido("Las actas no tienen filas válidas: bajo los encabezados no hay códigos de "
                              "asignatura con un porcentaje.")

    out = pd.DataFrame(registros).drop_duplicates("codigo", keep="first")
    out.attrs["avisos"] = avisos
    return out


# ─────────────────────────────────────────────────────────────────
# Analítica Curricular sobre Grafos Dirigidos Acíclicos (Heileman et al., 2018)
# ─────────────────────────────────────────────────────────────────
_RE_CODIGO_PREREQ = re.compile(r"[A-Za-z]{2,6}\d{2,4}")


def calcular_metricas_grafo(df_malla: pd.DataFrame) -> dict:
    """Calcula métricas estructurales de Curricular Analytics sobre la malla como DAG.

    A partir de la columna ``prerrequisitos`` construye el grafo dirigido ``G = (V, E)``
    donde una arista ``(u, v)`` indica que ``u`` es prerrequisito de ``v``.

    Args:
        df_malla: DataFrame con columnas ``codigo`` y ``prerrequisitos``.

    Returns:
        Diccionario con:
          - ``por_codigo``: mapa ``codigo -> {factor_bloqueo, factor_retraso, complejidad}``.
          - ``complejidad_total``: suma ``C(G) = sum(c(v))``.
          - ``tiene_ciclos``: booleano indicando si el grafo contiene ciclos.
          - ``n_aristas``: cantidad de relaciones de prerrequisito válidas ``|E|``.
    """
    codigos = [str(c).strip().upper() for c in df_malla["codigo"].tolist()]
    conjunto = set(codigos)
    pre: dict[str, list[str]] = {c: [] for c in codigos}
    dep: dict[str, list[str]] = {c: [] for c in codigos}

    n_aristas = 0
    for row in df_malla.itertuples():
        cod = str(row.codigo).strip().upper()
        raw_pre = str(getattr(row, "prerrequisitos", "") or "")
        for token in dict.fromkeys(m.upper() for m in _RE_CODIGO_PREREQ.findall(raw_pre)):
            if token in conjunto and token != cod:
                pre[cod].append(token)
                dep[token].append(cod)
                n_aristas += 1

    # Orden topológico de Kahn (O(|V| + |E|)) para verificar aciclicidad y DP de caminos críticos
    grado_entrada = {c: len(pre[c]) for c in codigos}
    cola = [c for c in codigos if grado_entrada[c] == 0]
    orden: list[str] = []
    idx_q = 0
    while idx_q < len(cola):
        u = cola[idx_q]
        idx_q += 1
        orden.append(u)
        for v in dep[u]:
            grado_entrada[v] -= 1
            if grado_entrada[v] == 0:
                cola.append(v)

    tiene_ciclos = len(orden) != len(codigos)

    # Factor de bloqueo b(v): número de descendientes alcanzables desde v
    bloqueo: dict[str, int] = {}
    for nodo in codigos:
        visitados: set[str] = set()
        pila = list(dep[nodo])
        while pila:
            actual = pila.pop()
            if actual not in visitados:
                visitados.add(actual)
                pila.extend(dep[actual])
        bloqueo[nodo] = len(visitados)

    # Factor de retraso d(v): longitud del camino dirigido más largo que contiene a v
    if tiene_ciclos:
        retraso = {c: 1 for c in codigos}
    else:
        hasta = {c: 1 for c in codigos}
        for u in orden:
            for v in dep[u]:
                if hasta[u] + 1 > hasta[v]:
                    hasta[v] = hasta[u] + 1

        desde = {c: 1 for c in codigos}
        for u in reversed(orden):
            for v in dep[u]:
                if desde[v] + 1 > desde[u]:
                    desde[u] = desde[v] + 1

        retraso = {c: hasta[c] + desde[c] - 1 for c in codigos}

    por_codigo = {
        c: {
            "factor_bloqueo": bloqueo[c],
            "factor_retraso": retraso[c],
            "complejidad": bloqueo[c] + retraso[c],
        }
        for c in codigos
    }
    complejidad_total = sum(m["complejidad"] for m in por_codigo.values())
    return {
        "por_codigo": por_codigo,
        "complejidad_total": complejidad_total,
        "tiene_ciclos": tiene_ciclos,
        "n_aristas": n_aristas,
    }


# ─────────────────────────────────────────────────────────────────
# Procesamiento completo
# ─────────────────────────────────────────────────────────────────
def _num(v):
    """NaN → None para JSON."""
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else v


def procesar(path_malla, path_actas, df_malla=None, umbral_critico: float = 55) -> dict:
    """Orquesta la lectura, el cruce y el cálculo de métricas.

    `df_malla`: si se pasa (ya armado con malla_desde_catalogo), se usa tal cual y se ignora
    `path_malla`, para generar el análisis con una malla del catálogo de la Suite.

    Las asignaturas sin datos en las actas quedan con ``es_estimado=True`` (columna que
    conserva su nombre por compatibilidad: significa «sin dato real»), ``pct_aprob`` e
    ``indice_estres`` en NaN, y no entran en promedios, conteos ni en el ranking de e(v).
    """
    if df_malla is None:
        df_malla = leer_malla(path_malla)
    df_actas = leer_actas(path_actas)
    avisos = list(df_malla.attrs.get("avisos", [])) + list(df_actas.attrs.get("avisos", []))

    metricas_dag = calcular_metricas_grafo(df_malla)
    por_codigo = metricas_dag["por_codigo"]
    if metricas_dag["tiene_ciclos"]:
        avisos.append("Los prerrequisitos forman un ciclo: el factor de retraso d(v) no se puede calcular "
                      "y se dejó en 1. Revisa la columna de prerrequisitos.")

    df = df_malla.copy()
    df["_clave"] = df["codigo"].astype(str).str.strip().str.upper()
    df = df.merge(df_actas.rename(columns={"codigo": "_clave"}), on="_clave", how="left")

    sin_malla = sorted(set(df_actas["codigo"]) - set(df["_clave"]))
    if sin_malla:
        muestra = ", ".join(sin_malla[:8]) + ("…" if len(sin_malla) > 8 else "")
        avisos.append(f"{len(sin_malla)} código(s) de las actas no están en la malla y se ignoraron: {muestra}.")

    df["es_estimado"] = df["pct_aprob"].isna()
    df["fuente"] = df["fuente"].fillna("Sin datos en las actas")
    df["pct_aprob"] = df["pct_aprob"].astype(float)
    df["factor_bloqueo"] = [por_codigo[c]["factor_bloqueo"] for c in df["_clave"]]
    df["factor_retraso"] = [por_codigo[c]["factor_retraso"] for c in df["_clave"]]
    df["complejidad"] = [por_codigo[c]["complejidad"] for c in df["_clave"]]
    df["indice_estres"] = (df["complejidad"] * (100.0 - df["pct_aprob"]) / 100.0).round(2)
    df = df.drop(columns="_clave")

    df_real = df[~df["es_estimado"]]
    n_sin = int(df["es_estimado"].sum())
    if n_sin:
        avisos.append(f"{n_sin} de {len(df)} asignaturas no aparecen en las actas: se muestran como «sin dato» "
                      "y no entran en los cálculos.")
    n_criticas = int((df_real["pct_aprob"] < umbral_critico).sum())
    pct_prom = round(float(df_real["pct_aprob"].mean()), 1) if len(df_real) else 0

    ranking = [
        {"codigo": r.codigo, "nombre": r.nombre, "semestre": int(r.semestre), "pct": float(r.pct_aprob),
         "bloqueo": int(r.factor_bloqueo), "retraso": int(r.factor_retraso), "complejidad": int(r.complejidad),
         "estres": float(r.indice_estres)}
        for r in df_real.sort_values(["indice_estres", "complejidad", "codigo"],
                                     ascending=[False, False, True]).head(TOP_RANKING).itertuples()
    ]

    js_data = [
        {
            "sem":         int(r.semestre),
            "fila":        int(r.fila),
            "nombre":      str(r.nombre),
            "codigo":      str(r.codigo),
            "pct":         _num(round(r.pct_aprob, 1)) if not r.es_estimado else None,
            "area":        str(r.area),
            "creditos":    int(r.creditos),
            "prereq":      str(r.prerrequisitos),
            "fuente":      str(r.fuente),
            "estimado":    bool(r.es_estimado),
            "bloqueo":     int(r.factor_bloqueo),
            "retraso":     int(r.factor_retraso),
            "complejidad": int(r.complejidad),
            "estres":      None if r.es_estimado else float(r.indice_estres),
        }
        for r in df.itertuples()
    ]

    return {
        "df":                df,
        "js_data":           js_data,
        "ranking":           ranking,
        "avisos":            avisos,
        "n_asignaturas":     len(df),
        "n_con_datos":       int(len(df_real)),
        "n_criticas":        n_criticas,
        "pct_promedio":      pct_prom,
        "complejidad_total": metricas_dag["complejidad_total"],
        "tiene_ciclos":      metricas_dag["tiene_ciclos"],
        "n_aristas":         metricas_dag["n_aristas"],
    }


# ─────────────────────────────────────────────────────────────────
# Generación del reporte HTML (autocontenido: se ve igual embebido o descargado)
# ─────────────────────────────────────────────────────────────────
def _json_en_script(obj) -> str:
    """JSON seguro dentro de <script>: un nombre con «</script>» o «<!--» no puede cerrar el bloque."""
    return (json.dumps(obj, ensure_ascii=False)
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def generar_html(resultado: dict, carrera, periodo: str) -> str:
    """Genera el reporte HTML completo a partir del resultado de procesar().

    Todo texto que viene de los archivos o de la base se escapa: los nombres se pintan con
    textContent desde un JSON seguro y los del encabezado con html.escape.
    """
    e = html.escape
    datos = {
        "cursos": resultado["js_data"],
        "ranking": resultado["ranking"],
        "avisos": resultado.get("avisos", []),
        "umbrales": {"verde": carrera.umbral_verde, "amarillo": carrera.umbral_amarillo,
                     "naranjo": carrera.umbral_naranjo},
        "resumen": {k: resultado[k] for k in ("n_asignaturas", "n_con_datos", "pct_promedio", "complejidad_total",
                                              "n_aristas", "tiene_ciclos")},
    }
    sub = " · ".join(e(str(x)) for x in (carrera.codigo, carrera.campus, f"Período {periodo}") if x)
    reemplazos = {
        "__TITULO__": e(f"Estrés de malla — {carrera.nombre} · {periodo}"),
        "__CARRERA__": e(carrera.nombre),
        "__SUB__": sub,
        "__FECHA__": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "__DATOS__": _json_en_script(datos),
    }
    # Una sola pasada: un nombre que contenga «__DATOS__» no se vuelve a reemplazar
    return re.sub(r"__(TITULO|CARRERA|SUB|FECHA|DATOS)__", lambda m: reemplazos[m.group(0)], _PLANTILLA)


_PLANTILLA = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITULO__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap">
<style>
:root{
  --brand:#1D6B55;--brand-strong:#12392E;--brand-soft:#E7F1EC;--brand-line:#C6DDD2;
  --bg:#F6F6F2;--surface:#FFFFFF;--surface-2:#F4F4EF;--ink:#191B16;--ink-2:#5B5E56;--ink-3:#6B6E66;
  --line:#E2E2DC;--line-2:#ECECE6;
  --ok:#1F6B40;--ok-bg:#E9F6EE;--ok-bd:#A8D5B8;--ok-bar:#2A9D5C;
  --mod:#7A4F00;--mod-bg:#FBF3E1;--mod-bd:#EED39A;--mod-bar:#C98A1B;
  --alto:#8A3A10;--alto-bg:#FBEDE4;--alto-bd:#F0BE9C;--alto-bar:#DD6F2E;
  --crit:#8E2318;--crit-bg:#FAE9E6;--crit-bd:#EFAAA0;--crit-bar:#C73C2E;
  --font:"Hanken Grotesk","Segoe UI",system-ui,-apple-system,Roboto,Helvetica,Arial,sans-serif;
  --mono:"JetBrains Mono",ui-monospace,"Cascadia Mono",Consolas,monospace;
}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body{font-family:var(--font);background:var(--bg);color:var(--ink);font-size:14px;line-height:1.45;
  -webkit-font-smoothing:antialiased}
:where(a,button,select,input,[tabindex]):focus-visible{outline:2px solid var(--brand);outline-offset:2px}
.wrap{max-width:1440px;margin:0 auto;padding:20px 20px 40px}
header.top{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;align-items:flex-end;margin-bottom:16px}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--brand)}
h1{font-size:22px;font-weight:800;letter-spacing:-.01em;margin-top:2px}
.sub{color:var(--ink-2);font-size:13px;margin-top:2px}
.generado{color:var(--ink-3);font-size:12px}
h2{font-size:15px;font-weight:700;margin-bottom:4px}
.ayuda{color:var(--ink-2);font-size:12.5px;margin-bottom:12px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin-bottom:14px}
.avisos{list-style:none;background:#E8F0F9;border-radius:10px;padding:10px 14px;font-size:12.5px;margin-bottom:14px}
.avisos li+li{margin-top:3px}
.alerta{background:var(--crit-bg);color:var(--crit);border:1px solid var(--crit-bd);border-radius:10px;
  padding:10px 14px;font-size:13px;margin-bottom:14px}
.kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-bottom:14px}
@media(max-width:1000px){.kpis{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:560px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.kpi .l{font-size:12px;color:var(--ink-2);font-weight:600}
.kpi .v{font-size:26px;font-weight:800;letter-spacing:-.02em;margin-top:2px;font-variant-numeric:tabular-nums}
.kpi .s{font-size:11.5px;color:var(--ink-3)}
table{width:100%;border-collapse:collapse;font-size:13px}
th{font-size:11px;font-weight:700;color:var(--ink-2);text-transform:uppercase;letter-spacing:.04em;text-align:left;
  padding:8px 10px;border-bottom:1px solid var(--line)}
td{padding:9px 10px;border-bottom:1px solid var(--line-2);vertical-align:middle}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
tr:last-child td{border-bottom:none}
.tabla-scroll{overflow-x:auto}
.cod{font-family:var(--mono);font-size:11.5px;color:var(--ink-2)}
.ebar{display:flex;align-items:center;gap:8px;min-width:140px}
.ebar span{font-weight:700;width:42px;text-align:right;font-variant-numeric:tabular-nums}
.ebar i{display:block;height:8px;border-radius:4px;background:var(--crit-bar)}
.ebar b{flex:1;height:8px;border-radius:4px;background:var(--surface-2);overflow:hidden;display:block}
.pill{display:inline-block;font-size:11.5px;font-weight:700;padding:2px 8px;border-radius:99px}
.controles{display:flex;gap:10px 18px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:99px;padding:2px;background:var(--surface-2)}
.seg button{border:0;background:transparent;font:inherit;font-size:12.5px;font-weight:600;color:var(--ink-2);
  padding:5px 12px;border-radius:99px;cursor:pointer}
.seg button[aria-pressed=true]{background:var(--surface);color:var(--brand-strong);box-shadow:0 1px 2px rgba(0,0,0,.08)}
label.ctl{font-size:12.5px;color:var(--ink-2);display:inline-flex;align-items:center;gap:6px}
select{font:inherit;font-size:12.5px;padding:5px 8px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--ink)}
.leyenda{display:flex;gap:6px 14px;flex-wrap:wrap;font-size:12px;color:var(--ink-2);margin-bottom:10px}
.leyenda span{display:inline-flex;align-items:center;gap:5px}
.leyenda i{width:12px;height:12px;border-radius:3px;border:1px solid;display:inline-block}
.malla-zona{display:grid;grid-template-columns:minmax(0,1fr) 280px;gap:14px;align-items:start}
@media(max-width:900px){.malla-zona{grid-template-columns:1fr}}
.malla{overflow-x:auto;padding-bottom:4px}
.cols{display:grid;gap:6px;grid-auto-flow:column;grid-auto-columns:minmax(108px,1fr)}
.col h3{font-size:11.5px;font-weight:700;color:var(--ink-2);text-align:center;padding:2px 0 6px;
  border-bottom:2px solid var(--line);margin-bottom:6px}
.col h3 small{display:block;font-weight:500;color:var(--ink-3)}
.cel{display:flex;flex-direction:column;justify-content:space-between;width:100%;min-height:70px;text-align:left;
  font:inherit;border:1px solid;border-radius:8px;padding:6px 7px;margin-bottom:6px;cursor:pointer;
  transition:transform .1s,box-shadow .1s}
.cel:hover{transform:translateY(-1px);box-shadow:0 3px 10px rgba(0,0,0,.10)}
.cel[aria-pressed=true]{outline:2px solid var(--brand-strong);outline-offset:1px}
.cel.tenue{opacity:.18}
.cel .nm{font-size:11.5px;font-weight:700;line-height:1.25}
.cel .cd{font-family:var(--mono);font-size:10.5px;opacity:.85}
.cel .vl{font-size:13px;font-weight:800;margin-top:4px;font-variant-numeric:tabular-nums}
.cel.sin{background:var(--surface-2);color:var(--ink-2);border-style:dashed;border-color:#C9C9C2}
.detalle{position:sticky;top:12px}
.detalle dl{display:grid;grid-template-columns:auto 1fr;gap:6px 12px;font-size:13px;margin-top:8px}
.detalle dt{color:var(--ink-2)}
.detalle dd{font-weight:600;text-align:right;font-variant-numeric:tabular-nums}
.detalle .vacio{color:var(--ink-3);font-size:13px}
.sems{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 24px}
@media(max-width:640px){.sems{grid-template-columns:1fr}}
.sem{display:grid;grid-template-columns:88px 1fr 48px;gap:8px;align-items:center;font-size:12.5px}
.sem .b{height:10px;background:var(--surface-2);border-radius:5px;overflow:hidden}
.sem .b i{display:block;height:100%;border-radius:5px}
.sem .p{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}
.metodo{font-size:12px;color:var(--ink-2)}
.metodo p+p{margin-top:4px}
footer{text-align:center;color:var(--ink-3);font-size:11.5px;margin-top:18px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (prefers-reduced-motion: reduce){*{transition:none!important}}
@media print{.controles,.detalle{display:none}.malla-zona{grid-template-columns:1fr}body{background:#fff}}
</style>
</head>
<body>
<main class="wrap" id="contenido">
  <header class="top">
    <div>
      <div class="eyebrow">Estrés de malla · SIGA-DSS</div>
      <h1>__CARRERA__</h1>
      <div class="sub">__SUB__</div>
    </div>
    <div class="generado">Generado el __FECHA__</div>
  </header>

  <ul class="avisos" id="avisos" hidden aria-label="Cómo se leyeron los archivos"></ul>
  <div class="alerta" id="alerta" role="note" hidden></div>
  <section class="kpis" id="kpis" aria-label="Resumen"></section>

  <section class="card" aria-labelledby="t-ranking">
    <h2 id="t-ranking">Dónde intervenir primero: índice de estrés e(v)</h2>
    <p class="ayuda">e(v) = c(v) × reprobación. Combina cuánto bloquea la asignatura en la malla
      (complejidad c(v) = bloqueo b(v) + retraso d(v)) con cuántos estudiantes la reprueban.
      Solo incluye asignaturas con datos en las actas.</p>
    <div class="tabla-scroll" tabindex="0" role="region" aria-label="Ranking del índice de estrés">
      <table>
        <thead><tr><th class="n">#</th><th>Asignatura</th><th class="n">Sem.</th><th class="n">Aprobación</th>
          <th class="n" title="Factor de bloqueo">b(v)</th><th class="n" title="Factor de retraso">d(v)</th>
          <th class="n" title="Complejidad">c(v)</th><th>Índice e(v)</th></tr></thead>
        <tbody id="ranking"></tbody>
      </table>
    </div>
  </section>

  <section class="card" aria-labelledby="t-malla">
    <h2 id="t-malla">Malla</h2>
    <p class="ayuda">Elige una asignatura para ver su detalle. Las grises no aparecen en las actas.</p>
    <div class="controles">
      <div class="seg" role="group" aria-label="Colorear por">
        <button type="button" data-modo="aprob" aria-pressed="true">Aprobación</button>
        <button type="button" data-modo="estres" aria-pressed="false">Índice de estrés</button>
      </div>
      <label class="ctl">Área <select id="f-area"><option value="">Todas</option></select></label>
      <label class="ctl"><input type="checkbox" id="f-datos"> Solo con datos</label>
    </div>
    <div class="leyenda" id="leyenda"></div>
    <div class="malla-zona">
      <div class="malla" tabindex="0" role="region" aria-label="Malla por semestre"><div class="cols" id="cols"></div></div>
      <aside class="card detalle" id="detalle" aria-live="polite">
        <h2>Detalle</h2>
        <p class="vacio">Selecciona una asignatura de la malla o del ranking.</p>
      </aside>
    </div>
  </section>

  <section class="card" aria-labelledby="t-sem">
    <h2 id="t-sem">Aprobación promedio por semestre</h2>
    <p class="ayuda">Promedio de las asignaturas con datos de cada semestre.</p>
    <div class="sems" id="sems"></div>
  </section>

  <section class="card metodo" aria-labelledby="t-met">
    <h2 id="t-met">Cómo se calcula</h2>
    <p><strong>Bloqueo b(v)</strong>: asignaturas que dependen de v (directa o indirectamente).
      <strong>Retraso d(v)</strong>: largo de la cadena de prerrequisitos más larga que pasa por v.
      <strong>Complejidad</strong> c(v) = b(v) + d(v); C(G) es la suma de toda la malla (Heileman et al., 2018).</p>
    <p><strong>Aprobación</strong>: 100 − % de reprobación de las actas (promedio de los dos períodos más
      recientes cuando hay dos). <strong>e(v)</strong> = c(v) × (1 − aprobación/100).</p>
  </section>
  <footer>__CARRERA__ · SIGA-DSS · __FECHA__</footer>
</main>
<script>
const D = __DATOS__;
const U = D.umbrales, C = D.cursos, R = D.resumen;
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...hijos) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === 'class') n.className = v; else if (k === 'text') n.textContent = v;
    else if (k === 'style') n.style.cssText = v; else n.setAttribute(k, v);
  }
  hijos.flat().forEach(h => n.append(h));
  return n;
};
const fmt = (v, d = 1) => v == null ? '—' : Number(v).toLocaleString('es-CL', {minimumFractionDigits: d, maximumFractionDigits: d});
const NIV = {
  ok:   {bg:'var(--ok-bg)',   tx:'var(--ok)',   bd:'var(--ok-bd)',   bar:'var(--ok-bar)'},
  mod:  {bg:'var(--mod-bg)',  tx:'var(--mod)',  bd:'var(--mod-bd)',  bar:'var(--mod-bar)'},
  alto: {bg:'var(--alto-bg)', tx:'var(--alto)', bd:'var(--alto-bd)', bar:'var(--alto-bar)'},
  crit: {bg:'var(--crit-bg)', tx:'var(--crit)', bd:'var(--crit-bd)', bar:'var(--crit-bar)'},
};
const nivelAprob = p => p >= U.verde ? 'ok' : p >= U.amarillo ? 'mod' : p >= U.naranjo ? 'alto' : 'crit';
const RIESGO = {ok:'Sin riesgo', mod:'Moderado', alto:'Alto', crit:'Crítico'};
const conDatos = C.filter(c => !c.estimado);
const maxE = Math.max(0, ...conDatos.map(c => c.estres));
// e(v) por tramos relativos al máximo de esta malla
const cortesE = [0.1, 0.3, 0.6].map(f => +(maxE * f).toFixed(2));
const nivelEstres = e => maxE <= 0 || e <= 0 ? 'ok' : e >= cortesE[2] ? 'crit' : e >= cortesE[1] ? 'alto' : e >= cortesE[0] ? 'mod' : 'ok';
let modo = 'aprob', elegido = null;

// Avisos y alerta de criticidad
if (D.avisos.length) { const ul = $('#avisos'); D.avisos.forEach(a => ul.append(el('li', {text: a}))); ul.hidden = false; }
const criticas = conDatos.filter(c => c.pct < U.amarillo).sort((a, b) => a.pct - b.pct);
if (criticas.length) {
  const a = $('#alerta'); a.hidden = false;
  a.append(el('strong', {text: `${criticas.length} asignatura(s) con aprobación bajo ${U.amarillo}%: `}),
    criticas.map(c => `${c.nombre} (${fmt(c.pct)}%)`).join(' · '));
}

// KPIs
const kpi = (l, v, s, color) => el('div', {class: 'kpi'}, el('div', {class: 'l', text: l}),
  el('div', {class: 'v', text: v, style: color ? `color:${color}` : ''}), el('div', {class: 's', text: s}));
$('#kpis').append(
  kpi('Aprobación promedio', conDatos.length ? fmt(R.pct_promedio) + '%' : '—', 'asignaturas con datos'),
  kpi('Críticas', String(conDatos.filter(c => c.pct < U.naranjo).length), `aprobación < ${U.naranjo}%`, 'var(--crit)'),
  kpi('En riesgo', String(criticas.length), `aprobación < ${U.amarillo}%`, 'var(--alto)'),
  kpi('Complejidad C(G)', String(R.complejidad_total), `${R.n_aristas} relaciones de prerrequisito`),
  kpi('Cobertura de actas', `${R.n_con_datos}/${R.n_asignaturas}`, 'asignaturas con datos reales'),
);

// Ranking e(v)
const tb = $('#ranking');
if (!D.ranking.length) tb.append(el('tr', {}, el('td', {colspan: '8', text: 'Ninguna asignatura de la malla aparece en las actas.'})));
D.ranking.forEach((r, i) => {
  const n = NIV[nivelAprob(r.pct)];
  const ancho = maxE ? Math.max(3, r.estres / maxE * 100) : 0;
  const nombre = el('button', {type: 'button', class: 'linkish', style: 'border:0;background:none;font:inherit;font-weight:700;color:var(--ink);cursor:pointer;text-align:left;padding:0'});
  nombre.textContent = r.nombre;
  nombre.addEventListener('click', () => seleccionar(r.codigo, true));
  tb.append(el('tr', {},
    el('td', {class: 'n', text: String(i + 1)}),
    el('td', {}, nombre, el('div', {class: 'cod', text: r.codigo})),
    el('td', {class: 'n', text: String(r.semestre)}),
    el('td', {class: 'n'}, el('span', {class: 'pill', text: fmt(r.pct) + '%', style: `background:${n.bg};color:${n.tx}`})),
    el('td', {class: 'n', text: String(r.bloqueo)}),
    el('td', {class: 'n', text: String(r.retraso)}),
    el('td', {class: 'n', text: String(r.complejidad)}),
    el('td', {}, el('div', {class: 'ebar'}, el('span', {text: fmt(r.estres, 2)}),
      el('b', {}, el('i', {style: `width:${ancho}%`})))),
  ));
});

// Filtros y leyenda
const areas = [...new Set(C.map(c => c.area))].sort();
areas.forEach(a => $('#f-area').append(el('option', {value: a, text: a})));
function leyenda() {
  const L = $('#leyenda'); L.replaceChildren();
  const it = (niv, txt) => el('span', {}, el('i', {style: `background:${NIV[niv].bg};border-color:${NIV[niv].bd}`}), txt);
  if (modo === 'aprob') {
    L.append(it('ok', `≥ ${U.verde}% sin riesgo`), it('mod', `${U.amarillo}–${U.verde}% moderado`),
      it('alto', `${U.naranjo}–${U.amarillo}% alto`), it('crit', `< ${U.naranjo}% crítico`));
  } else {
    L.append(it('ok', `e(v) < ${fmt(cortesE[0], 2)}`), it('mod', `${fmt(cortesE[0], 2)}–${fmt(cortesE[1], 2)}`),
      it('alto', `${fmt(cortesE[1], 2)}–${fmt(cortesE[2], 2)}`), it('crit', `≥ ${fmt(cortesE[2], 2)} (máx. ${fmt(maxE, 2)})`));
  }
  L.append(el('span', {}, el('i', {style: 'background:var(--surface-2);border-color:#C9C9C2;border-style:dashed'}), 'sin dato'));
}

// Malla por semestre
const nSem = Math.max(...C.map(c => c.sem));
const botones = new Map();
function pintarMalla() {
  const cont = $('#cols'); cont.replaceChildren(); botones.clear();
  for (let s = 1; s <= nSem; s++) {
    const delSem = C.filter(c => c.sem === s).sort((a, b) => a.fila - b.fila);
    const col = el('div', {class: 'col'}, el('h3', {}, `S${s}`, el('small', {text: `Semestre ${s}`})));
    delSem.forEach(c => {
      const b = el('button', {type: 'button', class: 'cel', 'aria-pressed': String(elegido === c.codigo)});
      let valor;
      if (c.estimado) { b.classList.add('sin'); valor = 'sin dato'; }
      else {
        const n = NIV[modo === 'aprob' ? nivelAprob(c.pct) : nivelEstres(c.estres)];
        b.style.cssText = `background:${n.bg};color:${n.tx};border-color:${n.bd}`;
        valor = modo === 'aprob' ? fmt(c.pct) + '%' : 'e = ' + fmt(c.estres, 2);
      }
      b.append(el('div', {}, el('div', {class: 'nm', text: c.nombre}), el('div', {class: 'cd', text: c.codigo})),
        el('div', {class: 'vl', text: valor}));
      b.setAttribute('aria-label', `${c.nombre}, ${c.codigo}, ${c.estimado ? 'sin dato en las actas' : modo === 'aprob' ? 'aprobación ' + fmt(c.pct) + ' por ciento' : 'índice de estrés ' + fmt(c.estres, 2)}`);
      b.addEventListener('click', () => seleccionar(c.codigo));
      botones.set(c.codigo, b);
      col.append(b);
    });
    cont.append(col);
  }
  filtrar();
}
function filtrar() {
  const area = $('#f-area').value, soloDatos = $('#f-datos').checked;
  C.forEach(c => { const b = botones.get(c.codigo); if (b) b.classList.toggle('tenue', (area && c.area !== area) || (soloDatos && c.estimado)); });
}
function seleccionar(codigo, desplazar) {
  elegido = codigo;
  botones.forEach((b, k) => b.setAttribute('aria-pressed', String(k === codigo)));
  const c = C.find(x => x.codigo === codigo); if (!c) return;
  if (desplazar) botones.get(codigo)?.scrollIntoView({block: 'nearest', inline: 'center', behavior: 'smooth'});
  const det = $('#detalle'); det.replaceChildren(el('h2', {text: c.nombre}), el('div', {class: 'cod', text: c.codigo}));
  const filas = [
    ['Semestre', `${c.sem}°`], ['Área', c.area], ['Créditos', String(c.creditos)],
    ['Aprobación', c.estimado ? 'sin dato' : fmt(c.pct) + '%'],
    ['Reprobación', c.estimado ? '—' : fmt(100 - c.pct) + '%'],
    ['Riesgo', c.estimado ? '—' : RIESGO[nivelAprob(c.pct)]],
    ['Bloqueo b(v)', String(c.bloqueo)], ['Retraso d(v)', String(c.retraso)],
    ['Complejidad c(v)', String(c.complejidad)], ['Índice e(v)', c.estimado ? '—' : fmt(c.estres, 2)],
    ['Prerrequisitos', c.prereq], ['Fuente', c.fuente],
  ];
  det.append(el('dl', {}, filas.flatMap(([k, v]) => [el('dt', {text: k}), el('dd', {text: v})])));
  // En pantallas angostas el detalle queda bajo la malla: se lleva a la vista
  if (!desplazar && matchMedia('(max-width: 900px)').matches) det.scrollIntoView({block: 'start', behavior: 'smooth'});
}
document.querySelectorAll('.seg button').forEach(b => b.addEventListener('click', () => {
  modo = b.dataset.modo;
  document.querySelectorAll('.seg button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  leyenda(); pintarMalla();
}));
$('#f-area').addEventListener('change', filtrar);
$('#f-datos').addEventListener('change', filtrar);
leyenda(); pintarMalla();

// Promedio por semestre
for (let s = 1; s <= nSem; s++) {
  const sd = conDatos.filter(c => c.sem === s);
  const fila = el('div', {class: 'sem'}, el('span', {text: `Semestre ${s}`}));
  if (!sd.length) { fila.append(el('div', {class: 'b'}), el('span', {class: 'p', text: '—', style: 'color:var(--ink-3)'})); }
  else {
    const av = sd.reduce((a, b) => a + b.pct, 0) / sd.length, n = NIV[nivelAprob(av)];
    fila.append(el('div', {class: 'b', role: 'img', 'aria-label': `${fmt(av, 0)} por ciento`}, el('i', {style: `width:${av}%;background:${n.bar}`})),
      el('span', {class: 'p', text: fmt(av, 0) + '%', style: `color:${n.tx}`}));
  }
  $('#sems').append(fila);
}
</script>
</body>
</html>"""
