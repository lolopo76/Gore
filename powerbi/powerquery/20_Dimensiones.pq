// Una consulta en blanco por cada dimensión, con el nombre indicado.

// Subtitulo
fnLeerCsv("dim_subtitulo", {{"subtitulo", Int64.Type}, {"descripcion", type text}, {"familia", type text}, {"mecanismo", type text}, {"etiqueta", type text}})

// Comuna
fnLeerCsv("dim_comuna", {{"comuna", type text}, {"provincia", type text}, {"orden", Int64.Type}})

// Estado
fnLeerCsv("dim_estado", {{"situacion", type text}, {"estado_grupo", type text}, {"orden", Int64.Type}, {"semaforo", type text}})

// UnidadTecnica
fnLeerCsv("dim_unidad_tecnica", {{"unidad_tecnica", type text}})

// Categoria
fnLeerCsv("dim_categoria", {{"categoria", type text}, {"nombre", type text}, {"grupo", type text}, {"orden", Int64.Type}, {"regla", type text}})

// Corte
fnLeerCsv("dim_corte", {{"fecha_corte", type date}, {"tipo", type text}, {"es_vigente", Int64.Type}})

// Meta (fecha de la carga; se muestra en cada página)
fnLeerCsv("meta", {{"cargado", type text}, {"fecha_corte", type date}, {"generado", type text}, {"archivo_proyectos", type text}, {"archivo_transferencias", type text}, {"archivo_pagos", type text}})

// Conciliacion (totales de control; no se relaciona con nada)
fnLeerCsv("control_conciliacion", {{"subtitulo", type text}, {"iniciativas", Int64.Type}, {"aprobado", Int64.Type}, {"contratado", Int64.Type}, {"transferido", Int64.Type}, {"rendido", Int64.Type}, {"pagado_planilla", Int64.Type}, {"solicitudes_libro", Int64.Type}, {"en_tramite_libro", Int64.Type}, {"ejecutado_libro", Int64.Type}})
