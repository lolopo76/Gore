#!/usr/bin/env python3
"""Genera el informe Power BI listo para abrir (proyecto .pbip: modelo TMDL + informe PBIR).

El modelo lee cartera_powerbi.xlsx (salida de exportar_powerbi.py) desde el parámetro
RutaExcel. Las medidas salen de powerbi/dax/medidas.dax, así hay una sola definición.

Uso: python generar_pbip.py [carpeta_salida]   (por defecto powerbi/pbip/CarteraMaipo)
"""
import json
import os
import re
import shutil
import sys
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, '..'))
NOMBRE = 'CarteraMaipo'
RUTA_EXCEL = r'C:\CarteraMaipo\datos\cartera_powerbi.xlsx'
NS = uuid.UUID('6f1c0b7e-3c1e-4d0a-9a51-0c4f1a2b3c4d')

AZUL, MORADO, NARANJO = '#0f3a5d', '#671CA8', '#eb4606'

SCHEMA = 'https://developer.microsoft.com/json-schemas/fabric/'
V_REPORT, V_PAGE, V_VISUAL = '3.0.0', '2.0.0', '2.2.0'
THEME_VER = {'visual': '1.8.97', 'report': '2.0.97', 'page': '1.3.97'}


def uid(*partes):
    return str(uuid.uuid5(NS, '|'.join(partes)))


def hexid(*partes):
    return uuid.uuid5(NS, '|'.join(partes)).hex[:20]


# ---------------------------------------------------------------- modelo
T, I, N, D = 'text', 'int', 'dec', 'date'
TABLAS = {
    'dim_proyecto': [('bip', T), ('nombre', T), ('comuna', T), ('subtitulo', I), ('unidad_tecnica', T),
                     ('situacion', T), ('estado_grupo', T), ('empresa', T), ('marco', T), ('anio', I),
                     ('tipo_solicitud', T), ('inicio', D), ('duracion_dias', I), ('termino', D), ('vencimiento', D),
                     ('convenio', D), ('resolucion', T), ('fecha_resolucion', D), ('beneficiarios', I),
                     ('ultima_actualizacion', D), ('ultima_descripcion', T), ('en_corte_vigente', I)],
    'fact_cartera': [('fecha_corte', D), ('bip', T), ('situacion', T), ('monto_aprobado', I), ('monto_contratado', I),
                     ('monto_costo_total', I), ('monto_transferido', I), ('monto_rendido', I),
                     ('monto_pagado_planilla', I), ('avance_fisico', N)],
    'fact_solicitud': [('id_solicitud', T), ('bip', T), ('tipo_solicitud', T), ('clase', T), ('subtitulo_solicitud', I),
                       ('monto', I), ('memo', T), ('categoria', T), ('etapa', T), ('estado_sagir', T), ('ubicacion', T),
                       ('fecha_creado', D), ('fecha_derivacion', D), ('fecha_memo', D), ('fecha_ejecucion', D),
                       ('dias_derivacion_ejecucion', I), ('dias_desde_derivacion', I), ('egreso', T),
                       ('transaccion', T), ('proveedor', T), ('fuente', T), ('en_archivo', I), ('primera_carga', D)],
    'dim_subtitulo': [('subtitulo', I), ('descripcion', T), ('familia', T), ('mecanismo', T), ('etiqueta', T)],
    'dim_comuna': [('comuna', T), ('provincia', T), ('orden', I)],
    'dim_estado': [('situacion', T), ('estado_grupo', T), ('orden', I), ('semaforo', T)],
    'dim_unidad_tecnica': [('unidad_tecnica', T)],
    'dim_categoria': [('categoria', T), ('nombre', T), ('grupo', T), ('orden', I), ('regla', T)],
    'dim_corte': [('fecha_corte', D), ('tipo', T), ('es_vigente', I)],
    'meta': [('cargado', T), ('fecha_corte', D), ('generado', T), ('archivo_proyectos', T),
             ('archivo_transferencias', T), ('archivo_pagos', T)],
    'control_conciliacion': [('subtitulo', T), ('iniciativas', I), ('aprobado', I), ('contratado', I),
                             ('transferido', I), ('rendido', I), ('pagado_planilla', I), ('solicitudes_libro', I),
                             ('en_tramite_libro', I), ('ejecutado_libro', I)],
}
OCULTAS = {('fact_cartera', 'bip'), ('fact_solicitud', 'bip'), ('fact_cartera', 'fecha_corte')}
ORDEN_POR = {('dim_comuna', 'comuna'): 'orden', ('dim_estado', 'estado_grupo'): 'orden',
             ('dim_categoria', 'nombre'): 'orden', ('dim_subtitulo', 'etiqueta'): 'subtitulo'}
FORMATO_COL = {I: '0', N: '0.0', D: 'dd-mm-yyyy'}
M_TIPO = {T: 'type text', I: 'Int64.Type', N: 'type number', D: 'type date'}
TMDL_TIPO = {T: 'string', I: 'int64', N: 'double', D: 'dateTime'}
for c in ('monto_aprobado', 'monto_contratado', 'monto_costo_total', 'monto_transferido', 'monto_rendido',
          'monto_pagado_planilla'):
    FORMATO_COL[('fact_cartera', c)] = '#,0'
FORMATO_COL[('fact_solicitud', 'monto')] = '#,0'
for c in ('aprobado', 'contratado', 'transferido', 'rendido', 'pagado_planilla', 'en_tramite_libro', 'ejecutado_libro'):
    FORMATO_COL[('control_conciliacion', c)] = '#,0'

RELACIONES = [  # (desde: lado varios, hacia: lado uno, activa)
    ('fact_cartera', 'bip', 'dim_proyecto', 'bip', True),
    ('fact_solicitud', 'bip', 'dim_proyecto', 'bip', True),
    ('dim_proyecto', 'subtitulo', 'dim_subtitulo', 'subtitulo', True),
    ('dim_proyecto', 'comuna', 'dim_comuna', 'comuna', True),
    ('dim_proyecto', 'unidad_tecnica', 'dim_unidad_tecnica', 'unidad_tecnica', True),
    ('dim_proyecto', 'situacion', 'dim_estado', 'situacion', True),
    ('fact_cartera', 'fecha_corte', 'dim_corte', 'fecha_corte', True),
    ('fact_solicitud', 'categoria', 'dim_categoria', 'categoria', True),
    ('fact_solicitud', 'fecha_derivacion', 'Calendario', 'Fecha', True),
    ('fact_solicitud', 'fecha_ejecucion', 'Calendario', 'Fecha', False),
]


def q(nombre):
    """Nombre TMDL: entre comillas simples si no es un identificador simple."""
    return nombre if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', nombre) else "'" + nombre.replace("'", "''") + "'"


def bloque(texto, tabs):
    return '\n'.join(('\t' * tabs + l) if l.strip() else '' for l in texto.strip('\n').split('\n'))


def m_excel(tabla):
    cols = TABLAS[tabla]
    tipos = ',\n'.join(f'        {{"{c}", {M_TIPO[t]}}}' for c, t in cols)
    extra, final = '', 'Tipos'
    if tabla == 'dim_proyecto':
        extra = ',\n    Etiqueta = Table.AddColumn(Tipos, "proyecto", each Text.Combine({[bip], [nombre]}, " · "), type text)'
        final = 'Etiqueta'
    # Busca la tabla de Excel t_<hoja>; si el archivo no la trae (Excel antiguo), usa la hoja <hoja>
    # con la primera fila como encabezado. Si no hay ninguna, el error dice qué falta y dónde.
    return (f'let\n    Origen = Excel.Workbook(File.Contents(RutaExcel), true, true),\n'
            f'    ComoTabla = Table.SelectRows(Origen, each [Kind] = "Table" and Text.Lower([Item]) = "t_{tabla}"),\n'
            f'    ComoHoja = Table.SelectRows(Origen, each [Kind] = "Sheet" and Text.Lower(Text.Trim([Item])) = "{tabla}"),\n'
            f'    Datos = if Table.RowCount(ComoTabla) > 0 then ComoTabla{{0}}[Data]\n'
            f'        else if Table.RowCount(ComoHoja) > 0 then ComoHoja{{0}}[Data]\n'
            f'        else error Error.Record("Falta la hoja {tabla}", "El archivo " & RutaExcel & " no tiene la hoja {tabla}. Reemplácelo por el cartera_powerbi.xlsx más reciente."),\n'
            f'    Tipos = Table.TransformColumnTypes(Datos, {{\n{tipos}\n    }}){extra}\nin\n    {final}')


M_CALENDARIO = '''let
    Inicio = #date(2025, 1, 1),
    Fin = #date(Date.Year(DateTime.Date(DateTime.LocalNow())) + 1, 12, 31),
    Fechas = List.Dates(Inicio, Duration.Days(Fin - Inicio) + 1, #duration(1, 0, 0, 0)),
    Tabla = Table.FromList(Fechas, Splitter.SplitByNothing(), {"Fecha"}),
    Tipo = Table.TransformColumnTypes(Tabla, {{"Fecha", type date}}),
    ConAnio = Table.AddColumn(Tipo, "Año", each Date.Year([Fecha]), Int64.Type),
    ConMes = Table.AddColumn(ConAnio, "Mes", each Date.Month([Fecha]), Int64.Type),
    ConAnioMes = Table.AddColumn(ConMes, "AñoMes", each Date.Year([Fecha]) * 100 + Date.Month([Fecha]), Int64.Type),
    ConNombre = Table.AddColumn(ConAnioMes, "Mes Año", each Text.Proper(Date.ToText([Fecha], "MMM yyyy", "es-CL")), type text)
in
    ConNombre'''
M_UNIDAD = '''let
    Origen = #table(
        type table [Unidad = text, Divisor = Int64.Type, Orden = Int64.Type],
        {{"CLP", 1, 1}, {"M$", 1000, 2}, {"MM$", 1000000, 3}}
    )
in
    Origen'''
M_MEDIDAS = '''let
    Origen = #table(type table [x = text], {})
in
    Origen'''


def columna_tmdl(tabla, c, t, oculta=False, orden=None, clave=False):
    fmt = FORMATO_COL.get((tabla, c), FORMATO_COL.get(t))
    l = [f'\tcolumn {q(c)}', f'\t\tdataType: {TMDL_TIPO[t]}']
    if oculta:
        l.append('\t\tisHidden')
    if clave:
        l.append('\t\tisKey')
    if fmt:
        l.append(f'\t\tformatString: {fmt}')
    l += [f'\t\tlineageTag: {uid(tabla, c)}', '\t\tsummarizeBy: none', f'\t\tsourceColumn: {c}']
    if orden:
        l.append(f'\t\tsortByColumn: {q(orden)}')
    l += ['', '\t\tannotation SummarizationSetBy = Automatic']
    if t == D:
        l += ['', '\t\tannotation UnderlyingDateTimeDataType = Date']
    return '\n'.join(l)


def tabla_tmdl(nombre, cols, m, extra_cols=(), medidas='', categoria=None, oculta_tabla=False):
    l = [f'table {q(nombre)}']
    if categoria:
        l.append(f'\tdataCategory: {categoria}')
    if oculta_tabla:
        l.append('\tisHidden')
    l.append(f'\tlineageTag: {uid("tabla", nombre)}')
    l.append('')
    if medidas:
        l.append(medidas)
    for c, t in list(cols) + list(extra_cols):
        l.append(columna_tmdl(nombre, c, t, oculta=(nombre, c) in OCULTAS or (nombre == 'Medidas'),
                              orden=ORDEN_POR.get((nombre, c)), clave=(nombre == 'Calendario' and c == 'Fecha')))
        l.append('')
    l.append(f'\tpartition {q(nombre)} = m')
    l.append('\t\tmode: import')
    l.append('\t\tsource =')
    l.append(bloque(m, 4))
    l.append('')
    l.append('\tannotation PBI_ResultType = Table')
    return '\n'.join(l) + '\n'


def leer_medidas():
    texto = open(os.path.join(RAIZ, 'dax', 'medidas.dax'), encoding='utf-8').read()
    cuerpo = texto.split('DEFINE', 1)[1].split('\nEVALUATE', 1)[0]
    partes = re.split(r'^\s*MEASURE\s+Medidas\[([^\]]+)\]\s*=', cuerpo, flags=re.M)
    medidas = []
    for i in range(1, len(partes), 2):
        expr = partes[i + 1]
        lineas = [l.rstrip() for l in expr.strip('\n').split('\n') if not re.match(r'^\s*//', l) and l.strip()]
        sangria = min(len(l) - len(l.lstrip()) for l in lineas)
        expr = '\n'.join(l[sangria:] for l in lineas)
        medidas.append((partes[i].strip(), expr))
    return medidas


def formato_medida(n):
    if n.startswith('%') or n.startswith('Avance') or n == 'Meta 100%':
        return '0.0%'
    if n.startswith('Color') or n == 'Texto Corte':
        return None
    if n == 'Corte Vigente':
        return 'dd-mm-yyyy'
    if '(vista)' in n or n.startswith('Días'):
        return '#,0.0'
    return '#,0'


def carpeta_medida(n):
    if n in ('Corte Vigente', 'Divisor', 'Texto Corte', 'Meta 100%'):
        return '0 Control'
    if n.startswith('Color'):
        return '6 Formato'
    if '(vista)' in n:
        return '5 Vista (unidad elegida)'
    if any(k in n for k in ('Derivad', 'Tesorería', 'Rendición Cursada', 'sin Egreso', 'Ejecutado Tesorería')) or n.startswith('% Derivado'):
        return '3 Derivación y ejecución'
    if any(k in n for k in ('Trámite', 'Devuelto', 'Proceso', 'Liberación')):
        return '4 En trámite'
    return '1 Cartera (planilla)'


def medidas_tmdl(medidas):
    l = []
    for n, e in medidas:
        l.append(f'\tmeasure {q(n)} =')
        l.append(bloque(e, 3))
        fmt = formato_medida(n)
        if fmt:
            l.append(f'\t\tformatString: {fmt}')
        l.append(f'\t\tdisplayFolder: {carpeta_medida(n)}')
        l.append(f'\t\tlineageTag: {uid("medida", n)}')
        l.append('')
    return '\n'.join(l)


def escribir(ruta, contenido):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    if not isinstance(contenido, str):
        contenido = json.dumps(contenido, ensure_ascii=False, indent=2)
    with open(ruta, 'w', encoding='utf-8', newline='\n') as f:
        f.write(contenido if contenido.endswith('\n') else contenido + '\n')


def generar_modelo(sm):
    medidas = leer_medidas() + [('Meta 100%', '1')]
    d = os.path.join(sm, 'definition')
    escribir(os.path.join(d, 'database.tmdl'), 'database\n\tcompatibilityLevel: 1601\n')
    orden = ['RutaExcel'] + list(TABLAS) + ['Calendario', 'Unidad', 'Medidas']
    tablas = list(TABLAS) + ['Calendario', 'Unidad', 'Medidas']
    escribir(os.path.join(d, 'model.tmdl'), '\n'.join([
        'model Model', '\tculture: es-CL', '\tdefaultPowerBIDataSourceVersion: powerBI_V3',
        '\tsourceQueryCulture: es-CL', '\tdataAccessOptions', '\t\tlegacyRedirects', '\t\treturnErrorValuesAsNull', '',
        'annotation __PBI_TimeIntelligenceEnabled = 0', '',
        'annotation PBI_QueryOrder = ' + json.dumps(orden, ensure_ascii=False), '',
        'annotation PBI_ProTooling = ["DevMode"]', ''] + [f'ref table {q(t)}' for t in tablas] +
        ['']))
    escribir(os.path.join(d, 'expressions.tmdl'),
             f'expression RutaExcel = "{RUTA_EXCEL}" meta [IsParameterQuery = true, Type = "Text", '
             f'IsParameterQueryRequired = true]\n\tlineageTag: {uid("expr", "RutaExcel")}\n\n'
             '\tannotation PBI_ResultType = Text\n')
    rel = []
    for a, ac, b, bc, activa in RELACIONES:
        rel.append(f'relationship {uid("rel", a, ac, b, bc)}')
        if not activa:
            rel.append('\tisActive: false')
        rel += [f'\tfromColumn: {q(a)}.{q(ac)}', f'\ttoColumn: {q(b)}.{q(bc)}', '']
    escribir(os.path.join(d, 'relationships.tmdl'), '\n'.join(rel))
    td = os.path.join(d, 'tables')
    for t in TABLAS:
        extra = [('proyecto', T)] if t == 'dim_proyecto' else []
        escribir(os.path.join(td, f'{t}.tmdl'), tabla_tmdl(t, TABLAS[t], m_excel(t), extra))
    escribir(os.path.join(td, 'Calendario.tmdl'), tabla_tmdl(
        'Calendario', [('Fecha', D), ('Año', I), ('Mes', I), ('AñoMes', I), ('Mes Año', T)], M_CALENDARIO,
        categoria='Time'))
    escribir(os.path.join(td, 'Unidad.tmdl'), tabla_tmdl('Unidad', [('Unidad', T), ('Divisor', I), ('Orden', I)], M_UNIDAD))
    escribir(os.path.join(td, 'Medidas.tmdl'), tabla_tmdl('Medidas', [('x', T)], M_MEDIDAS,
                                                         medidas=medidas_tmdl(medidas)))
    escribir(os.path.join(sm, 'definition.pbism'), {
        '$schema': SCHEMA + 'item/semanticModel/definitionProperties/1.0.0/schema.json', 'version': '4.0', 'settings': {}})
    escribir(os.path.join(sm, '.platform'), {
        '$schema': SCHEMA + 'gitIntegration/platformProperties/2.0.0/schema.json',
        'metadata': {'type': 'SemanticModel', 'displayName': NOMBRE},
        'config': {'version': '2.0', 'logicalId': uid('sm')}})
    return medidas


# Orden de columnas "Mes Año" por "AñoMes" y "Unidad" por "Orden"
ORDEN_POR[('Calendario', 'Mes Año')] = 'AñoMes'
ORDEN_POR[('Unidad', 'Unidad')] = 'Orden'
FORMATO_COL[('Calendario', 'Año')] = '0'


# ---------------------------------------------------------------- informe
def lit(v):
    return {'expr': {'Literal': {'Value': v}}}


def txt(s):
    return "'" + s.replace("'", "''") + "'"


def col(e, p):
    return {'Column': {'Expression': {'SourceRef': {'Entity': e}}, 'Property': p}}


def mea(p):
    return {'Measure': {'Expression': {'SourceRef': {'Entity': 'Medidas'}}, 'Property': p}}


def proy(f):
    k = 'Column' if 'Column' in f else 'Measure'
    e, p = f[k]['Expression']['SourceRef']['Entity'], f[k]['Property']
    return {'field': f, 'queryRef': f'{e}.{p}', 'nativeQueryRef': p}


def filtro_in(nombre, e, p, valores):
    return {
        'name': nombre, 'field': col(e, p), 'type': 'Categorical',
        'filter': {'Version': 2, 'From': [{'Name': 'f', 'Entity': e, 'Type': 0}],
                   'Where': [{'Condition': {'In': {
                       'Expressions': [{'Column': {'Expression': {'SourceRef': {'Source': 'f'}}, 'Property': p}}],
                       'Values': [[{'Literal': {'Value': v}}] for v in valores]}}}]},
        'howCreated': 'User'}


class Pagina:
    def __init__(self, clave, titulo):
        self.clave, self.titulo, self.visuales, self.filtros, self.binding = clave, titulo, [], [], None
        self.name = 'p' + hexid('pagina', clave)

    def visual(self, tipo, x, y, w, h, roles=None, titulo=None, objects=None, filtros=None, orden=None):
        n = len(self.visuales)
        v = {'visualType': tipo}
        if roles:
            v['query'] = {'queryState': {r: {'projections': [proy(f) for f in fs]} for r, fs in roles.items()}}
            if orden:
                v['query']['sortDefinition'] = {'sort': [{'field': orden[0], 'direction': orden[1]}]}
        if objects:
            v['objects'] = objects
        if titulo:
            v['visualContainerObjects'] = {'title': [{'properties': {
                'show': lit('true'), 'text': lit(txt(titulo)), 'fontColor': {'solid': {'color': lit(txt(AZUL))}},
                'bold': lit('true')}}]}
        v['drillFilterOtherVisuals'] = True
        c = {'$schema': SCHEMA + f'item/report/definition/visualContainer/{V_VISUAL}/schema.json',
             'name': hexid('visual', self.clave, str(n)),
             'position': {'x': x, 'y': y, 'z': (n + 1) * 1000, 'height': h, 'width': w, 'tabOrder': n * 1000},
             'visual': v}
        if filtros:
            c['filterConfig'] = {'filters': filtros}
        self.visuales.append(c)

    def tarjeta(self, x, y, w, h, medida, tam='20D'):
        self.visual('card', x, y, w, h, {'Values': [mea(medida)]}, objects={
            'labels': [{'properties': {'fontSize': lit(tam), 'color': {'solid': {'color': lit(txt(AZUL))}}}}],
            'categoryLabels': [{'properties': {'show': lit('true')}}]})

    def texto(self, x, y, w, h, s, tam='18pt', color=AZUL, negrita=True):
        st = {'fontFamily': 'Segoe UI', 'fontSize': tam, 'color': color}
        if negrita:
            st['fontWeight'] = 'bold'
        self.visual('textbox', x, y, w, h, objects={'general': [{'properties': {
            'paragraphs': [{'textRuns': [{'value': s, 'textStyle': st}]}]}}]})

    def segmentador(self, x, y, w, h, campo, titulo):
        self.visual('slicer', x, y, w, h, {'Values': [campo]}, titulo=titulo, objects={
            'data': [{'properties': {'mode': lit("'Dropdown'")}}],
            'header': [{'properties': {'show': lit('false')}}]})


def encabezado(p, subtitulo, slicers):
    p.texto(16, 6, 860, 46, p.titulo)
    p.visual('card', 884, 6, 380, 46, {'Values': [mea('Texto Corte')]}, objects={
        'labels': [{'properties': {'fontSize': lit('11D'), 'color': {'solid': {'color': lit(txt(MORADO))}}}}],
        'categoryLabels': [{'properties': {'show': lit('false')}}]})
    ancho = (1248 - 8 * (len(slicers) - 1)) / len(slicers)
    for i, (campo, t) in enumerate(slicers):
        p.segmentador(16 + i * (ancho + 8), 58, ancho, 58, campo, t)


def fila_tarjetas(p, y, medidas, h=84):
    w = (1248 - 8 * (len(medidas) - 1)) / len(medidas)
    for i, m in enumerate(medidas):
        p.tarjeta(16 + i * (w + 8), y, w, h, m)


S_SUB = (col('dim_subtitulo', 'etiqueta'), 'Subtítulo')
S_COM = (col('dim_comuna', 'comuna'), 'Comuna')
S_UT = (col('dim_unidad_tecnica', 'unidad_tecnica'), 'Unidad técnica')
S_EST = (col('dim_estado', 'estado_grupo'), 'Estado')
S_CORTE = (col('dim_corte', 'fecha_corte'), 'Corte semanal')
S_UNI = (col('Unidad', 'Unidad'), 'Unidad (por defecto MM$)')
S_ANIO = (col('Calendario', 'Año'), 'Año')

SOL = lambda c: col('fact_solicitud', c)
PRO = lambda c: col('dim_proyecto', c)


def paginas():
    ps = []
    # 1. Resumen ejecutivo
    p = Pagina('resumen', 'Resumen ejecutivo · Cartera Provincia de Maipo')
    encabezado(p, None, [S_SUB, S_COM, S_UT, S_EST, S_CORTE, S_UNI])
    fila_tarjetas(p, 124, ['Iniciativas', 'Aprobado (vista)', 'Contratado (vista)', 'Ejecutado Planilla (vista)',
                           '% Ejecución Presupuestaria', 'Por Transferir (vista)', 'Disponible por Rendir (vista)',
                           'En Trámite (vista)'])
    p.visual('clusteredColumnChart', 16, 216, 600, 250,
             {'Category': [col('dim_subtitulo', 'etiqueta')],
              'Y': [mea('Aprobado (vista)'), mea('Contratado (vista)'), mea('Ejecutado Planilla (vista)')]},
             titulo='Aprobado, contratado y ejecutado por subtítulo')
    p.visual('pivotTable', 624, 216, 400, 250,
             {'Rows': [col('dim_comuna', 'comuna')], 'Columns': [col('dim_subtitulo', 'etiqueta')],
              'Values': [mea('% Ejecución Presupuestaria')]}, titulo='% de ejecución por comuna y subtítulo')
    p.visual('donutChart', 1032, 216, 232, 250,
             {'Category': [col('dim_estado', 'estado_grupo')], 'Y': [mea('Iniciativas')]}, titulo='Iniciativas por estado')
    fila_tarjetas(p, 474, ['Contratos por Vencer 30 días', 'Contratos Vencidos en Ejecución', 'Iniciativas Paralizadas',
                           'Solicitudes en Trámite +30 días'], h=76)
    p.visual('tableEx', 16, 558, 1248, 154,
             {'Values': [col('dim_comuna', 'comuna'), mea('Iniciativas'), mea('Aprobado (vista)'),
                         mea('Contratado (vista)'), mea('Ejecutado Planilla (vista)'), mea('% Ejecución Presupuestaria'),
                         mea('Por Transferir (vista)'), mea('Disponible por Rendir (vista)'), mea('En Trámite (vista)')]},
             titulo='Resumen por comuna')
    ps.append(p)

    # 2. Subtítulo 33
    p = Pagina('sub33', 'Subtítulo 33 · Transferencias y rendiciones')
    p.filtros.append(filtro_in('Fsub33', 'dim_subtitulo', 'subtitulo', ['33L']))
    encabezado(p, '33', [S_COM, S_UT, S_EST, S_CORTE, S_UNI])
    fila_tarjetas(p, 124, ['Iniciativas', 'Contratado (vista)', 'Transferido (vista)', 'Rendido (vista)',
                           'Por Transferir (vista)', 'Disponible por Rendir (vista)', '% Rendición sobre Transferido'])
    p.visual('clusteredBarChart', 16, 216, 400, 240,
             {'Y': [mea('Aprobado (vista)'), mea('Contratado (vista)'), mea('Transferido (vista)'), mea('Rendido (vista)')]},
             titulo='De lo aprobado a lo rendido')
    p.visual('clusteredBarChart', 424, 216, 400, 240,
             {'Category': [col('dim_unidad_tecnica', 'unidad_tecnica')], 'Y': [mea('% Rendición sobre Transferido')]},
             titulo='% rendido sobre lo transferido, por unidad técnica')
    p.visual('lineChart', 832, 216, 432, 240,
             {'Category': [col('dim_corte', 'fecha_corte')], 'Y': [mea('Transferido (vista)'), mea('Rendido (vista)')]},
             titulo='Evolución semanal (planilla)')
    p.visual('tableEx', 16, 464, 1248, 248,
             {'Values': [PRO('bip'), PRO('nombre'), PRO('comuna'), PRO('situacion'), mea('Contratado (vista)'),
                         mea('Transferido (vista)'), mea('Rendido (vista)'), mea('Por Transferir (vista)'),
                         mea('Disponible por Rendir (vista)'), mea('% Rendición sobre Transferido')]},
             titulo='Iniciativas Sub 33', orden=(mea('Por Transferir (vista)'), 'Descending'))
    ps.append(p)

    # 3. Subtítulos 22/29/31
    p = Pagina('pagos', 'Subtítulos 22 · 29 · 31 · Pagos')
    p.filtros.append(filtro_in('Fpagos', 'dim_subtitulo', 'subtitulo', ['22L', '29L', '31L']))
    encabezado(p, None, [S_SUB, S_COM, S_UT, S_EST, S_CORTE, S_UNI])
    fila_tarjetas(p, 124, ['Iniciativas', 'Contratado (vista)', 'Pagado Planilla (vista)', 'Pagado Tesorería (vista)',
                           'Por Pagar (vista)', 'Cursado sin Egreso (vista)'])
    p.visual('clusteredColumnChart', 16, 216, 620, 240,
             {'Category': [col('dim_subtitulo', 'etiqueta')],
              'Y': [mea('Contratado (vista)'), mea('Pagado Planilla (vista)'), mea('Pagado Tesorería (vista)')]},
             titulo='Contratado, pagado según planilla y pagado con egreso')
    p.visual('tableEx', 644, 216, 620, 240,
             {'Values': [PRO('bip'), PRO('nombre'), mea('Contratado (vista)'), mea('Pagado Planilla (vista)'),
                         mea('Por Pagar (vista)')]},
             titulo='Iniciativas con saldo por pagar', orden=(mea('Por Pagar (vista)'), 'Descending'))
    p.visual('tableEx', 16, 464, 1248, 248,
             {'Values': [SOL('bip'), SOL('tipo_solicitud'), SOL('memo'), SOL('monto'), SOL('ubicacion'),
                         SOL('fecha_derivacion'), SOL('dias_desde_derivacion'), col('dim_categoria', 'nombre')]},
             titulo='Pagos en trámite (derivados, sin curse)',
             filtros=[filtro_in('Ftram3', 'fact_solicitud', 'categoria', ["'tra'", "'dev'"])])
    ps.append(p)

    # 4. Trazabilidad
    p = Pagina('traza', 'Trazabilidad de fondos y derivaciones')
    encabezado(p, None, [S_SUB, S_COM, S_UT, S_EST, S_ANIO, S_UNI])
    fila_tarjetas(p, 124, ['Iniciativas Derivadas', 'Derivado (vista)', 'Ejecutado Tesorería (vista)',
                           'En Trámite (vista)', 'Iniciativas en Liberación de Fondos',
                           'Días Promedio Derivación a Ejecución'])
    p.visual('clusteredColumnChart', 16, 216, 820, 240,
             {'Category': [col('Calendario', 'Mes Año')],
              'Y': [mea('Derivado (vista)'), mea('Ejecutado Tesorería (vista)')]},
             titulo='Derivado por el analista vs ejecutado por tesorería, por mes')
    p.visual('gauge', 844, 216, 420, 240,
             {'Y': [mea('% Derivado Ejecutado')], 'MaxValue': [mea('Meta 100%')]},
             titulo='% de lo derivado que ya se ejecutó')
    p.visual('clusteredBarChart', 16, 464, 400, 248,
             {'Category': [col('dim_categoria', 'nombre')], 'Y': [mea('Solicitudes Monto (vista)')]},
             titulo='Solicitudes por estado del trámite')
    p.visual('tableEx', 424, 464, 840, 248,
             {'Values': [SOL('bip'), SOL('tipo_solicitud'), SOL('memo'), SOL('monto'), SOL('ubicacion'),
                         SOL('fecha_derivacion'), SOL('dias_desde_derivacion'), col('dim_categoria', 'nombre')]},
             titulo='En trámite y devueltas',
             filtros=[filtro_in('Ftram4', 'fact_solicitud', 'categoria', ["'tra'", "'dev'"])],
             orden=(SOL('dias_desde_derivacion'), 'Descending'))
    ps.append(p)

    # 5. Detalle por iniciativa (obtención de detalles por BIP)
    p = Pagina('detalle', 'Detalle por comuna e iniciativa')
    p.filtros.append({'name': 'Fbip', 'field': PRO('bip'), 'type': 'Categorical', 'howCreated': 'User'})
    p.binding = {'name': 'DetalleBIP', 'type': 'Drillthrough', 'parameters': [
        {'name': 'Param_Fbip', 'boundFilter': 'Fbip', 'fieldExpr': PRO('bip')}]}
    encabezado(p, None, [S_COM, S_SUB, (PRO('proyecto'), 'Iniciativa (BIP · nombre)'), S_UNI])
    fila_tarjetas(p, 124, ['Aprobado (vista)', 'Contratado (vista)', 'Transferido (vista)', 'Rendido (vista)',
                           'Pagado Planilla (vista)', 'Avance Físico Promedio'])
    p.visual('tableEx', 16, 216, 620, 240,
             {'Values': [PRO('bip'), PRO('nombre'), PRO('unidad_tecnica'), PRO('situacion'), PRO('empresa'),
                         PRO('inicio'), PRO('vencimiento')]}, titulo='Ficha')
    p.visual('lineChart', 644, 216, 620, 240,
             {'Category': [col('dim_corte', 'fecha_corte')],
              'Y': [mea('Aprobado (vista)'), mea('Contratado (vista)'), mea('Ejecutado Planilla (vista)'),
                    mea('Rendido (vista)')]}, titulo='Evolución por corte semanal')
    p.visual('tableEx', 16, 464, 1248, 248,
             {'Values': [SOL('bip'), SOL('tipo_solicitud'), SOL('memo'), SOL('monto'), col('dim_categoria', 'nombre'),
                         SOL('estado_sagir'), SOL('ubicacion'), SOL('fecha_derivacion'), SOL('fecha_ejecucion'),
                         SOL('egreso')]}, titulo='Solicitudes de la iniciativa',
             orden=(SOL('fecha_derivacion'), 'Descending'))
    ps.append(p)

    # 6. Conciliación
    p = Pagina('control', 'Control y conciliación con el panel')
    p.texto(16, 6, 1248, 46, p.titulo)
    p.texto(16, 56, 1248, 60, 'Antes de publicar capturas: cada fila de la tabla de control (calculada al exportar) '
            'debe ser igual a la tabla calculada con las medidas, y ambas iguales al panel para el mismo corte.',
            tam='11pt', color='#333333', negrita=False)
    p.visual('tableEx', 16, 124, 1248, 240,
             {'Values': [col('control_conciliacion', c) for c, _ in TABLAS['control_conciliacion']]},
             titulo='Totales de control (exportación)')
    p.visual('pivotTable', 16, 372, 1248, 240,
             {'Rows': [col('dim_subtitulo', 'etiqueta')],
              'Values': [mea('Iniciativas'), mea('Monto Aprobado'), mea('Monto Contratado'), mea('Monto Transferido'),
                         mea('Monto Rendido'), mea('Monto Pagado Planilla'), mea('Monto en Trámite'),
                         mea('Monto Derivado Ya Ejecutado')]},
             titulo='Mismos totales calculados con las medidas (corte vigente)')
    ps.append(p)
    return ps


TEMA = {
    'name': 'GORE Maipo',
    'dataColors': [AZUL, MORADO, NARANJO, '#3d7ab8', '#9b6fd0', '#f08a5d', '#2E7D32', '#F9A825', '#C62828', '#6b7a8f'],
    'background': '#FFFFFF', 'foreground': '#1f2a37', 'tableAccent': MORADO,
    'good': '#2E7D32', 'neutral': '#F9A825', 'bad': '#C62828',
    'maximum': MORADO, 'center': '#c9b3e6', 'minimum': '#f3eefa',
}


def generar_informe(rp):
    d = os.path.join(rp, 'definition')
    escribir(os.path.join(rp, 'definition.pbir'), {
        '$schema': SCHEMA + 'item/report/definitionProperties/2.0.0/schema.json', 'version': '4.0',
        'datasetReference': {'byPath': {'path': f'../{NOMBRE}.SemanticModel'}}})
    escribir(os.path.join(rp, '.platform'), {
        '$schema': SCHEMA + 'gitIntegration/platformProperties/2.0.0/schema.json',
        'metadata': {'type': 'Report', 'displayName': NOMBRE},
        'config': {'version': '2.0', 'logicalId': uid('report')}})
    escribir(os.path.join(d, 'version.json'), {
        '$schema': SCHEMA + 'item/report/definition/versionMetadata/1.0.0/schema.json', 'version': '2.0.0'})
    escribir(os.path.join(d, 'report.json'), {
        '$schema': SCHEMA + f'item/report/definition/report/{V_REPORT}/schema.json',
        'themeCollection': {
            'baseTheme': {'name': 'CY24SU10', 'reportVersionAtImport': THEME_VER, 'type': 'SharedResources'},
            'customTheme': {'name': 'GOREMaipo.json', 'reportVersionAtImport': THEME_VER, 'type': 'RegisteredResources'}},
        'resourcePackages': [
            {'name': 'SharedResources', 'type': 'SharedResources',
             'items': [{'name': 'CY24SU10', 'path': 'BaseThemes/CY24SU10.json', 'type': 'BaseTheme'}]},
            {'name': 'RegisteredResources', 'type': 'RegisteredResources',
             'items': [{'name': 'GOREMaipo.json', 'path': 'GOREMaipo.json', 'type': 'CustomTheme'}]}],
        'settings': {'useStylableVisualContainerHeader': True, 'defaultFilterActionIsDataFilter': True,
                     'defaultDrillFilterOtherVisuals': True, 'allowChangeFilterTypes': True,
                     'allowInlineExploration': True, 'useEnhancedTooltips': True}})
    escribir(os.path.join(rp, 'StaticResources', 'RegisteredResources', 'GOREMaipo.json'), TEMA)
    base = os.path.join(AQUI, 'recursos', 'CY24SU10.json')
    destino = os.path.join(rp, 'StaticResources', 'SharedResources', 'BaseThemes', 'CY24SU10.json')
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    shutil.copyfile(base, destino)
    ps = paginas()
    escribir(os.path.join(d, 'pages', 'pages.json'), {
        '$schema': SCHEMA + 'item/report/definition/pagesMetadata/1.0.0/schema.json',
        'pageOrder': [p.name for p in ps], 'activePageName': ps[0].name})
    for p in ps:
        pj = {'$schema': SCHEMA + f'item/report/definition/page/{V_PAGE}/schema.json', 'name': p.name,
              'displayName': p.titulo.split(' · ')[0] if p.clave != 'pagos' else 'Subtítulos 22 · 29 · 31',
              'displayOption': 'FitToPage', 'height': 720, 'width': 1280}
        if p.clave == 'sub33':
            pj['displayName'] = 'Subtítulo 33'
        if p.filtros:
            pj['filterConfig'] = {'filters': p.filtros}
        if p.binding:
            pj['pageBinding'] = p.binding
        escribir(os.path.join(d, 'pages', p.name, 'page.json'), pj)
        for v in p.visuales:
            escribir(os.path.join(d, 'pages', p.name, 'visuals', v['name'], 'visual.json'), v)
    return ps


def main():
    salida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, NOMBRE)
    if os.path.isdir(salida):
        for n in (f'{NOMBRE}.SemanticModel', f'{NOMBRE}.Report'):
            shutil.rmtree(os.path.join(salida, n), ignore_errors=True)
    os.makedirs(salida, exist_ok=True)
    escribir(os.path.join(salida, f'{NOMBRE}.pbip'), {
        '$schema': SCHEMA + 'pbip/pbipProperties/1.0.0/schema.json', 'version': '1.0',
        'artifacts': [{'report': {'path': f'{NOMBRE}.Report'}}], 'settings': {'enableAutoRecovery': True}})
    escribir(os.path.join(salida, '.gitignore'), '**/.pbi/localSettings.json\n**/.pbi/cache.abf\n')
    medidas = generar_modelo(os.path.join(salida, f'{NOMBRE}.SemanticModel'))
    ps = generar_informe(os.path.join(salida, f'{NOMBRE}.Report'))
    print(f'{salida}: {len(TABLAS) + 3} tablas, {len(RELACIONES)} relaciones, {len(medidas)} medidas, '
          f'{len(ps)} páginas, {sum(len(p.visuales) for p in ps)} visuales')


if __name__ == '__main__':
    main()
