package migraciones

import (
	"strings"
	"unicode"

	"github.com/pocketbase/pocketbase/core"
	"golang.org/x/text/runes"
	"golang.org/x/text/transform"
	"golang.org/x/text/unicode/norm"
)

// Región Metropolitana: 6 provincias y 52 comunas. Otras regiones se agregan
// con una migración nueva siguiendo el mismo formato.
var regionMetropolitana = map[string][]string{
	"Santiago": {"Cerrillos", "Cerro Navia", "Conchalí", "El Bosque", "Estación Central", "Huechuraba",
		"Independencia", "La Cisterna", "La Florida", "La Granja", "La Pintana", "La Reina", "Las Condes",
		"Lo Barnechea", "Lo Espejo", "Lo Prado", "Macul", "Maipú", "Ñuñoa", "Pedro Aguirre Cerda",
		"Peñalolén", "Providencia", "Pudahuel", "Quilicura", "Quinta Normal", "Recoleta", "Renca",
		"San Joaquín", "San Miguel", "San Ramón", "Santiago", "Vitacura"},
	"Cordillera": {"Puente Alto", "Pirque", "San José de Maipo"},
	"Chacabuco":  {"Colina", "Lampa", "Tiltil"},
	"Maipo":      {"San Bernardo", "Buin", "Calera de Tango", "Paine"},
	"Talagante":  {"Talagante", "El Monte", "Isla de Maipo", "Padre Hurtado", "Peñaflor"},
	"Melipilla":  {"Melipilla", "Alhué", "Curacaví", "María Pinto", "San Pedro"},
}

// Clave normaliza un nombre a la forma usada en los archivos de la cartera
// ("Calera de Tango" -> "caleradetango").
func Clave(nombre string) string {
	t := transform.Chain(norm.NFD, runes.Remove(runes.In(unicode.Mn)), norm.NFC)
	s, _, _ := transform.String(t, strings.ToLower(nombre))
	var b strings.Builder
	for _, r := range s {
		if (r >= 'a' && r <= 'z') || (r >= '0' && r <= '9') {
			b.WriteRune(r)
		}
	}
	return b.String()
}

func sembrarTerritorios(app core.App, col *core.Collection) error {
	nuevo := func(nombre, clave, tipo, padre string) (*core.Record, error) {
		r := core.NewRecord(col)
		r.Set("nombre", nombre)
		r.Set("clave", clave)
		r.Set("tipo", tipo)
		r.Set("padre", padre)
		return r, app.Save(r)
	}
	region, err := nuevo("Región Metropolitana", "rm", "region", "")
	if err != nil {
		return err
	}
	for prov, comunas := range regionMetropolitana {
		p, err := nuevo("Provincia de "+prov, "provincia-"+Clave(prov), "provincia", region.Id)
		if err != nil {
			return err
		}
		for _, c := range comunas {
			if _, err := nuevo(c, Clave(c), "comuna", p.Id); err != nil {
				return err
			}
		}
	}
	return nil
}
