package migraciones

import (
	"github.com/pocketbase/pocketbase/core"
	m "github.com/pocketbase/pocketbase/migrations"
	"github.com/pocketbase/pocketbase/tools/types"
)

// El administrador puede fijar la clave y el correo de un usuario sin conocer la anterior
// (para crear cuentas y restablecer accesos desde la pantalla de administración).
func init() {
	m.Register(func(app core.App) error {
		users, err := app.FindCollectionByNameOrId("users")
		if err != nil {
			return err
		}
		users.ManageRule = types.Pointer(reglaSoloAdmin)
		return app.Save(users)
	}, func(app core.App) error {
		users, err := app.FindCollectionByNameOrId("users")
		if err != nil {
			return err
		}
		users.ManageRule = nil
		return app.Save(users)
	})
}
