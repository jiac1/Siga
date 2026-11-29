// ============================================================
// CONFIG
// ============================================================
// Colores de texto por asignatura: todos con contraste ≥ 4,5:1 sobre blanco y sobre
// el resaltado de búsqueda (WCAG AA). Los colores puros anteriores (#FF9900, #00CED1…)
// eran ilegibles en la grilla.
const COLOR_PALETTE = [
  "#B3261E","#1A56A6","#1F6B40","#9A4A00","#6B2FA0","#00696B",
  "#7A4419","#283593","#A0153E","#2E6B1F","#AD1457","#455A64",
  "#B33A00","#00695C","#4A148C","#6D4C41","#0B6E99","#8A5A00",
  "#C2185B","#37474F","#5E35B1","#00796B","#8E2318","#3949AB"
];
// La grilla de módulos vive en el motor (uctp-solver.js), que también sabe qué módulos
// se cruzan en la hora real.
const MODULOS_HORARIOS = window.SuiteUCTP.MODULOS_HORARIOS;
const DIAS = ["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado"];
const DIAS_COL = {LUNES:"Lunes",MARTES:"Martes",MIERCOLES:"Miércoles",JUEVES:"Jueves",VIERNES:"Viernes",SABADO:"Sábado"};
const HORARIO_RE = /\.?\s*(Lu|Lun|Lunes|Ma|Mar|Martes|Mi|Mie|Mié|Miercoles|Miércoles|Ju|Jue|Jueves|Vi|Vie|Viernes|Sa|Sab|Sábado)\s+(\d{1,2})\s*-\s*(\d{1,2})/gi;
// Formato "Programación Académica" (Banner/syaproa): horas de reloj de 3-4 dígitos, p.ej. ".Ju 0830 - 1200"
const HORARIO_CLOCK_RE = /\.?\s*(Lu|Lun|Lunes|Ma|Mar|Martes|Mi|Mie|Mié|Miercoles|Miércoles|Ju|Jue|Jueves|Vi|Vie|Viernes|Sa|Sab|Sábado)\s+(\d{3,4})\s*-\s*(\d{3,4})/gi;
const MODULOS_RANGOS_MIN = window.SuiteUCTP.MODULOS_MIN;
function hhmmAMinutos(s){
  s = String(s||"").trim();
  if(!/^\d{3,4}$/.test(s)) return null;
  s = s.padStart(4,"0");
  const h = parseInt(s.slice(0,2),10), m = parseInt(s.slice(2),10);
  if(isNaN(h)||isNaN(m)) return null;
  return h*60+m;
}
// Módulos que caben en un rango de reloj. Las familias diurna (M1–M14) y vespertina
// (M15–M20) se superponen entre 18:35 y 21:10, así que un bloque se asigna a UNA sola
// familia: la que cubre más minutos del rango (empate: la que parte más cerca de la hora
// de inicio). Antes ".Lu 1900 - 2030" quedaba en M13 y en M15–M16 a la vez.
function modulosEnRangoHorario(iniMin, finMin){
  const TOL = 6; // minutos de tolerancia para pequeños desajustes de horario
  const familia = (desde, hasta)=>{
    const mods = [];
    for(let k=desde;k<=hasta;k++){
      const r = MODULOS_RANGOS_MIN[k];
      if(r.ini >= iniMin - TOL && r.fin <= finMin + TOL) mods.push(k);
    }
    const cubre = mods.reduce((s,k)=>s + MODULOS_RANGOS_MIN[k].fin - MODULOS_RANGOS_MIN[k].ini, 0);
    const desfase = mods.length ? Math.abs(MODULOS_RANGOS_MIN[mods[0]].ini - iniMin) : Infinity;
    return {mods, cubre, desfase};
  };
  const d = familia(1,14), v = familia(15,20);
  if(!v.mods.length) return d.mods;
  if(!d.mods.length) return v.mods;
  if(v.cubre !== d.cubre) return v.cubre > d.cubre ? v.mods : d.mods;
  return v.desfase < d.desfase ? v.mods : d.mods;
}

function dayKey(tok){
  const t = tok.toLowerCase().slice(0,2);
  return ({lu:"Lunes",ma:"Martes",mi:"Miércoles",ju:"Jueves",vi:"Viernes",sa:"Sábado"})[t] || null;
}
function tipoActividad(v){
  const u = String(v||"").toUpperCase();
  if(u.includes("TEO")) return "TEO";
  if(u.includes("TAL")) return "TAL";
  if(u.includes("LAB")) return "LAB";
  if(u.includes("AYU")) return "AYU";
  if(u.includes("APOYO")||u.includes("APD")) return "APD";
  if(u.includes("PRACTICA")||u.includes("PRÁCTICA")||u.includes("PRA")) return "PRA";
  if(u.includes("TERRENO")) return "TER";
  if(u.includes("TEA")) return "TEA";
  return u.slice(0,3) || "TEO";
}
// Nombre completo -> "Primer nombre + Primer apellido", en formato Título.
// Convención chilena: los últimos 2 tokens son apellidos (paterno/materno) y
// todo lo anterior son nombres; se descarta el 2° nombre y el 2° apellido.
// Con 2 tokens se asume "nombre apellido" tal cual; con 1, se deja igual.
function tituloPalabra(w){
  return w.toLowerCase().replace(/(^|[-'])\p{L}/gu, m=>m.toUpperCase());
}
function abreviarProf(nombre){
  if(!nombre) return "";
  const p = String(nombre).trim().split(/\s+/).filter(Boolean);
  if(!p.length) return "";
  if(p.length===1) return tituloPalabra(p[0]);
  const primerNombre   = p[0];
  const primerApellido = p.length>=3 ? p[p.length-2] : p[p.length-1];
  return tituloPalabra(primerNombre) + " " + tituloPalabra(primerApellido);
}
// Formatea un RUT chileno (solo dígitos, con o sin dígito verificador incluido
// al final) como NN.NNN.NNN-D.
function formatRut(v){
  const s = String(v==null?"":v).replace(/[^0-9kK]/g,"");
  if(s.length<2) return "";
  const dv = s.slice(-1).toUpperCase();
  const body = s.slice(0,-1).replace(/\B(?=(\d{3})+(?!\d))/g,".");
  return body + "-" + dv;
}
const norm = s => String(s==null?"":s).replace(/\s+/g,"").toUpperCase();
const progTokens = v => String(v==null?"":v).split("/").map(t=>t.trim().toUpperCase()).filter(Boolean);

// ============================================================
// ESTADO
// ============================================================
let DATA_ROWS = null;     // filas crudas del archivo de datos (objetos)
let MALLA = null;         // { codigo -> semestreInt }
let PROG_AUTO = null;     // programa detectado del nombre de la malla
let COLOR_MAP = {};       // codigoCurso -> color (consistente)
let GLOSA = [];           // [{code, nombre, sem}] de la selección actual
let TABS = [];            // [{name, grid}]
let activeTab = 0;
let RESUMEN_VAC = [];      // [{code, nombre, sem, vac}] de la última generación (para exportar)
let RESUMEN_SECCIONES = []; // [{codigo, nombre, rutProf, nombreProf, horario}] por NRC, de la última generación (para exportar)

// ============================================================
// PARSEO DE ARCHIVOS
// ============================================================
function sheetToObjects(ws){
  // raw:true -> usa el valor real de cada celda (v), no el texto formateado (w).
  // Evita que columnas numéricas como CUPOS (o módulos DESDE/HASTA) salgan como
  // fechas cacheadas tipo "20/01/1900" cuando el export las formatea como fecha serial.
  return XLSX.utils.sheet_to_json(ws, {defval:"", raw:true});
}

// Convierte una celda de fecha (serial de Excel, texto o Date) a ISO "YYYY-MM-DD".
function serialToISO(v){
  if(v==null || v==="") return "";
  if(v instanceof Date){
    const y=v.getFullYear(), m=String(v.getMonth()+1).padStart(2,"0"), d=String(v.getDate()).padStart(2,"0");
    return `${y}-${m}-${d}`;
  }
  const n = Number(v);
  if(!isNaN(n) && n>0){
    try{
      const d = XLSX.SSF.parse_date_code(n);
      if(d) return `${d.y}-${String(d.m).padStart(2,"0")}-${String(d.d).padStart(2,"0")}`;
    }catch(e){ /* sigue abajo */ }
  }
  return String(v).trim();
}
// Formatea "YYYY-MM-DD" -> "DD-MM" para mostrar en el selector.
function fmtDDMM(iso){
  if(!iso) return "?";
  const p = iso.split("-");
  return p.length===3 ? `${p[2]}-${p[1]}` : iso;
}
// Clave única de rango de fechas de una fila (combinación Fecha Inicio/Fecha Fin).
function rangoKeyDe(r){ return (r.FECHA_INICIO||"") + "|" + (r.FECHA_FIN||""); }

function idxCol(hdrNorm, names){
  for(const n of names){ const i = hdrNorm.indexOf(n); if(i>=0) return i; }
  return -1;
}

// Busca, dentro de las primeras filas de una hoja, una fila de encabezados que
// contenga TODAS las columnas de alguno de los conjuntos requeridos.
function detectarFilaEncabezado(aoa, requiredSets){
  const maxScan = Math.min(aoa.length, 60);
  for(let i=0;i<maxScan;i++){
    const row = aoa[i]||[];
    const hdrNorm = row.map(x=>String(x||"").trim().toUpperCase());
    for(const req of requiredSets){
      if(req.every(col=>hdrNorm.includes(col))) return {rowIdx:i, hdrNorm};
    }
  }
  return null;
}

// Convierte filas del export "Programación Académica" (Banner/syaproa, con
// metadatos arriba de la tabla real) al esquema interno CURSO/NRC/HORARIO/etc.
// Soporta dos variantes de encabezado:
//   a) con columna "Código" ya combinada (p.ej. "ACAD101")
//   b) con "Materia" + "Curso" por separado (p.ej. "ACAD" + "101"), que hay
//      que concatenar para formar el código
function filasDesdeProgramacionAcademica(aoa, found){
  const {rowIdx, hdrNorm} = found;
  const iCodigo     = idxCol(hdrNorm, ["CÓDIGO","CODIGO"]);
  const iMateria    = idxCol(hdrNorm, ["MATERIA"]);
  const iCurso      = idxCol(hdrNorm, ["CURSO"]);
  const iSeccion    = idxCol(hdrNorm, ["SECCIÓN","SECCION"]);
  const iNRC        = idxCol(hdrNorm, ["NRC"]);
  const iHorario    = idxCol(hdrNorm, ["HORARIO"]);
  const iTipoAct    = idxCol(hdrNorm, ["TIPO ACTIVIDAD"]);
  const iProf       = idxCol(hdrNorm, ["NOMBRE PROFESOR"]);
  const iRut        = idxCol(hdrNorm, ["RUT PROFESOR","RUT"]);
  const iSala       = idxCol(hdrNorm, ["SALA"]);
  const iEdificio   = idxCol(hdrNorm, ["EDIFICIO"]);
  const iVacantes   = idxCol(hdrNorm, ["VACANTES"]);
  const iInscritos  = idxCol(hdrNorm, ["INSCRITOS"]);
  const iRestric    = idxCol(hdrNorm, ["RESTRIC. COD.PROGRAMA","RESTRIC COD PROGRAMA","RESTRIC. COD. PROGRAMA","RESTRIC.COD.PROGRAMA"]);
  const iNombreAsig = idxCol(hdrNorm, ["NOMBRE ASIGNATURA"]);
  const iFechaIni   = idxCol(hdrNorm, ["FECHA INICIO"]);
  const iFechaFin   = idxCol(hdrNorm, ["FECHA FIN"]);
  if(iNRC<0 || iHorario<0 || (iCodigo<0 && (iMateria<0 || iCurso<0))){
    throw new Error("Formato Programación Académica: faltan columnas clave (Código, o Materia+Curso / NRC / Horario).");
  }
  const out = [];
  for(let r=rowIdx+1; r<aoa.length; r++){
    const row = aoa[r]||[];
    let cod;
    if(iCodigo>=0){
      cod = row[iCodigo];
    }else{
      const mat = row[iMateria], cur = row[iCurso];
      cod = (mat!=null && mat!=="" && cur!=null && cur!=="") ? String(mat).trim()+String(cur).trim() : "";
    }
    if(cod===""||cod==null) continue; // fila vacía o de cierre
    const nrc = row[iNRC];
    out.push({
      CURSO: String(cod).trim(),
      SECCION: iSeccion>=0 ? String(row[iSeccion]??"").trim() : "",
      NRC: nrc!=null ? String(nrc).trim() : "",
      HORARIO: iHorario>=0 ? String(row[iHorario]??"") : "",
      ACTIVIDAD: iTipoAct>=0 ? String(row[iTipoAct]??"") : "",
      NOMBRE: iProf>=0 ? String(row[iProf]??"") : "",
      RUT_PROF: iRut>=0 ? String(row[iRut]??"").trim() : "",
      ROOM_CODE: iSala>=0 ? String(row[iSala]??"").trim() : "",
      EDIFICIO: iEdificio>=0 ? String(row[iEdificio]??"").trim() : "",
      CUPOS: iVacantes>=0 ? row[iVacantes] : "",
      INSCRITOS: iInscritos>=0 ? row[iInscritos] : "",
      RESTRICCIONES_PROGRAMA: iRestric>=0 ? String(row[iRestric]??"") : "",
      NOMBRE_CURSO: iNombreAsig>=0 ? String(row[iNombreAsig]??"") : "",
      FECHA_INICIO: iFechaIni>=0 ? serialToISO(row[iFechaIni]) : "",
      FECHA_FIN: iFechaFin>=0 ? serialToISO(row[iFechaFin]) : ""
    });
  }
  return out;
}

function parseDataFile(wb){
  // 1) Formato EXPORT canónico: encabezados ya en el esquema interno (fila 1)
  for(const sn of wb.SheetNames){
    const aoa = XLSX.utils.sheet_to_json(wb.Sheets[sn], {header:1, defval:""});
    if(!aoa.length) continue;
    const hdr = aoa[0].map(x=>String(x).toUpperCase());
    if(hdr.includes("CURSO") && hdr.includes("NRC") && hdr.includes("HORARIO")){
      return sheetToObjects(wb.Sheets[sn]);
    }
  }
  // 2) Formato "Programación Académica" (Banner/syaproa), con metadatos arriba
  //    de la tabla real. Encabezados con "Código" combinado, o "Materia"+"Curso"
  //    por separado; en ambos casos deben venir junto a NRC/Horario/Tipo Actividad.
  for(const sn of wb.SheetNames){
    const aoa = XLSX.utils.sheet_to_json(wb.Sheets[sn], {header:1, defval:"", raw:true});
    if(!aoa.length) continue;
    const found = detectarFilaEncabezado(aoa, [
      ["CÓDIGO","NRC","HORARIO","TIPO ACTIVIDAD"],
      ["CODIGO","NRC","HORARIO","TIPO ACTIVIDAD"],
      ["MATERIA","CURSO","NRC","HORARIO","TIPO ACTIVIDAD"]
    ]);
    if(found) return filasDesdeProgramacionAcademica(aoa, found);
  }
  throw new Error("No encontré la hoja de datos (faltan columnas CURSO/NRC/HORARIO, o Código/NRC/Horario/Tipo Actividad).");
}

// Analiza el texto de una celda que podría ser encabezado de bloque de semestre,
// p.ej. "9600-1SEM - 1 SEM TECNOLOGIA MEDICA" o "9600-4SA - 4 SEM TEC. MED. BACIMET".
// Usa el ÚLTIMO segmento tras " - " (más confiable que buscar el primer número
// en todo el string, que puede chocar con el código del bloque, p.ej. "4SA").
const RE_SEM_BLOQUE = /(\d+)\s*SEM\b/i;                                   // detección rápida "1SEM","10SEM","1 SEM"
function parseBloqueHeader(a){
  const partes = String(a).split(/\s+-\s+/);
  const ultima = partes[partes.length-1].trim();
  let m = ultima.match(/^(\d+)\s*SEM\.?\s*(.*)$/i);
  if(m) return {sem: parseInt(m[1],10), resto: m[2].trim()};
  m = String(a).match(RE_SEM_BLOQUE);                                    // fallback: sin " - "
  return m ? {sem: parseInt(m[1],10), resto: ""} : null;
}
// Limpia el nombre de mención/especialidad quitando el prefijo genérico "TEC. MED."
// y puntos/espacios sobrantes, p.ej. "TEC. MED. BACIMET" -> "BACIMET".
function limpiarMencion(resto){
  const r = String(resto||"").replace(/^TEC\.?\s*MED\.?\s*/i,"").replace(/\.+\s*$/,"").replace(/\s+/g," ").trim();
  return r || String(resto||"").trim();
}

function parseMallaFile(wb){
  // Devuelve siempre { base:{CODIGO->semestreInt}, menciones:{NOMBRE_MENCION:{CODIGO->semestreInt}}, mencionesList:[...] }.
  // Soporta el formato estándar nuevo (agrupado por bloques de semestre, p.ej.
  // "2210-1SEM - 1SEM-ING CIVIL INFORMÁTICA" + encabezado "Asignatura" + filas de curso),
  // el formato antiguo (col A = semestre, col B = código), y mallas que se bifurcan en
  // menciones/especialidades desde cierto semestre (varios bloques con el mismo N° de
  // semestre pero nombres distintos, p.ej. Tecnología Médica: BACIMET/IFIME/MORFOFISIO/...).
  const aoaDe = sn => XLSX.utils.sheet_to_json(wb.Sheets[sn], {header:1, defval:"", raw:true});
  const esCodigo = v => /^[A-Za-zÁÉÍÓÚÑ]{2,6}\d{2,5}[A-Za-z]?$/.test(String(v||"").trim());

  let ws=null, aoa=null;

  // 1) Formato nuevo: alguna hoja con bloques de semestre en la primera columna
  for(const sn of wb.SheetNames){
    const a = aoaDe(sn);
    if(a.some(r => RE_SEM_BLOQUE.test(String(r[0]||"")))){ ws=sn; aoa=a; break; }
  }
  // 2) Formato antiguo: encabezados Semestre / Código
  if(!ws){
    for(const sn of wb.SheetNames){
      const a = aoaDe(sn);
      const hdr = (a[0]||[]).map(x=>norm(x));
      if(hdr.includes("SEMESTRE") && (hdr.includes("CODIGO")||hdr.includes("CÓDIGO"))){ ws=sn; aoa=a; break; }
    }
  }
  // 3) Por nombre de hoja, o la primera como último recurso
  if(!ws){ for(const sn of wb.SheetNames){ if(sn.toUpperCase().includes("MALLA")){ ws=sn; break; } } }
  if(!ws) ws = wb.SheetNames[0];
  if(!aoa) aoa = aoaDe(ws);
  if(!aoa || !aoa.length) throw new Error("La malla está vacía o no es legible.");

  // Formato nuevo (agrupado por bloques de semestre, con posibles menciones)
  if(aoa.some(r => RE_SEM_BLOQUE.test(String(r[0]||"")))){
    const blocks = [];
    let cur = null;
    for(const r of aoa){
      const a = String(r[0]||"").trim();
      const b = String(r[1]||"").trim();              // nombre de la asignatura
      const hdr = a ? parseBloqueHeader(a) : null;
      if(hdr){ cur = {sem: hdr.sem, label: limpiarMencion(hdr.resto), codes:{}}; blocks.push(cur); continue; }
      if(cur && b && esCodigo(a)) cur.codes[a.toUpperCase()] = true;   // fila de curso
    }
    // agrupa bloques por semestre: si en un mismo semestre hay más de un nombre
    // de bloque distinto, es que la malla se bifurca en menciones ahí
    const porSem = {};
    for(const bl of blocks) (porSem[bl.sem] = porSem[bl.sem]||[]).push(bl);

    // la misma mención puede venir abreviada distinto según el semestre (p.ej.
    // "MORFO" en 4° vs "MORFOFISIO" en 5°-10°): se fusionan por coincidencia de
    // prefijo, priorizando como nombre canónico el más largo/descriptivo.
    const labelsRamificados = new Set();
    for(const bls of Object.values(porSem)){
      if(new Set(bls.map(b=>b.label||"")).size>1) bls.forEach(b=>labelsRamificados.add(b.label||"(sin nombre)"));
    }
    const canon = {};
    for(const lbl of [...labelsRamificados].sort((a,b)=>b.length-a.length)){
      const cl = Object.keys(canon).find(c=>canon[c]===c && c.length>=3 && lbl.length>=3 && (c.startsWith(lbl)||lbl.startsWith(c)));
      canon[lbl] = cl ? canon[cl] : lbl;
    }

    const base = {}, menciones = {};
    for(const bls of Object.values(porSem)){
      const sem = bls[0].sem;
      const labelsDistintos = new Set(bls.map(b=>b.label||""));
      if(labelsDistintos.size<=1){
        for(const bl of bls) for(const cod in bl.codes) base[cod] = sem;
      }else{
        for(const bl of bls){
          const key = canon[bl.label||"(sin nombre)"] || bl.label || "(sin nombre)";
          if(!menciones[key]) menciones[key] = {};
          for(const cod in bl.codes) menciones[key][cod] = sem;
        }
      }
    }
    return {base, menciones, mencionesList: Object.keys(menciones).sort()};
  }

  // Formato antiguo: col A = semestre, col B = código (sin menciones)
  const base = {};
  let curSem = null;
  for(let i=1;i<aoa.length;i++){
    const semRaw = aoa[i][0], cod = aoa[i][1];
    if(semRaw){ const m = String(semRaw).match(/(\d+)/); if(m) curSem = parseInt(m[1],10); }
    if(cod && String(cod).trim()) base[String(cod).trim().toUpperCase()] = curSem;
  }
  return {base, menciones:{}, mencionesList:[]};
}

// ============================================================
// SLOTS Y ETIQUETAS
// ============================================================
function slotsDeFila(row){
  // 1) intentar con HORARIO (módulos directos)
  const slots = new Set();
  const txt = String(row.HORARIO||"").replace(/[\/;]/g," ");
  let m; HORARIO_RE.lastIndex = 0;
  while((m = HORARIO_RE.exec(txt))){
    const d = dayKey(m[1]); if(!d) continue;
    let a = parseInt(m[2],10), b = parseInt(m[3],10);
    if(a>b)[a,b]=[b,a];
    for(let k=a;k<=b;k++) if(k>=1&&k<=20) slots.add(d+"|"+k);
  }
  if(slots.size) return slots;
  // 2) fallback: HORARIO en formato "Programación Académica" (horas de reloj, p.ej. "0830 - 1200")
  const txtClock = String(row.HORARIO||"").replace(/[\/;]/g," ");
  let mc; HORARIO_CLOCK_RE.lastIndex = 0;
  while((mc = HORARIO_CLOCK_RE.exec(txtClock))){
    const d = dayKey(mc[1]); if(!d) continue;
    const ini = hhmmAMinutos(mc[2]), fin = hhmmAMinutos(mc[3]);
    if(ini==null || fin==null) continue;
    for(const k of modulosEnRangoHorario(ini,fin)) slots.add(d+"|"+k);
  }
  if(slots.size) return slots;
  // 3) fallback: columnas DESDE/HASTA
  for(const [key,dia] of Object.entries(DIAS_COL)){
    const d0 = row[key+"_DESDE"], h0 = row[key+"_HASTA"];
    if(String(d0).trim()!=="" && String(h0).trim()!==""){
      let a=parseInt(d0,10), b=parseInt(h0,10);
      if(!isNaN(a)&&!isNaN(b)){ if(a>b)[a,b]=[b,a]; for(let k=a;k<=b;k++) if(k>=1&&k<=20) slots.add(dia+"|"+k); }
    }
  }
  return slots;
}

// Une edificio + sala en un solo texto de sala para mostrar ("A1 COM304").
// Si falta alguno de los dos, muestra el que exista.
function salaEdifTxt(seg){
  const sala = String(seg && seg.sala || "").trim();
  const edif = String(seg && seg.edif || "").trim();
  if(sala && edif) return `${edif} ${sala}`;
  return sala || edif || "";
}

// Divide HORARIO / SALA / EDIFICIO de una fila en "segmentos" alineados por
// posición: en el formato Banner/syaproa, cuando una sección tiene distintos
// horarios en distintos días (p.ej. ".Vi 0830-1010 / .Ma 0830-1010"), la sala
// y el edificio de cada uno vienen en el mismo orden, separados por "/"
// (p.ej. "COM304 / COM303" y "A1 / A1"). Esta función empareja cada bloque de
// horario con su sala y edificio, en vez de repetir el texto completo de todas
// las salas en cada día.
function segmentosDeFila(row){
  const salas     = String(row.ROOM_CODE||"").split("/").map(s=>s.trim());
  const edificios = String(row.EDIFICIO||"").split("/").map(s=>s.trim());
  function salaEdifDe(i){
    const nSeg = Math.max(salas.length, edificios.length);
    if(nSeg<=1) return {sala:salas[0]||"", edif:edificios[0]||""};
    return {
      sala: salas.length===nSeg ? (salas[i]||"") : (salas[0]||""),
      edif: edificios.length===nSeg ? (edificios[i]||"") : (edificios[0]||"")
    };
  }

  const out = [];
  // 1) formato módulos directos (p.ej. ".Lu 3-5")
  {
    const txt = String(row.HORARIO||"").replace(/[\/;]/g," ");
    let m, i=0; HORARIO_RE.lastIndex = 0;
    while((m = HORARIO_RE.exec(txt))){
      const d = dayKey(m[1]);
      if(d){
        let a = parseInt(m[2],10), b = parseInt(m[3],10);
        if(a>b)[a,b]=[b,a];
        const slots = new Set();
        for(let k=a;k<=b;k++) if(k>=1&&k<=20) slots.add(d+"|"+k);
        if(slots.size) out.push({slots, ...salaEdifDe(i)});
      }
      i++;
    }
  }
  if(out.length) return out;
  // 2) formato horas de reloj (p.ej. ".Ju 0830 - 1200")
  {
    const txtClock = String(row.HORARIO||"").replace(/[\/;]/g," ");
    let mc, i=0; HORARIO_CLOCK_RE.lastIndex = 0;
    while((mc = HORARIO_CLOCK_RE.exec(txtClock))){
      const d = dayKey(mc[1]);
      if(d){
        const ini = hhmmAMinutos(mc[2]), fin = hhmmAMinutos(mc[3]);
        if(ini!=null && fin!=null){
          const slots = new Set();
          for(const k of modulosEnRangoHorario(ini,fin)) slots.add(d+"|"+k);
          if(slots.size) out.push({slots, ...salaEdifDe(i)});
        }
      }
      i++;
    }
  }
  if(out.length) return out;
  // 3) fallback: columnas DESDE/HASTA (formato antiguo, sin múltiples salas)
  const slots = slotsDeFila(row);
  if(slots.size) out.push({slots, ...salaEdifDe(0)});
  return out;
}

function etiquetaDeFila(row, salaOverride){
  const code = String(row.CURSO||"").trim();
  const secc = String(row.SECCION||"").trim();
  const nrc  = String(row.NRC||"").trim();
  const tipo = tipoActividad(row.ACTIVIDAD);
  const prof = abreviarProf(row.NOMBRE);
  const rut  = formatRut(row.RUT_PROF);
  const sala = salaOverride!=null ? salaOverride : salaEdifTxt({sala:row.ROOM_CODE, edif:row.EDIFICIO});
  const cupos= String(row.CUPOS||"").trim();
  const inscritos = String(row.INSCRITOS??"").trim();

  const main = [code, secc, nrc ? `NRC ${nrc}` : "", tipo].filter(Boolean).join(", ");
  const extras = [];
  if(prof) extras.push(rut ? `${prof} (${rut})` : prof);
  if(sala) extras.push(sala);
  let tail = extras.length ? ", "+extras.join(", ") : "";
  const ocupacion = [];
  if(cupos!=="") ocupacion.push(`Cupos: ${cupos}`);
  if(inscritos!=="") ocupacion.push(`Inscritos: ${inscritos}`);
  if(ocupacion.length) tail += ` (${ocupacion.join(", ")})`;
  return main + tail;
}

// ============================================================
// FILTRADO
// ============================================================
// La malla usa códigos "oficiales" (p.ej. FMMP012) mientras que el archivo de
// datos, al reconstruir el código desde Materia+Curso numérico, puede perder
// ceros a la izquierda (Banner guarda el número como entero: FMMP012 -> 12
// -> "FMMP12"). Esta función busca la clave de MALLA equivalente probando
// distintos anchos de relleno antes de rendirse.
function codigoExisteEnMalla(c){
  if(!MALLA) return false;
  if(c in MALLA.base) return true;
  for(const k in MALLA.menciones) if(c in MALLA.menciones[k]) return true;
  return false;
}
const _mallaKeyCache = {};
function codigoEnMalla(curso){
  const c = String(curso||"").trim().toUpperCase();
  if(!MALLA) return c;
  if(c in _mallaKeyCache) return _mallaKeyCache[c];
  if(codigoExisteEnMalla(c)){ _mallaKeyCache[c]=c; return c; }
  const m = c.match(/^([A-ZÁÉÍÓÚÑ]+)(\d+)$/);
  let resuelto = c;
  if(m){
    const [,pref,digs] = m;
    const candidatos = [digs.padStart(3,"0"), digs.padStart(4,"0"), digs.padStart(2,"0"), String(parseInt(digs,10))];
    for(const d of candidatos){
      const cand = pref+d;
      if(codigoExisteEnMalla(cand)){ resuelto = cand; break; }
    }
  }
  _mallaKeyCache[c] = resuelto;
  return resuelto;
}
// Semestre de un código, para una mención dada (""/null = sin mención elegida).
// Prioriza el tronco común (base); si no está ahí, busca en la mención indicada.
function semestreDe(curso, mencion){
  if(!MALLA) return null;
  const c = codigoEnMalla(curso);
  if(c in MALLA.base) return MALLA.base[c];
  if(mencion && MALLA.menciones[mencion] && (c in MALLA.menciones[mencion])) return MALLA.menciones[mencion][c];
  return null;
}

function filtrarFilas(prog, sem, mencion, rango){
  prog = norm(prog);
  const filas = DATA_ROWS.filter(r=>{
    if(!progTokens(r.RESTRICCIONES_PROGRAMA).includes(prog)) return false;
    if(rango && rango!=="TODOS" && rangoKeyDe(r)!==rango) return false;
    if(MALLA && /^\d+$/.test(String(sem))){
      const s = semestreDe(r.CURSO, mencion);
      if(String(s)!==String(sem)) return false;
    }
    return true;
  });
  if(!MALLA) return filas;
  // usa el código "oficial" de la malla (con ceros a la izquierda, etc.) para
  // mostrar y agrupar, cuando exista una coincidencia
  return filas.map(r=>{
    const cod = codigoEnMalla(r.CURSO);
    return cod === String(r.CURSO||"").trim().toUpperCase() ? r : {...r, CURSO: cod};
  });
}

// ============================================================
// HORARIO COMPLETO (grilla con todas las secciones)
// ============================================================
function grillaVacia(){
  const g = {};
  for(const d of DIAS) g[d] = Array.from({length:21}, ()=>[]); // idx 1..20
  return g;
}
function construirGrillaCompleta(filas){
  const g = grillaVacia();
  for(const row of filas){
    for(const seg of segmentosDeFila(row)){
      const label = etiquetaDeFila(row, salaEdifTxt(seg));
      for(const s of seg.slots){
        const [d,k] = s.split("|");
        g[d][+k].push(label);
      }
    }
  }
  return g;
}

// ============================================================
// SECCIONES POR NRC + COBERTURA POR ACTIVIDAD
// ============================================================
function construirSecciones(filas){
  // agrupa por NRC -> seccion con union de slots, actividades, filas
  const byNrc = {};
  let sinNrc = 0;
  for(const row of filas){
    const nrc = String(row.NRC||"").trim() || ("__sin-nrc-"+(++sinNrc));
    const sl = slotsDeFila(row);
    if(!sl.size) continue;
    if(!byNrc[nrc]) byNrc[nrc] = {nrc, curso:String(row.CURSO||"").trim(), seccion:String(row.SECCION||"").trim(),
                                  acts:new Set(), slots:new Set(), rows:[]};
    byNrc[nrc].rows.push(row);
    byNrc[nrc].acts.add(tipoActividad(row.ACTIVIDAD));
    for(const s of sl) byNrc[nrc].slots.add(s);
  }
  return Object.values(byNrc);
}

// Para cada curso, genera "opciones": conjuntos de NRC que cubren todas las
// actividades requeridas exactamente una vez (cobertura exacta).
function opcionesPorCurso(secciones){
  const byCurso = {};
  for(const s of secciones){ (byCurso[s.curso] = byCurso[s.curso]||[]).push(s); }

  const opciones = {}; // curso -> [ {secs:[..], slots:Set} ]
  for(const [curso, secs] of Object.entries(byCurso)){
    const needed = new Set(); secs.forEach(s=>s.acts.forEach(a=>needed.add(a)));
    const need = [...needed];
    const results = [];
    // Tope defensivo: con cursos muy concurridos (muchas secciones × varias
    // actividades) esta búsqueda exhaustiva puede crecer exponencialmente y
    // colgar el navegador. Nunca hacen falta más de unas pocas decenas de
    // combinaciones por curso (generarHorariosAlumno igual las limita a 12
    // horarios), así que cortamos la exploración apenas se junta un margen
    // cómodo — no cambia el resultado para catálogos normales.
    const MAX_RESULTS_POR_CURSO = 300;
    // backtracking exact cover sobre actividades
    function bt(idx, used, chosen, coveredSlots){
      if(results.length>=MAX_RESULTS_POR_CURSO) return;
      if(idx===need.length){
        results.push({secs:[...chosen], slots:new Set(coveredSlots)});
        return;
      }
      const act = need[idx];
      // si ya cubierta por una sección elegida, avanza
      if(chosen.some(s=>s.acts.has(act))){ bt(idx+1, used, chosen, coveredSlots); return; }
      for(const s of secs){
        if(results.length>=MAX_RESULTS_POR_CURSO) return;
        if(used.has(s.nrc)) continue;
        if(!s.acts.has(act)) continue;
        // la sección no debe aportar actividades ya cubiertas ni chocar con bloques ya elegidos del mismo curso
        let conflictoAct=false;
        for(const a of s.acts) if(a!==act && chosen.some(c=>c.acts.has(a))) {conflictoAct=true;break;}
        if(conflictoAct || disjoint(s.slots, coveredSlots)) continue;
        used.add(s.nrc); chosen.push(s);
        const merged = new Set(coveredSlots); s.slots.forEach(x=>merged.add(x));
        bt(idx+1, used, chosen, merged);
        chosen.pop(); used.delete(s.nrc);
      }
    }
    bt(0, new Set(), [], new Set());
    // dedup por conjunto de NRC
    const seen = new Set(); const uniq=[];
    for(const r of results){
      const key = r.secs.map(s=>s.nrc).sort().join(",");
      if(seen.has(key)) continue; seen.add(key); uniq.push(r);
    }
    opciones[curso] = uniq.length ? uniq : [];
  }
  return opciones;
}

// OJO: pese al nombre histórico, devuelve true cuando HAY tope (mismo módulo o módulos
// cuyas horas se cruzan). Delegado al motor para que app y solver usen la misma regla.
function disjoint(a,b){ return window.SuiteUCTP.seSolapan(a,b); }

// Construye UN horario completo sin topes eligiendo una opción por curso.
function construirHorarioSinTopes(cursos, dispoPorCurso){
  const orden = [...cursos].sort((a,b)=>dispoPorCurso[a].length - dispoPorCurso[b].length);
  const sel = {};
  function bt(i, usados){
    if(i===orden.length) return true;
    const curso = orden[i];
    const opts = dispoPorCurso[curso].slice();
    for(let j=opts.length-1;j>0;j--){const k=Math.floor(Math.random()*(j+1));[opts[j],opts[k]]=[opts[k],opts[j]];}
    for(const op of opts){
      if(disjoint(op.slots, usados)) continue;
      sel[curso]=op;
      const nu=new Set(usados); op.slots.forEach(x=>nu.add(x));
      if(bt(i+1, nu)) return true;
      delete sel[curso];
    }
    return false;
  }
  return bt(0,new Set()) ? sel : null;
}

function gridDeSeleccion(cursos, sel){
  const g = grillaVacia();
  for(const c of cursos){
    const op = sel[c];
    for(const s of op.secs){
      for(const row of s.rows){
        for(const seg of segmentosDeFila(row)){
          const label = etiquetaDeFila(row, salaEdifTxt(seg));
          for(const sl of seg.slots){ const [d,k]=sl.split("|"); g[d][+k].push(label); }
        }
      }
    }
  }
  return g;
}

// Genera horarios de alumno sin topes (H1 = 0) optimizando restricciones blandas con SuiteUCTP.
function generarHorariosAlumno(filas, modoUCTP, jornada){
  const secciones = construirSecciones(filas);
  if(!secciones.length) return {horarios:[], maxH:0, stats:null};
  const opciones = opcionesPorCurso(secciones);
  const cursos = Object.keys(opciones).filter(c=>opciones[c].length>0);
  if(!cursos.length) return {horarios:[], maxH:0, stats:null};

  const maxH = Math.min(...cursos.map(c=>opciones[c].length));
  const modo = modoUCTP || "optimo";
  const prefJornada = jornada || "cualquiera";

  if(modo !== "aleatorio" && window.SuiteUCTP){
    const res = window.SuiteUCTP.optimizarBranchAndBound(cursos, opciones, {
      jornada: prefJornada,
      maxHorarios: modo === "disjunto" ? Math.min(maxH, 12) : 8,
      disjuntos: modo === "disjunto",
      maxNodos: 60000
    });
    const horarios = res.soluciones.map(sol => ({
      grid: gridDeSeleccion(cursos, sol.sel),
      metricas: sol.metricas
    }));
    return {
      horarios,
      maxH: modo === "disjunto" ? maxH : horarios.length,
      stats: { nodosExplorados: res.nodosExplorados, nodosPodados: res.nodosPodados, modo }
    };
  }

  // Línea base aleatoria (sin optimización de ventanas)
  const usadosNRC = new Set();
  const dispo = {};
  cursos.forEach(c=> dispo[c] = opciones[c].slice());

  const horarios = [];
  const TOPE = Math.min(maxH, 12);
  for(let h=0; h<TOPE; h++){
    const disp = {};
    let viable = true;
    for(const c of cursos){
      disp[c] = dispo[c].filter(op=>!op.secs.some(s=>usadosNRC.has(s.nrc)));
      if(!disp[c].length){ viable=false; break; }
    }
    if(!viable) break;

    let sel=null;
    for(let intento=0; intento<400 && !sel; intento++){
      sel = construirHorarioSinTopes(cursos, disp);
    }
    if(!sel) break;

    const slotsUnion = new Set();
    for(const c of cursos){
      const op = sel[c];
      op.secs.forEach(s=> s.nrc && usadosNRC.add(s.nrc));
      op.slots.forEach(x=> slotsUnion.add(x));
    }
    const metricas = window.SuiteUCTP ? window.SuiteUCTP.evaluarSlots(slotsUnion, { jornada: prefJornada }) : null;
    horarios.push({ grid: gridDeSeleccion(cursos, sel), metricas });
  }
  return {horarios, maxH, stats: { nodosExplorados: 0, nodosPodados: 0, modo: "aleatorio" }};
}

// ============================================================
// VACANTES SIN TOPE POR ASIGNATURA
// ============================================================
// Para cada asignatura, suma los cupos de las secciones (NRC) que pueden formar
// parte de algún horario completo sin topes; es decir, las que caben junto con
// una combinación válida de las demás asignaturas del semestre. Las secciones
// que chocan en todos los horarios posibles quedan excluidas.
function cuposDeNrc(filas){
  const m = {};
  for(const r of filas){
    const n = String(r.NRC||"").trim();
    if(n && !(n in m)){ const c = parseInt(String(r.CUPOS||"").trim(),10); m[n] = isNaN(c)?0:c; }
  }
  return m;
}
function inscritosDeNrc(filas){
  const m = {};
  for(const r of filas){
    const n = String(r.NRC||"").trim();
    if(n && !(n in m)){ const c = parseInt(String(r.INSCRITOS||"").trim(),10); m[n] = isNaN(c)?0:c; }
  }
  return m;
}
function vacantesSinTope(filas){
  const cupos      = cuposDeNrc(filas);
  const inscritos  = inscritosDeNrc(filas);
  const secciones  = construirSecciones(filas);          // solo secciones con horario
  const opciones   = opcionesPorCurso(secciones);
  const cursosSlot = Object.keys(opciones).filter(c=>opciones[c].length>0);

  // ¿existe un horario completo sin topes donde `curso` use una opción que cumpla `pred`?
  // Devuelve true / false, o null si se agotó el presupuesto de búsqueda (oferta muy
  // grande): en ese caso la sección no se suma y el total se informa como cota inferior.
  const PRESUPUESTO_NODOS = 20000;
  function existe(curso, pred){
    let nodos = 0, agotado = false;
    function bt(i, usados){
      if(++nodos > PRESUPUESTO_NODOS){ agotado = true; return false; }
      if(i===cursosSlot.length) return true;
      const c = cursosSlot[i];
      let opts = opciones[c];
      if(c===curso){ opts = opts.filter(pred); if(!opts.length) return false; }
      for(const op of opts){
        if(disjoint(op.slots, usados)) continue;   // disjoint()==true => se solapan
        const nu = new Set(usados); op.slots.forEach(x=>nu.add(x));
        if(bt(i+1, nu)) return true;
        if(agotado) return false;
      }
      return false;
    }
    const ok = bt(0, new Set());
    return ok ? true : (agotado ? null : false);
  }

  // NRC por curso desde las filas (incluye secciones sin horario, p.ej. asíncronas)
  const nrcsPorCurso = {}, slotsNrc = {};
  for(const r of filas){
    const curso = String(r.CURSO||"").trim(), nrc = String(r.NRC||"").trim();
    if(!curso || !nrc) continue;
    (nrcsPorCurso[curso] = nrcsPorCurso[curso] || new Set()).add(nrc);
  }
  for(const s of secciones) slotsNrc[s.nrc] = s.slots.size;

  const vac = {}, insc = {}, parcial = {};
  for(const [curso, nrcSet] of Object.entries(nrcsPorCurso)){
    let totalVac = 0, totalInsc = 0;
    const slotted = cursosSlot.includes(curso);
    for(const nrc of nrcSet){
      let cabe;
      if(!slotted)              cabe = true;   // asignatura sin horario: nunca choca
      else if(!slotsNrc[nrc])   cabe = true;   // sección sin horario: no puede chocar
      else                      cabe = existe(curso, op=>op.secs.some(s=>s.nrc===nrc));
      if(cabe === null) parcial[curso] = true;
      if(cabe === true){ totalVac += (cupos[nrc]||0); totalInsc += (inscritos[nrc]||0); }
    }
    vac[curso] = totalVac; insc[curso] = totalInsc;
  }
  return {vac, insc, parcial};
}

// ============================================================
// COLORES
// ============================================================
function colorDe(codigo){
  if(!(codigo in COLOR_MAP)){
    COLOR_MAP[codigo] = COLOR_PALETTE[Object.keys(COLOR_MAP).length % COLOR_PALETTE.length];
  }
  return COLOR_MAP[codigo];
}
function codigoDeLabel(label){ return label.split(",")[0].trim(); }

// ============================================================
// RENDER
// ============================================================
function gridToHTML(g){
  let h = '<table class="grid"><thead><tr><th>Mód</th><th>Horario</th>';
  for(const d of DIAS) h += `<th>${d}</th>`;
  h += '</tr></thead><tbody>';
  for(let m=1;m<=20;m++){
    if(m===15){
      h += `<tr class="sep-vesp"><td colspan="${DIAS.length+2}">Jornada vespertina (M15–M20) · sus horas se cruzan con M12–M14, y esos cruces cuentan como tope</td></tr>`;
    }
    h += `<tr><td class="mod">${m}</td><td class="hora">${MODULOS_HORARIOS[m]}</td>`;
    for(const d of DIAS){
      const evs = g[d][m];
      if(!evs.length){ h += '<td class="cell empty"></td>'; continue; }
      const inner = evs.map(lbl=>{
        const col = colorDe(codigoDeLabel(lbl));
        return `<span class="ev" style="color:${col}" data-l="${escapeHtml(lbl.toLowerCase())}">${escapeHtml(lbl)}</span>`;
      }).join("");
      h += `<td class="cell">${inner}</td>`;
    }
    h += '</tr>';
  }
  h += '</tbody></table>';
  return h;
}
// Todo texto que viene de los archivos (códigos, nombres, programas, menciones, salas)
// pasa por aquí antes de entrar a innerHTML, también dentro de atributos.
function escapeHtml(s){
  return String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}

function construirGlosa(filas, mencion){
  const set = {};
  for(const r of filas){
    const c = String(r.CURSO||"").trim();
    if(!c) continue;
    if(!set[c]) set[c] = {code:c, nombre:String(r.NOMBRE_CURSO||"").trim(), sem: MALLA?semestreDe(c,mencion):null};
  }
  return Object.values(set).sort((a,b)=>a.code.localeCompare(b.code));
}

// Resumen por sección/NRC: código de la asignatura, nombre de la asignatura,
// RUT del profesor, nombre del profesor y horario — una fila por cada NRC.
// Si un mismo NRC aparece en varias filas del archivo de datos (p.ej. horario
// partido en bloques por día en filas separadas), sus textos de HORARIO se
// combinan en una sola celda separados por " / ".
function construirResumenSecciones(filas){
  const byNrc = {};
  const orden = [];
  for(const r of filas){
    const nrc = String(r.NRC||"").trim();
    if(!nrc) continue;
    if(!byNrc[nrc]){
      const cupos = parseInt(String(r.CUPOS||"").trim(),10);
      const inscritos = parseInt(String(r.INSCRITOS||"").trim(),10);
      byNrc[nrc] = {
        nrc,
        codigo: String(r.CURSO||"").trim(),
        nombre: String(r.NOMBRE_CURSO||"").trim(),
        rutProf: formatRut(r.RUT_PROF),
        nombreProf: String(r.NOMBRE||"").trim(),
        vacantes: isNaN(cupos)?0:cupos,
        inscritos: isNaN(inscritos)?0:inscritos,
        horarios: []
      };
      orden.push(nrc);
    }
    const h = String(r.HORARIO||"").trim();
    if(h && !byNrc[nrc].horarios.includes(h)) byNrc[nrc].horarios.push(h);
  }
  return orden
    .map(nrc=>{
      const s = byNrc[nrc];
      return {nrc:s.nrc, codigo:s.codigo, nombre:s.nombre, rutProf:s.rutProf, nombreProf:s.nombreProf, vacantes:s.vacantes, inscritos:s.inscritos, horario:s.horarios.join(" / ")};
    })
    .sort((a,b)=> a.codigo.localeCompare(b.codigo) || a.nombre.localeCompare(b.nombre));
}

function renderLegend(filas, mencion){
  const set = {};
  for(const r of filas){
    const c = String(r.CURSO||"").trim();
    if(!c) continue;
    if(!set[c]) set[c] = {nombre:String(r.NOMBRE_CURSO||"").trim(), sem: MALLA?semestreDe(c,mencion):null};
  }
  const {vac, insc, parcial} = vacantesSinTope(filas);
  const entries = Object.entries(set).sort((a,b)=>a[0].localeCompare(b[0]));
  RESUMEN_VAC = entries.map(([c,info])=>({code:c, nombre:info.nombre, sem:info.sem, vac:vac[c]||0, insc:insc[c]||0, parcial:!!parcial[c]}));
  const host = document.getElementById("legend");
  host.innerHTML = entries.map(([c,info])=>{
    const col = colorDe(c);
    const sem = info.sem!=null ? `<span class="sem">· ${escapeHtml(info.sem)}°</span>` : "";
    const n = vac[c]||0;
    const titulo = parcial[c]
      ? "Al menos estos cupos caben sin chocar con las otras asignaturas (la oferta es muy grande para revisar todas las combinaciones)"
      : "Cupos de las secciones que caben sin chocar con las otras asignaturas del semestre";
    const v = `<span class="vac" title="${titulo}">· ${parcial[c] ? "≥ " : ""}${n} vac. sin tope</span>`;
    return `<span class="it"><span class="sw" aria-hidden="true" style="background:${col}"></span><b>${escapeHtml(c)}</b> ${escapeHtml(info.nombre)} ${sem} ${v}</span>`;
  }).join("");
}

function renderTabs(){
  const host = document.getElementById("tabs");
  host.innerHTML = TABS.map((t,i)=>
    `<button type="button" class="tab ${i===activeTab?'active':''}" aria-pressed="${i===activeTab}" data-i="${i}">${escapeHtml(t.name)}</button>`
  ).join("");
  host.querySelectorAll(".tab").forEach(b=>b.onclick=()=>{activeTab=+b.dataset.i;paintActive();});
}
function paintActive(){
  document.querySelectorAll(".tab").forEach((b,i)=>{
    b.classList.toggle("active",i===activeTab);
    b.setAttribute("aria-pressed", String(i===activeTab));
  });
  const cur = TABS[activeTab];
  document.getElementById("gridHost").innerHTML = gridToHTML(cur.grid);
  const bar = document.getElementById("uctpBar");
  if(bar){
    if(cur.metricas){
      const m = cur.metricas;
      bar.style.display = "flex";
      bar.innerHTML =
        `<span class="uctp-pill opt">H1: 0 topes</span>` +
        `<span class="uctp-pill">Ventanas: ${m.ventanas} mód.</span>` +
        `<span class="uctp-pill">Días activos: ${m.diasActivos}</span>` +
        (m.fueraJornada ? `<span class="uctp-pill">Fuera de jornada: ${m.fueraJornada}</span>` : "") +
        `<span class="uctp-pill">Penalización f(x): ${m.penalizacion.toFixed(1)}</span>`;
    } else {
      bar.style.display = "none";
      bar.innerHTML = "";
    }
  }
  aplicarBusqueda();
}

// ============================================================
// BÚSQUEDA
// ============================================================
function aplicarBusqueda(){
  const q = document.getElementById("search").value.trim().toLowerCase();
  const evs = document.querySelectorAll(".ev");
  if(!q){ evs.forEach(e=>{e.classList.remove("dim","hit");}); return; }
  evs.forEach(e=>{
    const hit = e.dataset.l.includes(q);
    e.classList.toggle("hit", hit);
    e.classList.toggle("dim", !hit);
  });
}

// ============================================================
// EXPORT EXCEL (con colores por curso · ExcelJS)
// ============================================================
async function exportarExcel(){
  if(!TABS.length){ toast("No hay horarios para exportar.", true); return; }
  if(typeof ExcelJS === "undefined"){ toast("Librería de Excel no disponible.", true); return; }
  toast("Generando Excel…");
  try{
    const wb = new ExcelJS.Workbook();
    const argb = hex => "FF" + String(hex).replace("#","").toUpperCase();
    const thin = {style:"thin", color:{argb:"FFBFBFBF"}};
    const border = {top:thin,left:thin,right:thin,bottom:thin};

    // Hoja de glosa de asignaturas (primera hoja)
    if(GLOSA && GLOSA.length){
      const ws = wb.addWorksheet("Asignaturas");
      ["Código","Asignatura","Semestre"].forEach((txt,i)=>{
        const c = ws.getRow(1).getCell(i+1);
        c.value = txt; c.font={bold:true,name:"Calibri",size:10};
        c.alignment={horizontal:"center",vertical:"middle"};
        c.fill={type:"pattern",pattern:"solid",fgColor:{argb:"FFD9D9D9"}};
        c.border=border;
      });
      GLOSA.forEach((g,idx)=>{
        const row = ws.getRow(idx+2);
        const cCod = row.getCell(1), cNom = row.getCell(2), cSem = row.getCell(3);
        cCod.value = g.code;
        cCod.font = {bold:true,name:"Calibri",size:10,color:{argb:argb(colorDe(g.code))}};
        cCod.alignment={vertical:"middle"}; cCod.border=border;
        cNom.value = g.nombre;
        cNom.font={name:"Calibri",size:10}; cNom.alignment={vertical:"middle",wrapText:true}; cNom.border=border;
        cSem.value = (g.sem!=null) ? (g.sem+"°") : "";
        cSem.font={name:"Calibri",size:10}; cSem.alignment={horizontal:"center",vertical:"middle"}; cSem.border=border;
      });
      ws.getColumn(1).width=12; ws.getColumn(2).width=48; ws.getColumn(3).width=12;
      ws.views=[{state:"frozen", ySplit:1}];
    }

    // Hoja de resumen "vacantes sin tope" por asignatura (cuello de botella)
    if(RESUMEN_VAC && RESUMEN_VAC.length){
      const ws = wb.addWorksheet("Vacantes sin tope");
      ["Código","Asignatura","Semestre","Vacantes sin tope","Inscritos"].forEach((txt,i)=>{
        const c = ws.getRow(1).getCell(i+1);
        c.value = txt; c.font={bold:true,name:"Calibri",size:10};
        c.alignment={horizontal:"center",vertical:"middle"};
        c.fill={type:"pattern",pattern:"solid",fgColor:{argb:"FFD9D9D9"}};
        c.border=border;
      });
      const minVac = Math.min(...RESUMEN_VAC.map(r=>r.vac));
      RESUMEN_VAC.forEach((r,idx)=>{
        const row = ws.getRow(idx+2);
        const cCod=row.getCell(1), cNom=row.getCell(2), cSem=row.getCell(3), cVac=row.getCell(4), cInsc=row.getCell(5);
        const esMin = r.vac===minVac;
        cCod.value = r.code;
        cCod.font = {bold:true,name:"Calibri",size:10,color:{argb:argb(colorDe(r.code))}};
        cCod.alignment={vertical:"middle"}; cCod.border=border;
        cNom.value = r.nombre;
        cNom.font={name:"Calibri",size:10}; cNom.alignment={vertical:"middle",wrapText:true}; cNom.border=border;
        cSem.value = (r.sem!=null) ? (r.sem+"°") : "";
        cSem.font={name:"Calibri",size:10}; cSem.alignment={horizontal:"center",vertical:"middle"}; cSem.border=border;
        cVac.value = r.parcial ? `≥ ${r.vac}` : r.vac;
        cVac.font={name:"Calibri",size:10,bold:esMin, color: esMin?{argb:"FFC00000"}:undefined};
        cVac.alignment={horizontal:"center",vertical:"middle"}; cVac.border=border;
        cInsc.value = r.insc;
        cInsc.font={name:"Calibri",size:10}; cInsc.alignment={horizontal:"center",vertical:"middle"}; cInsc.border=border;
        if(esMin) [cCod,cNom,cSem,cVac,cInsc].forEach(c=>c.fill={type:"pattern",pattern:"solid",fgColor:{argb:"FFFCE4E4"}});
      });
      const rTotal = ws.getRow(RESUMEN_VAC.length+3);
      rTotal.getCell(1).value = "Cupo total del set (cuello de botella):";
      rTotal.getCell(1).font = {bold:true,name:"Calibri",size:10};
      rTotal.getCell(4).value = minVac;
      rTotal.getCell(4).font = {bold:true,name:"Calibri",size:10,color:{argb:"FFC00000"}};
      rTotal.getCell(4).alignment = {horizontal:"center"};
      ws.getColumn(1).width=12; ws.getColumn(2).width=48; ws.getColumn(3).width=12; ws.getColumn(4).width=18; ws.getColumn(5).width=12;
      ws.views=[{state:"frozen", ySplit:1}];
    }

    // Hoja de resumen de secciones: código, asignatura, RUT y nombre del
    // profesor, y horario — una fila por cada NRC.
    if(RESUMEN_SECCIONES && RESUMEN_SECCIONES.length){
      const ws = wb.addWorksheet("Resumen secciones");
      ["NRC","Código","Asignatura","RUT Profesor","Nombre Profesor","Vacantes","Inscritos","Horario"].forEach((txt,i)=>{
        const c = ws.getRow(1).getCell(i+1);
        c.value = txt; c.font={bold:true,name:"Calibri",size:10};
        c.alignment={horizontal:"center",vertical:"middle"};
        c.fill={type:"pattern",pattern:"solid",fgColor:{argb:"FFD9D9D9"}};
        c.border=border;
      });
      RESUMEN_SECCIONES.forEach((r,idx)=>{
        const row = ws.getRow(idx+2);
        const cNrc = row.getCell(1), cCod = row.getCell(2), cNom = row.getCell(3), cRut = row.getCell(4), cProf = row.getCell(5), cVac = row.getCell(6), cInsc = row.getCell(7), cHor = row.getCell(8);
        cNrc.value = r.nrc;
        cNrc.font={bold:true,name:"Calibri",size:10}; cNrc.alignment={horizontal:"center",vertical:"middle"}; cNrc.border=border;
        cCod.value = r.codigo;
        cCod.font = {name:"Calibri",size:10,color:{argb:argb(colorDe(r.codigo))}};
        cCod.alignment={vertical:"middle"}; cCod.border=border;
        cNom.value = r.nombre;
        cNom.font={name:"Calibri",size:10}; cNom.alignment={vertical:"middle",wrapText:true}; cNom.border=border;
        cRut.value = r.rutProf;
        cRut.font={name:"Calibri",size:10}; cRut.alignment={horizontal:"center",vertical:"middle"}; cRut.border=border;
        cProf.value = r.nombreProf;
        cProf.font={name:"Calibri",size:10}; cProf.alignment={vertical:"middle",wrapText:true}; cProf.border=border;
        cVac.value = r.vacantes;
        cVac.font={name:"Calibri",size:10}; cVac.alignment={horizontal:"center",vertical:"middle"}; cVac.border=border;
        cInsc.value = r.inscritos;
        cInsc.font={name:"Calibri",size:10}; cInsc.alignment={horizontal:"center",vertical:"middle"}; cInsc.border=border;
        cHor.value = r.horario;
        cHor.font={name:"Calibri",size:10}; cHor.alignment={vertical:"middle",wrapText:true}; cHor.border=border;
      });
      ws.getColumn(1).width=10; ws.getColumn(2).width=12; ws.getColumn(3).width=42; ws.getColumn(4).width=14; ws.getColumn(5).width=26; ws.getColumn(6).width=12; ws.getColumn(7).width=12; ws.getColumn(8).width=40;
      ws.views=[{state:"frozen", ySplit:1}];
    }

    for(const t of TABS){
      const name = t.name.replace(/[\\\/\?\*\[\]:]/g," ").slice(0,31);
      const ws = wb.addWorksheet(name);

      // Encabezado (fila 1) — valores asignados celda por celda
      const head = ws.getRow(1);
      head.height = 18;
      ["Módulo","Horario",...DIAS].forEach((txt,i)=>{
        const c = head.getCell(i+1);
        c.value = txt;
        c.font={bold:true,name:"Calibri",size:10};
        c.alignment={horizontal:"center",vertical:"middle"};
        c.fill={type:"pattern",pattern:"solid",fgColor:{argb:"FFD9D9D9"}};
        c.border=border;
      });

      // Filas de módulos (2..21)
      for(let m=1;m<=20;m++){
        const row = ws.getRow(m+1);
        const cMod = row.getCell(1), cHor = row.getCell(2);
        cMod.value = m; cMod.font={name:"Calibri",size:10,bold:true};
        cMod.alignment={horizontal:"center",vertical:"top"}; cMod.border=border;
        cHor.value = MODULOS_HORARIOS[m]; cHor.font={name:"Calibri",size:10};
        cHor.alignment={horizontal:"center",vertical:"top"}; cHor.border=border;
        DIAS.forEach((d,di)=>{
          const cell = row.getCell(3+di);
          cell.border=border; cell.alignment={wrapText:true,vertical:"top"};
          const evs = t.grid[d][m];
          if(!evs.length){ cell.font={name:"Calibri",size:10}; cell.value=null; return; }
          if(evs.length===1){
            // un solo curso: color de fuente de toda la celda (máxima compatibilidad)
            cell.value = evs[0];
            cell.font = {name:"Calibri",size:10,bold:true,color:{argb:argb(colorDe(codigoDeLabel(evs[0])))}};
          }else{
            // varios cursos en el módulo: texto multicolor por curso
            cell.font = {name:"Calibri",size:10};
            cell.value = { richText: evs.map((lbl,i)=>({
              font:{ color:{argb:argb(colorDe(codigoDeLabel(lbl)))}, bold:true, name:"Calibri", size:10 },
              text: lbl + (i < evs.length-1 ? "\n" : "")
            })) };
          }
        });
      }
      ws.getColumn(1).width = 8;
      ws.getColumn(2).width = 14;
      for(let c=3;c<=2+DIAS.length;c++) ws.getColumn(c).width = 34;
      ws.views=[{state:"frozen", ySplit:1}];
    }

    const prog = document.getElementById("selProg").value;
    const sem  = document.getElementById("selSem").value;
    const selMencion = document.getElementById("selMencion");
    const mencion = selMencion ? selMencion.value : "";
    const semTxt = (MALLA && /^\d+$/.test(String(sem)))
      ? `_${sem}SEM${mencion ? "_"+mencion.replace(/\s+/g,"") : ""}`
      : "";
    const buf = await wb.xlsx.writeBuffer();
    const blob = new Blob([buf], {type:"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    // El programa y la mención vienen del archivo: solo caracteres seguros en el nombre.
    const seguro = s => String(s).replace(/[^0-9A-Za-z_-]+/g,"").slice(0,60);
    a.href=url; a.download=`Horario_${seguro(prog) || "programa"}${seguro(semTxt)}.xlsx`;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
    toast("Excel descargado con colores.");
  }catch(e){
    console.error(e);
    toast("Error al exportar: "+e.message, true);
  }
}

// ============================================================
// FLUJO PRINCIPAL
// ============================================================
function generar(){
  const prog = document.getElementById("selProg").value;
  const sem  = document.getElementById("selSem").value;
  const selMencion = document.getElementById("selMencion");
  const mencion = selMencion ? selMencion.value : "";
  const selRango = document.getElementById("selRango");
  const rango = selRango ? selRango.value : "TODOS";
  if(!prog || prog==="—"){ toast("Elige un programa.", true); return; }

  const hint = document.getElementById("hint");
  hint.textContent = "Generando… (puede tardar unos segundos)";
  hint.classList.remove("err");

  setTimeout(()=>{
    try{
      const filas = filtrarFilas(prog, sem, mencion, rango);
      const note = document.getElementById("note");
      if(!filas.length){
        document.getElementById("results").style.display="none";
        const semTxt = (sem&&sem!=="TODOS") ? ` en el ${sem}° semestre` : "";
        hint.textContent = `No hay cursos para ${prog}${semTxt} en el archivo de datos.`;
        hint.classList.add("err");
        return;
      }

      COLOR_MAP = {};
      // asignar colores en orden de aparición (igual que el Python)
      for(const r of filas) colorDe(String(r.CURSO||"").trim());
      GLOSA = construirGlosa(filas, mencion);
      RESUMEN_SECCIONES = construirResumenSecciones(filas);

      const especifico = MALLA && /^\d+$/.test(String(sem));
      const gCompleta = construirGrillaCompleta(filas);
      const modoUCTP = document.getElementById("selModoUCTP")?.value || "optimo";
      const jornada  = document.getElementById("selJornada")?.value || "cualquiera";
      let horarios = [], maxH = 0, stats = null;
      if(especifico){ ({horarios, maxH, stats} = generarHorariosAlumno(filas, modoUCTP, jornada)); }

      // Auditoría de restricciones duras institucionales (H2 salas, H3 docentes)
      const auditBox = document.getElementById("auditBox");
      if(auditBox && window.SuiteUCTP){
        const aud = window.SuiteUCTP.auditarConflictosOferta(filas, segmentosDeFila);
        const nSalas = aud.salas.length, nDoc = aud.docentes.length;
        if(nSalas === 0 && nDoc === 0){
          auditBox.className = "audit-box ok";
          auditBox.style.display = "block";
          auditBox.textContent = "Auditoría UCTP (oferta filtrada): 0 conflictos de sala (H2) y 0 conflictos de docente (H3).";
        } else {
          auditBox.className = "audit-box";
          auditBox.style.display = "block";
          const cuando = c => `${c.dia} M${c.modulo}${c.moduloCruce ? ` ↔ M${c.moduloCruce}` : ""}`;
          const resumen = [
            ...aud.salas.slice(0, 4).map(c => `Sala ${c.recurso} (${cuando(c)}: NRCs ${c.nrcs.join(", ")})`),
            ...aud.docentes.slice(0, 4).map(c => `Docente ${c.recurso} (${cuando(c)}: NRCs ${c.nrcs.join(", ")})`)
          ].join(" · ");
          auditBox.textContent = `Auditoría UCTP: ${nSalas} conflicto(s) de sala (H2) y ${nDoc} conflicto(s) de docente (H3) detectados. ${resumen}`;
        }
      }

      TABS = [{name:"Horario completo", grid:gCompleta, metricas:null}];
      horarios.forEach((h,i)=> TABS.push({name:`Horario alumno ${i+1}`, grid:h.grid, metricas:h.metricas}));
      activeTab = 0;

      renderLegend(filas, mencion);
      renderTabs();
      paintActive();

      // nota informativa
      const nCursos = new Set(filas.map(r=>String(r.CURSO||"").trim())).size;
      if(!especifico){
        note.style.display="block";
        note.textContent = MALLA
          ? "Se muestra el horario completo del programa. Elige un semestre para generar horarios de alumno sin topes."
          : "Se muestra el horario completo del programa. Carga la malla y elige un semestre para generar horarios de alumno sin topes.";
      } else if(horarios.length===0){
        note.style.display="block";
        note.textContent = `No se pudo armar un horario de alumno sin topes para este semestre: hay cursos cuyas únicas secciones se cruzan en el mismo módulo. El horario completo muestra todas las secciones.`;
      } else if(horarios.length < maxH){
        note.style.display="block";
        note.textContent = `Se generaron ${horarios.length} horario(s) de alumno sin topes. Algunos cursos tienen pocas secciones, lo que limita el total.`;
      } else {
        note.style.display="none";
      }

      document.getElementById("results").style.display="block";
      const extraOpt = (especifico && horarios.length && horarios[0].metricas)
        ? ` · Mejor opción: ${horarios[0].metricas.ventanas} ventana(s), ${horarios[0].metricas.diasActivos} día(s), f(x)=${horarios[0].metricas.penalizacion.toFixed(1)}` +
          (stats && stats.nodosPodados ? ` (${stats.nodosPodados} nodos podados)` : "")
        : "";
      hint.textContent = especifico
        ? `Listo: ${nCursos} curso(s), ${horarios.length} horario(s) de alumno generado(s)${extraOpt}.`
        : `Listo: horario completo de ${nCursos} curso(s).`;
      toast("Horarios generados.");
    }catch(e){
      console.error(e);
      mostrarHint(e instanceof ErrorArchivo ? e.message
        : "No se pudieron generar los horarios por un error inesperado. Revisa el archivo de datos o prueba con otro semestre.", true);
      toast("Ocurrió un error.", true);
    }
  }, 30);
}

// ============================================================
// UI: CARGA DE ARCHIVOS
// ============================================================
// La zona es un <label for> del input (visualmente oculto pero enfocable), así que el
// clic, el teclado (Tab + Enter/Espacio) y los lectores de pantalla abren el selector.
function setupDrop(dropId, inputId, onFile){
  const drop = document.getElementById(dropId), input = document.getElementById(inputId);
  input.onchange = ()=>{ if(input.files[0]) onFile(input.files[0]); input.value = ""; };
  ["dragenter","dragover"].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.add("drag");}));
  ["dragleave","drop"].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.remove("drag");}));
  drop.addEventListener("drop",e=>{ if(e.dataTransfer.files[0]) onFile(e.dataTransfer.files[0]); });
}
// Error con mensaje pensado para la persona usuaria (se muestra tal cual).
class ErrorArchivo extends Error {}
function readWorkbook(file){
  if(!/\.(xlsx|xls)$/i.test(file.name||"")){
    return Promise.reject(new ErrorArchivo(`«${file.name}» no es un Excel. Sube un archivo .xlsx (o .xls).`));
  }
  return new Promise((res,rej)=>{
    const r = new FileReader();
    r.onload = e=>{
      try{ res(XLSX.read(new Uint8Array(e.target.result), {type:"array"})); }
      catch(err){ console.error(err); rej(new ErrorArchivo(`No pude abrir «${file.name}»: el archivo está dañado o no es un Excel válido.`)); }
    };
    r.onerror = ()=>rej(new ErrorArchivo("No se pudo leer el archivo."));
    r.readAsArrayBuffer(file);
  });
}
function mensajeDe(e){
  return (e instanceof ErrorArchivo || /^(No |La |Formato )/.test(e.message||""))
    ? e.message
    : "Ocurrió un error inesperado al procesar el archivo. Revisa que sea la programación académica exportada de Banner.";
}

function poblarProgramas(){
  const cont = {};
  for(const r of DATA_ROWS) for(const t of progTokens(r.RESTRICCIONES_PROGRAMA)) cont[t]=(cont[t]||0)+1;
  const sel = document.getElementById("selProg");
  const ordenados = Object.entries(cont).sort((a,b)=>a[0].localeCompare(b[0]));
  if(!ordenados.length){
    throw new ErrorArchivo("El archivo no trae la columna «Restric. Cod.Programa» (o viene vacía): no sé a qué programa pertenece cada sección.");
  }
  sel.innerHTML = ordenados.map(([p,n])=>`<option value="${escapeHtml(p)}">${escapeHtml(p)} (${n})</option>`).join("");
  sel.disabled = false;
  if(PROG_AUTO && cont[PROG_AUTO]) sel.value = PROG_AUTO;
  poblarSemestres();
}
function poblarRangos(){
  const wrap = document.getElementById("fieldRango");
  const sel = document.getElementById("selRango");
  const cont = {};
  for(const r of DATA_ROWS){
    if(!r.FECHA_INICIO && !r.FECHA_FIN) continue;
    const k = rangoKeyDe(r);
    cont[k] = (cont[k]||0)+1;
  }
  const keys = Object.keys(cont);
  if(keys.length<=1){
    wrap.style.display = "none";
    sel.innerHTML = '<option value="TODOS">Todos</option>';
    sel.disabled = true;
    return;
  }
  const entries = keys.map(k=>{
    const [ini,fin] = k.split("|");
    let dias = null;
    if(ini && fin){ dias = Math.round((new Date(fin) - new Date(ini)) / 86400000); }
    return {k, ini, fin, n:cont[k], dias};
  }).sort((a,b)=> (a.ini||"").localeCompare(b.ini||""));
  wrap.style.display = "";
  sel.innerHTML = '<option value="TODOS">Todos los rangos</option>' + entries.map(e=>{
    const corto = (e.dias!=null && e.dias<=10) ? " ⚠ corto" : "";
    return `<option value="${escapeHtml(e.k)}">${escapeHtml(fmtDDMM(e.ini))} → ${escapeHtml(fmtDDMM(e.fin))} (${e.n})${corto}</option>`;
  }).join("");
  sel.disabled = false;
  sel.value = "TODOS";
}
function poblarSemestres(){
  const sel = document.getElementById("selSem");
  if(!MALLA){ sel.innerHTML='<option>Carga la malla</option>'; sel.disabled=true; return; }
  const prog = document.getElementById("selProg").value;
  const selMencion = document.getElementById("selMencion");
  const mencion = selMencion ? selMencion.value : "";
  // semestres con al menos un curso presente para este programa (y mención, si aplica)
  const present = new Set();
  for(const r of DATA_ROWS){
    if(!progTokens(r.RESTRICCIONES_PROGRAMA).includes(norm(prog))) continue;
    const s = semestreDe(r.CURSO, mencion);
    if(s!=null) present.add(s);
  }
  const sems = [...present].sort((a,b)=>a-b);
  sel.innerHTML = '<option value="TODOS">Todos</option>' + sems.map(s=>`<option value="${s}">${s}° Semestre</option>`).join("");
  sel.disabled = false;
}
function poblarMenciones(){
  const wrap = document.getElementById("fieldMencion");
  const sel = document.getElementById("selMencion");
  if(!wrap || !sel) return;
  if(!MALLA || !MALLA.mencionesList || !MALLA.mencionesList.length){
    wrap.style.display = "none";
    sel.innerHTML = '<option value="">—</option>';
    sel.disabled = true;
    return;
  }
  wrap.style.display = "";
  sel.innerHTML = '<option value="">(sin mención / tronco común)</option>'
    + MALLA.mencionesList.map(m=>`<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join("");
  sel.disabled = false;
}

function actualizarBoton(){
  document.getElementById("btnGen").disabled = !DATA_ROWS;
}

function mostrarHint(msg, esError){
  const hint = document.getElementById("hint");
  hint.textContent = msg;
  hint.classList.toggle("err", !!esError);
}

function cargarDatos(wb, nombre){
  const filas = parseDataFile(wb);
  if(!filas.length) throw new ErrorArchivo(`«${nombre}» no trae secciones: la tabla está vacía.`);
  const conHorario = filas.filter(r=>segmentosDeFila(r).length).length;
  const previas = DATA_ROWS;
  DATA_ROWS = filas;
  try{ poblarProgramas(); }
  catch(e){ DATA_ROWS = previas; if(previas) poblarProgramas(); throw e; }
  document.getElementById("dropData").classList.add("ok");
  document.getElementById("chipData").textContent = nombre;
  poblarRangos();
  actualizarBoton();
  const sinHorario = filas.length - conHorario;
  const extra = sinHorario ? ` ${sinHorario} de ${filas.length} filas no traen un horario reconocible (se listan, pero no ocupan módulos).` : "";
  mostrarHint((MALLA
    ? "Listo. Elige programa y semestre, y genera."
    : "Datos cargados. Carga la malla para filtrar por semestre, o genera con todos los cursos del programa.") + extra);
}

function cargarMalla(wb, nombre){
  const malla = parseMallaFile(wb);
  const nCodigos = Object.keys(malla.base).length + Object.values(malla.menciones).reduce((s,m)=>s+Object.keys(m).length,0);
  if(!nCodigos) throw new ErrorArchivo(`No encontré asignaturas en «${nombre}». La malla necesita columnas Semestre y Código (o bloques "1 SEM" con sus asignaturas).`);
  MALLA = malla;
  for(const k in _mallaKeyCache) delete _mallaKeyCache[k];
  const m = nombre.match(/UNAB\d+/i);
  if(m) PROG_AUTO = m[0].toUpperCase();
  document.getElementById("dropMalla").classList.add("ok");
  document.getElementById("chipMalla").textContent = nombre;
  poblarMenciones();
  if(DATA_ROWS){ poblarProgramas(); }
  toast(MALLA.mencionesList.length
    ? `Malla cargada: filtro por semestre y mención habilitado (${MALLA.mencionesList.length} menciones detectadas).`
    : "Malla cargada: filtro por semestre habilitado.");
}

setupDrop("dropData","fileData", async file=>{
  try{ cargarDatos(await readWorkbook(file), file.name); }
  catch(e){
    console.error(e);
    toast("No se pudo cargar el archivo de datos.", true);
    mostrarHint(mensajeDe(e), true);
  }
});

setupDrop("dropMalla","fileMalla", async file=>{
  try{ cargarMalla(await readWorkbook(file), file.name); }
  catch(e){
    console.error(e);
    toast("No se pudo cargar la malla.", true);
    mostrarHint(mensajeDe(e), true);
  }
});

// Archivos de ejemplo (los mismos que se pueden descargar como formato de referencia).
document.getElementById("btnEjemplo").addEventListener("click", async ()=>{
  const btn = document.getElementById("btnEjemplo");
  btn.disabled = true;
  try{
    const leer = async nombre=>{
      const r = await fetch("ejemplos/"+nombre);
      if(!r.ok) throw new ErrorArchivo("No pude descargar los archivos de ejemplo.");
      return XLSX.read(new Uint8Array(await r.arrayBuffer()), {type:"array"});
    };
    cargarMalla(await leer("malla_horarios_prueba.xlsx"), "malla_horarios_prueba.xlsx");
    cargarDatos(await leer("horarios_prueba.xlsx"), "horarios_prueba.xlsx");
    mostrarHint("Ejemplo cargado: programa ICINF, 2° semestre. Pulsa «Generar horarios».");
    const sel = document.getElementById("selSem");
    if([...sel.options].some(o=>o.value==="2")) sel.value = "2";
  }catch(e){
    console.error(e);
    mostrarHint(mensajeDe(e), true);
  }finally{
    btn.disabled = false;
  }
});

document.getElementById("btnMallaExistente").addEventListener("click", ()=>{
  SuiteMallaPicker.open({
    basePath: "../../shared/mallas/",
    onSelect: (data)=>{
      MALLA = {
        base: Object.fromEntries(data.cursos.map(c=>[c.codigo, c.semestre])),
        menciones: {},
        mencionesList: [],
      };
      for(const k in _mallaKeyCache) delete _mallaKeyCache[k];
      document.getElementById("dropMalla").classList.add("ok");
      document.getElementById("chipMalla").textContent = data.nombre;
      poblarMenciones();
      if(DATA_ROWS){ poblarProgramas(); }
      toast(`Malla de "${data.nombre}" aplicada: filtro por semestre habilitado.`);
    }
  });
});

document.getElementById("selProg").onchange = poblarSemestres;
document.getElementById("selMencion").onchange = poblarSemestres;
document.getElementById("btnGen").onclick = generar;
document.getElementById("btnExport").onclick = exportarExcel;
let stimer;
document.getElementById("search").oninput = ()=>{ clearTimeout(stimer); stimer=setTimeout(aplicarBusqueda,120); };

function toast(msg,err){
  const t=document.getElementById("toast");
  t.textContent=msg; t.className="toast show"+(err?" err":"");
  clearTimeout(t._t); t._t=setTimeout(()=>t.className="toast"+(err?" err":""),2600);
}
