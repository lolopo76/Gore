// Consulta: fact_solicitud (hecho, 1 fila por trámite del libro de movimientos del panel)
fnLeerCsv("fact_solicitud", {
    {"id_solicitud", type text}, {"bip", type text}, {"tipo_solicitud", type text}, {"clase", type text},
    {"subtitulo_solicitud", Int64.Type}, {"monto", Int64.Type}, {"memo", type text}, {"categoria", type text},
    {"etapa", type text}, {"estado_sagir", type text}, {"ubicacion", type text},
    {"fecha_creado", type date}, {"fecha_derivacion", type date}, {"fecha_memo", type date},
    {"fecha_ejecucion", type date}, {"dias_derivacion_ejecucion", Int64.Type}, {"dias_desde_derivacion", Int64.Type},
    {"egreso", type text}, {"transaccion", type text}, {"proveedor", type text}, {"fuente", type text},
    {"en_archivo", Int64.Type}, {"primera_carga", type date}})
