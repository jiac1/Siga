# Formatos de archivo por app

Documentado directamente desde el código de cada app (parseo de columnas),
no supuesto. Útil para armar los archivos de prueba y para la guía de uso
que verá el personal de Servicio al Estudiante.

---

## Generador de Horarios

Dos archivos `.xlsx`, ambos elegidos/arrastrados en su propia zona de carga.

### 1. Archivo de datos (obligatorio) — "Detalle de docentes por NRC"

Acepta **dos formatos** (los detecta automáticamente, escaneando las primeras
60 filas de cada hoja en busca del encabezado):

**a) Formato canónico** — una hoja cuya fila de encabezados ya trae, literal:
`CURSO`, `NRC`, `HORARIO` (más las columnas que se necesiten).

**b) Export "Programación Académica" de Banner/Syaproa** — el archivo tal
como lo entrega el sistema de la universidad, con filas de metadata arriba de
la tabla real. La fila de encabezado debe contener una de estas combinaciones:

- `CÓDIGO` (o `CODIGO`) + `NRC` + `HORARIO` + `TIPO ACTIVIDAD`
- `MATERIA` + `CURSO` + `NRC` + `HORARIO` + `TIPO ACTIVIDAD`

Columnas adicionales que reconoce si están presentes (opcionales):
`SECCIÓN`/`SECCION`, `NOMBRE PROFESOR`, `RUT PROFESOR`/`RUT`, `SALA`,
`EDIFICIO`, `VACANTES`, `INSCRITOS`, `RESTRIC. COD.PROGRAMA`,
`NOMBRE ASIGNATURA`, `FECHA INICIO`, `FECHA FIN`.

### 2. Malla curricular (opcional — solo para filtrar por semestre)

También acepta dos formatos:

- **Nuevo:** bloques de semestre en la primera columna, con encabezado tipo
  `"2210-1SEM - 1SEM-ING CIVIL INFORMÁTICA"` seguido de las filas de curso de
  ese semestre.
- **Antiguo:** una fila de encabezado con columnas `SEMESTRE` y
  `CODIGO`/`CÓDIGO`.

---

## Mapa de Calor de Salas

Lee **la misma programación que el Generador de Horarios**: no hay que
preparar un archivo distinto.

### 1. Programación (obligatoria) — `.xlsx`

- El encabezado se busca en las **primeras 60 filas de cada hoja** (sirve el
  export de Banner/Syaproa con filas de título arriba, o una planilla propia).
- Columnas reconocidas, sin importar mayúsculas ni tildes:
  - **`Horario`** (obligatoria): por ejemplo `.Lu 0830 - 1010` o `Lu 08:30-10:10 Mi 10:20-12:00`.
  - **`Edificio`** (obligatoria).
  - **`Sala`** (obligatoria).
  - `Capacidad Sala` / `Capacidad` (opcional). Sin capacidad, la sala no se puede filtrar por capacidad.
- Cada celda puede traer varios valores separados por `/`, que se alinean por posición.
- Plantilla: `/mapa-calor/plantillas/programacion.xlsx`.

### 2. Inventario de salas (opcional) — `.xlsx`

Columnas `Edificio`, `Sala` y `Capacidad`, más `Tipo sala` si se quiere. Puede
ser **una hoja más del mismo libro** o un archivo aparte. Con el inventario:

- aparecen las salas sin clases, libres todo el período;
- la capacidad del inventario reemplaza a la declarada en la programación.

Plantilla: `/mapa-calor/plantillas/inventario.xlsx`.

### Salida

Muestra el mapa por edificio, las salas libres por módulo (filtrables por
capacidad mínima y edificio) y el índice de ocupación, y entrega un Excel con
el reporte. En la Suite, el análisis queda además en la cuenta del usuario
(`espacio/estado/mapa-calor/ultimo`). Para cada sala se guarda una máscara de
20 bits por día con los módulos ocupados. De ahí lo toman otras apps, como
Fechas de Exámenes.

---

## Estrés de Malla (MallaIQ)

Dos archivos `.xlsx` por análisis: **`malla.xlsx`** y **`actas.xlsx`**.

### malla.xlsx (primera hoja)

| Posición | Contenido |
|---|---|
| Fila 0 | Encabezados |
| Columna 0 | Semestre (ej. "1° Semestre") |
| Columna 1 | Código de la asignatura |
| Columna 2 | Nombre de la asignatura |
| Columna 9 | Créditos UNAB |
| Columna 10 | Prerrequisitos |

### actas.xlsx (primera hoja)

| Posición | Contenido |
|---|---|
| Fila 0 | Título general (se ignora) |
| Fila 1 | Subtítulo (se ignora) |
| Fila 2 | Encabezados reales |
| Columnas | Una por periodo, con nombre `%reprobación 202510`, `%reprobación 202410`, etc. |

---

## Convalidación con IA *(pendiente — formato ya definido en el frontend, falta el backend de IA)*

Dos cargas, ambas en **PDF** (no Excel):

1. **Certificado de notas / concentración de notas** — un solo PDF, de la
   universidad de origen del estudiante. Se usa para verificar qué
   asignaturas aprobó y con qué nota.
2. **Programas de las asignaturas cursadas** — uno o varios PDF: puede ser
   un PDF por ramo, o un único PDF que contenga todos los programas
   (la app los segmenta automáticamente).

---

## Resumen rápido

| App | Archivo(s) | Formato |
|---|---|---|
| Generador de Horarios | Datos (oblig.) + Malla (opcional) | `.xlsx` × 2 |
| Mapa de Calor | Programación (oblig.) + inventario de salas (opcional) | `.xlsx`, encabezado detectado |
| Estrés de Malla | `malla.xlsx` + `actas.xlsx` | `.xlsx` × 2, columnas por posición |
| Convalidación con IA | Certificado + programas | `.pdf` × N |
