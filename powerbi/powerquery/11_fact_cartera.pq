// Consulta: fact_cartera (hecho, 1 fila por BIP y corte semanal; montos en CLP)
fnLeerCsv("fact_cartera", {
    {"fecha_corte", type date}, {"bip", type text}, {"situacion", type text},
    {"monto_aprobado", Int64.Type}, {"monto_contratado", Int64.Type}, {"monto_costo_total", Int64.Type},
    {"monto_transferido", Int64.Type}, {"monto_rendido", Int64.Type}, {"monto_pagado_planilla", Int64.Type},
    {"avance_fisico", type number}})
