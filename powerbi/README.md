# Dashboard ejecutivo de cartera en Power BI Desktop (local)

Complementa al panel operativo (`panel/cartera-maipo.html`). El panel sigue siendo la herramienta de gestión y
derivación de solicitudes; Power BI entrega la vista ejecutiva. Los dos leen **los mismos datos**: el paquete
`sistema.json` que arman `build_data.py`, `overlay_cartera.py` y `ledger.py` desde las planillas semanales.
Todo corre en el PC, sin Power BI Service ni servidor.

```
 Exportes del viernes (xls/xlsx)                       Power BI Desktop (.pbix local)
 planilla proyectos, SAGIR, DAF31/33, SGD                   ▲  Power Query lee CSV
          │                                                  │  (parámetro RutaDatos)
          ▼                                                  │
 build_data.py → overlay_cartera.py → ledger.py ──► sistema.json ──► exportar_powerbi.py ──► data/processed/*.csv
          (mismo proceso del panel)                    │                (valida el contrato)
                                                       └──► panel web (misma fuente)
```

## 1. Estructura en GitHub

| Ruta | Contenido | ¿Se sube a GitHub? |
|---|---|---|
| `data/raw/` | Exportes originales del viernes (planilla, SAGIR, DAF, SGD) | **No** (solo `.gitkeep`) |
| `data/panel/` | `sistema.json` y carpeta `estado/` del panel (salida de `ledger.py`) | **No** |
| `data/processed/` | CSV del modelo + `cartera_powerbi.xlsx` para macros/planillas | **No** |
| `powerbi/schemas/contrato.csv` | Contrato de datos (columnas, tipos, nulos, unidad) | Sí |
| `powerbi/scripts/exportar_powerbi.py` | Genera y valida las tablas | Sí |
| `powerbi/powerquery/*.pq` | Consultas M | Sí |
| `powerbi/dax/` | Tablas calculadas y medidas | Sí |
| `powerbi/actualizar.bat` | Actualización con doble clic (git pull + exportar) | Sí |

El repositorio es **público**: los montos, RUT, proveedores y BIP nunca se suben. El `.gitignore` bloquea
`data/*`, `*.csv` (salvo el contrato), `*.xls*`, `*.json` y `*.pbix`. El `.pbix` vive solo en el PC.

## 2. Contrato de datos (resumen; detalle en `schemas/contrato.csv`)

- **Claves:** `bip` es texto de 8 dígitos (nunca número: se perderían ceros y no cruzaría con SAGIR). `comuna` debe
  existir en `dim_comuna` (Buin, Calera de Tango, Paine, San Bernardo, Padre Hurtado, Regional). `subtitulo` es
  entero 22, 29, 31 o 33.
- **Moneda:** todos los montos en **CLP enteros**. M$ y MM$ solo se aplican al mostrar (segmentador *Unidad*).
- **Nulos:** montos nulos se cargan como 0; fechas nulas quedan vacías (nunca 01-01-1900); texto vacío → nulo.
  Unidad técnica vacía → `SIN UNIDAD TECNICA`. Situación vacía → `SIN SITUACION`.
- **Formato CSV:** UTF-8 con BOM, separador `;`, punto decimal, fechas `AAAA-MM-DD`.
- **Sub 22/29/31:** la planilla informa lo pagado en la columna *transferido*; el contrato lo separa en
  `monto_pagado_planilla` para no mezclarlo con transferencias Sub 33.
- **Categorías de solicitudes** (iguales a `pivCat()` del panel): `tr` transferido, `re` rendido, `pa` pagado (solo
  con egreso o acción de tesorería), `sin` cursado sin egreso, `tra` en trámite, `dev` devuelto a la bandeja del
  analista, `rec` rechazado, `rem` reemplazado (no suma).
- El script termina con error si falta una columna obligatoria, hay BIP o id duplicados, o una comuna o subtítulo
  no está en su dimensión. Los avisos (contratado > aprobado, rendido > transferido) no detienen la carga.

## 3. Configuración paso a paso

### 3.0 Lo más simple: informe listo (proyecto .pbip)
`powerbi/pbip/CarteraMaipo/` es el informe completo (modelo con tablas, relaciones y medidas, y 6 páginas) en
formato de proyecto de Power BI. Se regenera con `python powerbi/pbip/generar_pbip.py` (lee `dax/medidas.dax`) y
se entrega como `CarteraMaipo-informe.zip` junto con el Excel. Extraer en `C:\`, abrir `C:\CarteraMaipo\CarteraMaipo.pbip`
y presionar *Actualizar*. El parámetro `RutaExcel` apunta a `C:\CarteraMaipo\datos\cartera_powerbi.xlsx`.
Validación hecha: el modelo se lee y re-serializa con el serializador TMDL oficial de Microsoft
(Microsoft.AnalysisServices), y cada archivo del informe cumple los esquemas JSON publicados por Microsoft.
Los pasos 3.1 a 3.3 quedan para armarlo a mano.

### 3.1 GitHub en el PC (una vez)
1. Instalar **GitHub Desktop** (https://desktop.github.com; se instala en el perfil del usuario, normalmente sin
   permisos de administrador). Si el equipo institucional lo bloquea: en GitHub, botón *Code > Download ZIP* y
   descomprimir en la misma carpeta; repetir cuando haya cambios.
2. *File > Clone repository > URL* `https://github.com/lolopo76/gore` → carpeta local **`C:\CarteraMaipo\gore`**.
   Esta ruta fija es la que usa Power BI; si se elige otra, cambiar el parámetro `RutaDatos`.
3. (Opcional, para generar los CSV en el PC) Instalar Python 3.11+ desde python.org marcando *Add to PATH* y
   ejecutar en una terminal `pip install openpyxl`.

### 3.2 Datos de cada semana
- **Opción A (sin Python):** después de cada carga semanal del panel quedan `cartera_powerbi.xlsx` y los CSV listos en la carpeta del
  proyecto `Control Cartera Maipo/powerbi/processed/`. Descargarlos a `C:\CarteraMaipo\gore\data\processed\`.
- **Opción B (con Python):** copiar `Control Cartera Maipo/panel/data/sistema.json` y la carpeta
  `Control Cartera Maipo/panel/estado/` a `C:\CarteraMaipo\gore\data\panel\` y hacer doble clic en
  `powerbi\actualizar.bat` (hace `git pull`, genera los CSV y valida el contrato).

### 3.3 Power BI Desktop (una vez) – ruta recomendada: un solo Excel, sin pegar consultas
Todas las tablas vienen como hojas de `cartera_powerbi.xlsx`. Los nombres de las hojas son los nombres de tabla que
usan las medidas DAX: **no se renombran**.

1. Copiar `cartera_powerbi.xlsx` a `C:\CarteraMaipo\datos\` (cada viernes se reemplaza el mismo archivo).
2. Abrir Power BI Desktop con un informe en blanco. *Archivo > Opciones y configuración > Opciones*:
   - *Archivo actual > Carga de datos*: desmarcar **Fecha y hora automáticas** y desmarcar **Detectar
     automáticamente nuevas relaciones después de cargar los datos**. Aceptar.
3. *Inicio > Obtener datos > Libro de Excel* > elegir el archivo > en el navegador marcar las 11 hojas
   (`control_conciliacion`, `dim_categoria`, `dim_comuna`, `dim_corte`, `dim_estado`, `dim_proyecto`,
   `dim_subtitulo`, `dim_unidad_tecnica`, `fact_cartera`, `fact_solicitud`, `meta`) > **Cargar**.
4. *Modelado > Nueva tabla*, tres veces, pegando cada una de `dax/tablas.dax` (`Calendario`, `Unidad`) y luego
   `Medidas = ROW ( "x", 1 )`.
5. *Modelado > Administrar relaciones > Nueva*: crear las 10 relaciones de la sección 4 (la última, con
   `fact_solicitud[fecha_ejecucion]`, se crea con la casilla **Activar esta relación desmarcada**).
6. *Vista de consultas DAX* (icono de la izquierda) > pegar `dax/medidas.dax` completo > *Ejecutar* > clic en
   **Actualizar modelo con cambios** (aparece sobre la línea DEFINE). Debe mostrar la tabla de prueba por subtítulo.
7. Formatos: montos `#,0`; medidas `%` en porcentaje con 1 decimal; medidas *(vista)* `#,0.0`.
8. Tema: *Vista > Temas > Personalizar*: azul `#0f3a5d`, morado `#671CA8`, naranjo `#eb4606`.
9. Guardar como `C:\CarteraMaipo\Cartera Maipo.pbix` (**fuera** de la carpeta del repositorio).

**Ruta alternativa con CSV y Power Query (para quien ya maneje el Editor avanzado).** Crear el parámetro
`RutaDatos` (texto, ruta de `data\processed\` con `\` final) y, por cada archivo de `powerquery/` desde `01_`,
crear una *Consulta en blanco > Editor avanzado*, borrar el texto inicial, pegar el archivo y nombrar la consulta
como el archivo sin número (`fnLeerCsv`, `dim_proyecto`, `fact_cartera`, …). Los nombres quedan iguales a los de
la ruta Excel, así que los pasos 4 a 9 son los mismos.

### 3.4 Cada viernes
1. Panel: carga semanal habitual (planillas → `build_data` → `ledger`).
2. CSV: opción A u opción B de 3.2. Si `actualizar.bat` muestra *ERROR*, no actualizar Power BI.
3. Power BI: *Inicio > Actualizar*. Revisar el checklist de la sección 7 antes de sacar capturas o informes.

## 4. Modelo estrella

```
 dim_subtitulo ──────┐                              ┌──► fact_cartera (BIP × corte semanal) ◄── dim_corte
 dim_comuna ─────────┤                              │
 dim_unidad_tecnica ─┼──► dim_proyecto (1 x BIP) ───┤
 dim_estado ─────────┘                              └──► fact_solicitud (1 x trámite) ◄── dim_categoria
                                                              ▲   ▲ (inactiva: fecha_ejecucion)
                                                  Calendario ─┘───┘ (activa: fecha_derivacion)
 Unidad, Medidas, meta, control_conciliacion: sin relaciones
```

| Desde (1) | Hacia (*) | Dirección | Activa |
|---|---|---|---|
| dim_proyecto[bip] | fact_cartera[bip] | Única | Sí |
| dim_proyecto[bip] | fact_solicitud[bip] | Única | Sí |
| dim_subtitulo[subtitulo] | dim_proyecto[subtitulo] | Única | Sí |
| dim_comuna[comuna] | dim_proyecto[comuna] | Única | Sí |
| dim_unidad_tecnica[unidad_tecnica] | dim_proyecto[unidad_tecnica] | Única | Sí |
| dim_estado[situacion] | dim_proyecto[situacion] | Única | Sí |
| dim_corte[fecha_corte] | fact_cartera[fecha_corte] | Única | Sí |
| dim_categoria[categoria] | fact_solicitud[categoria] | Única | Sí |
| Calendario[Fecha] | fact_solicitud[fecha_derivacion] | Única | Sí |
| Calendario[Fecha] | fact_solicitud[fecha_ejecucion] | Única | **No** (se usa con `USERELATIONSHIP`) |

**Granularidad.** `fact_cartera` es una foto semanal (semiaditiva en el tiempo): las medidas toman solo el corte
seleccionado o el último, nunca suman cortes. `fact_solicitud` es aditiva: cada fila es un memo/trámite del libro de
movimientos. Las dimensiones de segmentación (subtítulo, comuna, unidad técnica, estado) cuelgan de `dim_proyecto`, que
filtra a los dos hechos; así un mismo segmentador sirve para la planilla y para los trámites sin relaciones
ambiguas ni bidireccionales. El estado usado para segmentar es el del corte vigente; la situación de cada corte
queda en `fact_cartera[situacion]` para ver la historia.

## 5. Medidas DAX clave (`dax/medidas.dax`)

| Grupo | Medidas |
|---|---|
| Cartera (planilla) | Iniciativas, Monto Aprobado, Monto Contratado, Monto Transferido (33), Monto Rendido, Monto Pagado Planilla (22/29/31), Monto Ejecutado Planilla |
| Ejecución y brechas | % Ejecución Presupuestaria (ejecutado/aprobado), % Ejecución sobre Contratado, % Contratación, Brecha Aprobado vs Contratado, Brecha Contratado vs Transferido, Por Transferir, Por Pagar |
| Rendición | Disponible por Rendir (transferido − rendido), % Rendición sobre Transferido |
| Avance y plazos | Avance Físico Promedio y Ponderado, Contratos por Vencer 30 días, Contratos Vencidos en Ejecución, Iniciativas Paralizadas |
| Derivación (analista) | Monto Derivado, Solicitudes Derivadas, Iniciativas Derivadas, Monto Pago Derivado, Monto Transferencia Derivada |
| Ejecución (tesorería) | Monto Ejecutado Tesorería, Monto Pagado Tesorería, Monto Transferido Tesorería, Monto Rendición Cursada, Monto Cursado sin Egreso, % Derivado Ejecutado, Brecha Derivado vs Ejecutado, Días Promedio Derivación a Ejecución |
| En trámite | Monto en Trámite, Solicitudes en Trámite, Monto Devuelto a Bandeja, Iniciativas en Proceso de Transferencia / de Pago / en Liberación de Fondos, Solicitudes en Trámite +30 días, Días Promedio en Trámite |

*Pagado* tiene dos lecturas que no se mezclan: **Pagado Planilla** (lo que informa la planilla regional) y
**Pagado Tesorería** (solo con egreso o acción de pago/anticipo, criterio del panel). *Derivado* es lo que el
analista envió (fecha del memo enviado); *Ejecutado* es lo que tesorería cursó (fecha de pago o curse).

## 6. Páginas del dashboard

Todas las páginas llevan en la parte superior: segmentadores **Subtítulo, Comuna, Unidad técnica, Estado, Corte,
Unidad (CLP/M$/MM$)** sincronizados (*Vista > Sincronizar segmentaciones*) y una tarjeta con `[Texto Corte]`.

1. **Resumen ejecutivo.** Tarjetas: Iniciativas, Aprobado, Contratado, Ejecutado Planilla, % Ejecución
   Presupuestaria, Por Transferir, Disponible por Rendir, Monto en Trámite. Columnas agrupadas por subtítulo
   (Aprobado / Contratado / Ejecutado). Matriz comuna × subtítulo con % ejecución y formato condicional. Anillo de
   iniciativas por estado (color `Color Estado`). Tarjetas de alerta: Contratos por Vencer 30 días, Vencidos,
   Paralizadas, Solicitudes en Trámite +30 días.
2. **Subtítulo 33 – Transferencias.** Filtro de página Subtítulo = 33. Embudo Aprobado → Contratado → Transferido →
   Rendido. Barras por unidad técnica con % Rendición (color `Color % Rendición`). Tabla de iniciativas con Por
   Transferir y Disponible por Rendir. Línea por Corte de Transferido y Rendido.
3. **Subtítulos 22 / 29 / 31 – Pagos.** Filtro Subtítulo ∈ {22, 29, 31}. Columnas por subtítulo de Contratado,
   Pagado Planilla y Pagado Tesorería. Tabla de pagos en trámite (Solicitudes, clase = pago) con días desde la
   derivación. Tarjetas Por Pagar y Monto Cursado sin Egreso.
4. **Trazabilidad de fondos y derivaciones.** Columnas por mes (Calendario[Mes Año]) de Monto Derivado vs Monto
   Ejecutado Tesorería. Barras apiladas por dim_categoria[nombre]. Medidor % Derivado Ejecutado. Tabla de solicitudes
   en trámite y devueltas (BIP, tipo, memo, monto, ubicación, días; color `Color Días en Trámite`). Tarjetas:
   Iniciativas Derivadas, Iniciativas en Liberación de Fondos, Días Promedio Derivación a Ejecución.
5. **Detalle por comuna e iniciativa (obtención de detalles).** Campo de obtención de detalles: `dim_proyecto[bip]`.
   Ficha (nombre, UT, situación, empresa, inicio, vencimiento, avance, última observación), tarjetas de montos,
   línea por corte (Aprobado, Contratado, Transferido/Pagado, Rendido) y tabla de todas sus solicitudes. Clic
   derecho en cualquier BIP de otra página > *Obtener detalles*.
6. **Control (oculta).** Tabla `control_conciliacion` y la misma tabla calculada con medidas, para el checklist.

## 7. Checklist de validación antes de publicar capturas o informes

1. `actualizar.bat` (o el script) terminó sin `ERROR`. Los avisos se leen y se aceptan o se corrigen en la planilla.
2. `[Texto Corte]` muestra la fecha de la última carga del panel (la del *Historial de cargas* del panel).
3. **Iniciativas** por subtítulo = conteo del panel (pestaña Proyectos, selector comuna + subtítulo).
4. Aprobado, Contratado, Transferido, Rendido y Pagado Planilla por subtítulo = página *Control* = `control_conciliacion`
   (diferencia 0). Si difieren, el modelo no se refrescó completo o un filtro de página quedó aplicado.
5. Monto en Trámite y Solicitudes en Trámite = pestaña *Movimientos por unidad técnica* del panel, mismo período,
   estado «En trámite» + «Devuelto a tu bandeja».
6. Pagado/Transferido Tesorería del mes = tarjetas del panel para el mismo mes (mismo criterio de egreso).
7. Ningún BIP en blanco en visuales (si aparece *(En blanco)*, hay solicitudes sin proyecto: revisar dim_proyecto).
8. Una iniciativa al azar por comuna: ficha de Power BI = ficha del panel (montos, situación, último memo).
9. Segmentador Unidad en la unidad del informe (M$ o MM$) y título de cada visual con esa unidad.
10. Guardar el `.pbix` y exportar el PDF con la fecha del corte en el nombre.

## 8. Límites conocidos

- El libro de movimientos cubre los trámites que vienen en los exportes SAGIR/DAF cargados (desde fines de 2025),
  no toda la historia: Pagado Tesorería no tiene por qué igualar a Pagado Planilla.
- Lo que se edita a mano en el panel (estado de gestión, notas, comentarios) vive en la base del panel y no entra en
  `sistema.json`, así que no aparece en Power BI.
- Padre Hurtado está en el contrato a pedido, pero pertenece a la Provincia de Talagante y hoy no hay iniciativas
  suyas en la planilla.
