#!/usr/bin/env python3
"""Genera las tablas del modelo Power BI desde los mismos datos del panel.

Fuente única: el paquete data/sistema.json que arman build_data.py + ledger.py
(planilla de proyectos, SAGIR, DAF31/DAF33). Las fotos semanales anteriores salen
de panel/estado/antes_<fecha>/proyectos_prev.json.

Uso:
  python exportar_powerbi.py --sistema <sistema.json> --estado <panel/estado> --salida <data/processed> [--xlsx]

Escribe CSV en UTF-8 con BOM, separador ';' y punto decimal (Power Query los lee
con cultura en-US). Con --xlsx también escribe cartera_powerbi.xlsx (una hoja por
tabla) para macros VBA o planillas existentes. Valida el contrato de
powerbi/schemas/contrato.csv y termina con código 1 si hay errores.
"""
import argparse
import csv
import json
import os
import re
import sys
from datetime import date, datetime, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
CONTRATO = os.path.join(AQUI, '..', 'schemas', 'contrato.csv')

SUBTITULOS = [
    (22, 'Bienes y servicios de consumo', 'Pagos', 'Pago directo a proveedor'),
    (29, 'Adquisición de activos no financieros', 'Pagos', 'Pago directo a proveedor'),
    (31, 'Iniciativas de inversión', 'Pagos', 'Pago directo a proveedor'),
    (33, 'Transferencias de capital', 'Transferencias', 'Transferencia a la unidad técnica y rendición'),
]
COMUNAS = [
    ('Buin', 'Maipo'), ('Calera de Tango', 'Maipo'), ('Paine', 'Maipo'),
    ('San Bernardo', 'Maipo'), ('Padre Hurtado', 'Talagante'), ('Regional', 'Regional'),
]
ESTADOS = {  # situación de la planilla -> (grupo ejecutivo, orden, semáforo)
    'POR LICITAR': ('Preinversión / licitación', 1, 'ámbar'),
    'EN REEVALUACION': ('Preinversión / licitación', 1, 'ámbar'),
    'EN LICITACION': ('Preinversión / licitación', 1, 'ámbar'),
    'ADJUDICADO': ('En ejecución', 2, 'verde'),
    'EN EJECUCION': ('En ejecución', 2, 'verde'),
    'OBRA PARALIZADA': ('Paralizado', 3, 'rojo'),
    'TERMINADO OBRAS': ('Terminado', 4, 'verde'),
    'TERMINADO': ('Terminado', 4, 'verde'),
    'ENVIADO A CIERRE FINANCIERO': ('En cierre / cerrado', 5, 'verde'),
    'CERRADO CONTABLE': ('En cierre / cerrado', 5, 'verde'),
    'PENDIENTE CIERRE': ('En cierre / cerrado', 5, 'verde'),
    'NO SE EJECUTARA': ('No se ejecutará', 6, 'gris'),
}
CATEGORIAS = [  # mismo criterio que pivCat() del panel
    ('tr', 'Transferido', 'Ejecutado', 1, 'Transferencia con egreso o acción de tesorería'),
    ('re', 'Rendido', 'Ejecutado', 2, 'Rendición cursada'),
    ('pa', 'Pagado', 'Ejecutado', 3, 'Pago con egreso o acción de pago/anticipo'),
    ('sin', 'Cursado sin egreso', 'Cursado sin evidencia', 4, 'Cursado sin egreso ni acción de tesorería'),
    ('tra', 'En trámite', 'En trámite', 5, 'Derivado por el analista, aún no cursado'),
    ('dev', 'Devuelto a tu bandeja', 'En trámite', 6, 'Devuelto al analista: ubicación termina en (n)'),
    ('rec', 'Rechazado', 'Cerrado sin ejecución', 7, 'Rechazado en SAGIR'),
    ('rem', 'Reemplazado', 'Cerrado sin ejecución', 8, 'Reemplazado por un trámite posterior (no suma)'),
]


def grupo_estado(sit):
    s = (sit or '').upper().replace('Á', 'A').replace('É', 'E').replace('Í', 'I').replace('Ó', 'O').replace('Ú', 'U')
    for k, v in ESTADOS.items():
        if s.startswith(k):
            return v
    return ('Otro', 9, 'gris')


def clase(tipo):
    t = tipo or ''
    if re.search('rendic', t, re.I):
        return 'rendicion'
    if re.search('transf|remesa', t, re.I):
        return 'transferencia'
    return 'pago'


def devuelto(x):
    return x.get('etapa') == 'tramite' and re.search(r'\(\d+\)\s*$', x.get('ubicacion') or '')


def con_accion(x):
    return bool(str(x.get('egreso') or '').strip()) or bool(
        re.match(r'^(pago|anticipo|transferencia)$', str(x.get('transaccion') or '').strip(), re.I))


def categoria(x):
    if re.search('rechaz', x.get('estado') or '', re.I) or x.get('etapa') == 'rechazado':
        return 'rec'
    if devuelto(x):
        return 'dev'
    if x.get('etapa') == 'tramite':
        return 'tra'
    if x.get('etapa') == 'reemplazado':
        return 'rem'
    if x.get('etapa') != 'cursado':
        return 'sin'
    c = clase(x.get('tipo'))
    if c == 'rendicion':
        return 're'
    if con_accion(x):
        return 'pa' if c == 'pago' else 'tr'
    return 'sin'


def fecha(v):
    if not v:
        return None
    try:
        return datetime.strptime(str(v)[:10], '%Y-%m-%d').date()
    except ValueError:
        return None


def entero(v):
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return 0


def fila_cartera(corte, p):
    sub = entero(p.get('sub'))
    transf = entero(p.get('transferido'))
    return {
        'fecha_corte': corte, 'bip': str(p['bip']).strip(), 'situacion': p.get('situacion') or 'SIN SITUACION',
        'monto_aprobado': entero(p.get('aprobado')), 'monto_contratado': entero(p.get('contratado')),
        'monto_costo_total': entero(p.get('costoTotal')),
        'monto_transferido': transf if sub == 33 else 0,
        'monto_rendido': entero(p.get('rendido')) if sub == 33 else 0,
        'monto_pagado_planilla': transf if sub != 33 else 0,
        'avance_fisico': p.get('avance'),
    }


def leer(ruta):
    with open(ruta, encoding='utf-8') as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sistema', required=True, help='data/sistema.json del panel')
    ap.add_argument('--estado', help='carpeta panel/estado (para las fotos semanales anteriores)')
    ap.add_argument('--salida', required=True)
    ap.add_argument('--xlsx', action='store_true')
    a = ap.parse_args()

    pk = leer(a.sistema)
    docs = pk['docs']
    cargado = docs['meta']['cargado']
    corte = fecha(cargado)
    proyectos = [p for k in sorted(docs) if k.startswith('proyectos_') for p in docs[k]['items']]
    libro = docs['libro']['items']

    # Fotos semanales: antes_<X>/proyectos_prev.json es el resultado de la carga anterior a X
    cartera = [fila_cartera(corte, p) for p in proyectos]
    cortes = {corte: 'vigente'}
    if a.estado and os.path.isdir(a.estado):
        cargas = sorted({c['fecha'] for c in leer(os.path.join(a.estado, 'cargas.json'))['items']})
        for d in sorted(os.listdir(a.estado)):
            m = re.match(r'antes_(\d{4}-\d{2}-\d{2})$', d)
            ruta = os.path.join(a.estado, d, 'proyectos_prev.json')
            if not m or not os.path.exists(ruta):
                continue
            previas = [c for c in cargas if c < m.group(1)]
            if not previas:
                continue
            c = fecha(previas[-1])
            if c in cortes:
                continue
            cortes[c] = 'historico'
            cartera += [fila_cartera(c, p) for p in leer(ruta)['items']]

    # Dimensión proyecto: estado vigente; BIP que ya no vienen toman su última foto
    ultimo = {}
    for p in proyectos:
        ultimo[str(p['bip']).strip()] = (p, 1)
    if a.estado:
        for d in sorted(os.listdir(a.estado), reverse=True):
            ruta = os.path.join(a.estado, d, 'proyectos_prev.json')
            if d.startswith('antes_') and os.path.exists(ruta):
                for p in leer(ruta)['items']:
                    ultimo.setdefault(str(p['bip']).strip(), (p, 0))
    for x in libro:
        if str(x['bip']) not in ultimo:
            ultimo[str(x['bip'])] = ({'bip': x['bip'], 'nombre': '(sin planilla)', 'comuna': x.get('comuna') or 'Regional',
                                      'sub': re.sub(r'\D', '', x.get('tipo') or '') or 33, 'unidadTecnica': x.get('ut'),
                                      'situacion': 'SIN SITUACION'}, 0)
    dim_proyecto = []
    for bip, (p, vigente) in sorted(ultimo.items()):
        ini = fecha(p.get('inicio'))
        dur = entero(p.get('duracion')) or None
        g = grupo_estado(p.get('situacion'))
        dim_proyecto.append({
            'bip': bip, 'nombre': p.get('nombre'), 'comuna': p.get('comuna') or 'Regional',
            'subtitulo': entero(p.get('sub')), 'unidad_tecnica': (p.get('unidadTecnica') or 'SIN UNIDAD TECNICA').strip(),
            'situacion': p.get('situacion') or 'SIN SITUACION', 'estado_grupo': g[0], 'empresa': p.get('empresa'),
            'marco': p.get('marco'), 'anio': p.get('anio'), 'tipo_solicitud': p.get('tipoSolicitud'),
            'inicio': ini, 'duracion_dias': dur, 'termino': fecha(p.get('termino')),
            'vencimiento': ini + timedelta(days=dur) if ini and dur else None,
            'convenio': fecha(p.get('convenio')), 'resolucion': p.get('resolucion'),
            'fecha_resolucion': fecha(p.get('fechaResolucion')), 'beneficiarios': p.get('beneficiarios'),
            'ultima_actualizacion': fecha(p.get('ultimaAct')), 'ultima_descripcion': p.get('ultimaDesc'),
            'en_corte_vigente': vigente,
        })

    fact_solicitud = []
    for x in libro:
        cat = categoria(x)
        der = fecha(x.get('enviado'))
        eje = fecha(x.get('fechaPago') or x.get('fechaCurso')) if cat in ('tr', 're', 'pa', 'sin') else None
        sub = re.sub(r'\D', '', x.get('tipo') or '')
        fact_solicitud.append({
            'id_solicitud': x['id'], 'bip': str(x['bip']).strip(), 'tipo_solicitud': x.get('tipo'),
            'clase': clase(x.get('tipo')), 'subtitulo_solicitud': entero(sub) if sub else None,
            'monto': entero(x.get('monto')), 'memo': x.get('memo'), 'categoria': cat, 'etapa': x.get('etapa'),
            'estado_sagir': x.get('estado'), 'ubicacion': x.get('ubicacion'),
            'fecha_creado': fecha(x.get('creado')), 'fecha_derivacion': der, 'fecha_memo': fecha(x.get('fechaMemo')),
            'fecha_ejecucion': eje,
            # negativo = curse con fecha anterior al memo (rendiciones antiguas): queda vacío
            'dias_derivacion_ejecucion': (eje - der).days if eje and der and eje >= der else None,
            'dias_desde_derivacion': (corte - der).days if der and cat in ('tra', 'dev') else None,
            'egreso': x.get('egreso'), 'transaccion': x.get('transaccion'), 'proveedor': x.get('proveedor'),
            'fuente': x.get('fuente'), 'en_archivo': 1 if x.get('enArchivo', True) else 0,
            'primera_carga': fecha(x.get('primeraCarga')),
        })

    sits = sorted({r['situacion'] for r in cartera} | {r['situacion'] for r in dim_proyecto})
    uts = sorted({r['unidad_tecnica'] for r in dim_proyecto})
    tablas = {
        'dim_proyecto': dim_proyecto,
        'fact_cartera': cartera,
        'fact_solicitud': fact_solicitud,
        'dim_subtitulo': [{'subtitulo': s, 'descripcion': d, 'familia': f, 'mecanismo': m, 'etiqueta': f'Sub {s}'}
                          for s, d, f, m in SUBTITULOS],
        'dim_comuna': [{'comuna': c, 'provincia': pr, 'orden': i + 1} for i, (c, pr) in enumerate(COMUNAS)],
        'dim_estado': [dict(zip(('situacion', 'estado_grupo', 'orden', 'semaforo'), (s,) + grupo_estado(s))) for s in sits],
        'dim_unidad_tecnica': [{'unidad_tecnica': u} for u in uts],
        'dim_categoria': [dict(zip(('categoria', 'nombre', 'grupo', 'orden', 'regla'), c)) for c in CATEGORIAS],
        'dim_corte': [{'fecha_corte': c, 'tipo': t, 'es_vigente': 1 if t == 'vigente' else 0} for c, t in sorted(cortes.items())],
        'meta': [{'cargado': cargado, 'fecha_corte': corte, 'generado': datetime.now().isoformat(timespec='seconds'),
                  'archivo_proyectos': docs['meta'].get('archivoProyectos'),
                  'archivo_transferencias': docs['meta'].get('archivoTransferencias'),
                  'archivo_pagos': docs['meta'].get('archivoPagos')}],
    }
    tablas['control_conciliacion'] = conciliacion(cartera, corte, dim_proyecto, fact_solicitud)

    errores, avisos = validar(tablas)
    os.makedirs(a.salida, exist_ok=True)
    for nombre, filas in tablas.items():
        escribir_csv(os.path.join(a.salida, nombre + '.csv'), filas)
    if a.xlsx:
        escribir_xlsx(os.path.join(a.salida, 'cartera_powerbi.xlsx'), tablas)

    print(f'Corte vigente {corte}: {len(dim_proyecto)} proyectos, {len(cartera)} filas de cartera '
          f'({len(cortes)} cortes), {len(fact_solicitud)} solicitudes -> {a.salida}')
    for w in avisos:
        print('AVISO:', w)
    for e in errores:
        print('ERROR:', e)
    sys.exit(1 if errores else 0)


def conciliacion(cartera, corte, dim, sol):
    """Totales que se comparan con el panel antes de publicar capturas (checklist)."""
    sub = {d['bip']: d['subtitulo'] for d in dim}
    filas = []
    for s in (22, 29, 31, 33, 'Total'):
        rs = [r for r in cartera if r['fecha_corte'] == corte and (s == 'Total' or sub.get(r['bip']) == s)]
        ss = [x for x in sol if s == 'Total' or sub.get(x['bip']) == s]
        filas.append({
            'subtitulo': s, 'iniciativas': len(rs),
            'aprobado': sum(r['monto_aprobado'] for r in rs), 'contratado': sum(r['monto_contratado'] for r in rs),
            'transferido': sum(r['monto_transferido'] for r in rs), 'rendido': sum(r['monto_rendido'] for r in rs),
            'pagado_planilla': sum(r['monto_pagado_planilla'] for r in rs),
            'solicitudes_libro': len(ss),
            'en_tramite_libro': sum(x['monto'] for x in ss if x['categoria'] in ('tra', 'dev')),
            'ejecutado_libro': sum(x['monto'] for x in ss if x['categoria'] in ('tr', 're', 'pa')),
        })
    return filas


def validar(t):
    errores, avisos = [], []
    contrato = {}
    with open(CONTRATO, encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter=';'):
            contrato.setdefault(r['tabla'], []).append(r)
    for tabla, cols in contrato.items():
        filas = t.get(tabla, [])
        for c in cols:
            if filas and c['columna'] not in filas[0]:
                errores.append(f'{tabla}: falta la columna obligatoria {c["columna"]}')
                continue
            if c['nulo_permitido'] == 'no':
                n = sum(1 for r in filas if r.get(c['columna']) in (None, ''))
                if n:
                    errores.append(f'{tabla}.{c["columna"]}: {n} filas vacías')
    bips = [r['bip'] for r in t['dim_proyecto']]
    if len(bips) != len(set(bips)):
        errores.append('dim_proyecto: BIP duplicado')
    if any(not re.fullmatch(r'\d{8}', b) for b in bips):
        avisos.append('dim_proyecto: hay BIP que no tienen 8 dígitos')
    ids = [r['id_solicitud'] for r in t['fact_solicitud']]
    if len(ids) != len(set(ids)):
        errores.append('fact_solicitud: id_solicitud duplicado')
    claves = {(r['fecha_corte'], r['bip']) for r in t['fact_cartera']}
    if len(claves) != len(t['fact_cartera']):
        errores.append('fact_cartera: BIP repetido dentro de un corte')
    validos = {'comuna': {r['comuna'] for r in t['dim_comuna']}, 'subtitulo': {r['subtitulo'] for r in t['dim_subtitulo']}}
    for r in t['dim_proyecto']:
        for k, v in validos.items():
            if r[k] not in v:
                errores.append(f'dim_proyecto {r["bip"]}: {k} "{r[k]}" no está en dim_{k}')
        if r['estado_grupo'] == 'Otro':
            avisos.append(f'situación sin grupo ejecutivo: "{r["situacion"]}" (agregarla en ESTADOS)')
    vig = max(r['fecha_corte'] for r in t['fact_cartera'])
    for r in t['fact_cartera']:
        if r['fecha_corte'] != vig:
            continue
        if r['monto_contratado'] > r['monto_aprobado'] > 0:
            avisos.append(f'{r["bip"]}: contratado mayor que aprobado')
        if r['monto_rendido'] > r['monto_transferido']:
            avisos.append(f'{r["bip"]}: rendido mayor que transferido')
    return errores, sorted(set(avisos))


def texto(v):
    if v is None:
        return ''
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, float):
        return ('%.4f' % v).rstrip('0').rstrip('.')
    return str(v).replace('\r', ' ').replace('\n', ' ')


def escribir_csv(ruta, filas):
    with open(ruta, 'w', encoding='utf-8-sig', newline='') as f:
        if not filas:
            return
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()), delimiter=';', quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        for r in filas:
            w.writerow({k: texto(v) for k, v in r.items()})


def escribir_xlsx(ruta, tablas):
    try:
        from openpyxl import Workbook
    except ImportError:
        print('AVISO: falta openpyxl (pip install openpyxl); no se escribió el .xlsx')
        return
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo
    wb = Workbook()
    wb.remove(wb.active)
    for nombre, filas in tablas.items():
        ws = wb.create_sheet(nombre[:31])
        if filas:
            ws.append(list(filas[0].keys()))
            for r in filas:
                ws.append([v for v in r.values()])
            # Cada hoja también es una tabla de Excel (t_<hoja>): Power BI toma siempre la
            # primera fila como encabezado, aunque la hoja tenga una sola columna de texto.
            ref = f'A1:{get_column_letter(len(filas[0]))}{len(filas) + 1}'
            t = Table(displayName='t_' + nombre, ref=ref)
            t.tableStyleInfo = TableStyleInfo(name='TableStyleLight9', showRowStripes=True)
            ws.add_table(t)
    wb.save(ruta)


if __name__ == '__main__':
    main()
