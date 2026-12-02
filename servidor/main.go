// Servidor de la Cartera DIPIR.
//
// Es PocketBase (base de datos, login, reglas de acceso y avisos en vivo)
// con el esquema, los permisos y la bitácora de la cartera ya incluidos.
// Uso:
//
//	cartera-servidor serve --http=127.0.0.1:8090
//	cartera-servidor superuser upsert correo@gore.cl 'clave-larga'
//	cartera-servidor serve --carpeta "C:/Users/.../Control Cartera Maipo"  (con carga automática)
//
// Escucha solo en 127.0.0.1: el acceso desde fuera entra por el túnel
// cifrado de Cloudflare, nunca por un puerto abierto.
package main

import (
	"log"

	"github.com/pocketbase/pocketbase"
	"github.com/pocketbase/pocketbase/plugins/migratecmd"

	_ "github.com/lolopo76/gore/servidor/migraciones"
)

func main() {
	app := pocketbase.New()

	migratecmd.MustRegister(app, app.RootCmd, migratecmd.Config{
		Automigrate: false, // el esquema solo cambia con migraciones revisadas
	})

	registrarSeguridad(app)
	registrarCarga(app)
	registrarWeb(app)
	registrarComandoServicio(app)

	if ejecutarComoServicio(app) {
		return
	}

	if err := app.Start(); err != nil {
		log.Fatal(err)
	}
}
