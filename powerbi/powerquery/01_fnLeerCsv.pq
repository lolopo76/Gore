// Función: lee un CSV del contrato (UTF-8, separador ';', punto decimal) y aplica tipos.
// Consulta en blanco > Editor avanzado > pegar. Nombre de la consulta: fnLeerCsv
(nombre as text, tipos as list) as table =>
let
    Origen    = Csv.Document(File.Contents(RutaDatos & nombre & ".csv"),
                    [Delimiter = ";", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Encabezado = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    // celdas vacías -> null antes de tipar
    Nulos     = Table.ReplaceValue(Encabezado, "", null, Replacer.ReplaceValue, Table.ColumnNames(Encabezado)),
    Tipado    = Table.TransformColumnTypes(Nulos, tipos, "en-US")
in
    Tipado
