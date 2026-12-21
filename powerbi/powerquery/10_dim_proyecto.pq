// Consulta: dim_proyecto (dimensión conformada, 1 fila por BIP)
let
    T = fnLeerCsv("dim_proyecto", {
        {"bip", type text}, {"nombre", type text}, {"comuna", type text}, {"subtitulo", Int64.Type},
        {"unidad_tecnica", type text}, {"situacion", type text}, {"estado_grupo", type text},
        {"empresa", type text}, {"marco", type text}, {"anio", Int64.Type}, {"tipo_solicitud", type text},
        {"inicio", type date}, {"duracion_dias", Int64.Type}, {"termino", type date}, {"vencimiento", type date},
        {"convenio", type date}, {"resolucion", type text}, {"fecha_resolucion", type date},
        {"beneficiarios", Int64.Type}, {"ultima_actualizacion", type date}, {"ultima_descripcion", type text},
        {"en_corte_vigente", Int64.Type}}),
    Etiqueta = Table.AddColumn(T, "proyecto", each [bip] & " · " & [nombre], type text)
in
    Etiqueta
