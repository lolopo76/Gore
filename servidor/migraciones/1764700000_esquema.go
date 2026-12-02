// Package migraciones define el esquema de la Cartera DIPIR: territorios,
// usuarios con perfil, registros de la carga semanal, gestión por BIP y
// bitácora. Todas las reglas de acceso viven aquí y las aplica el servidor.
package migraciones

import (
	"github.com/pocketbase/pocketbase/core"
	m "github.com/pocketbase/pocketbase/migrations"
	"github.com/pocketbase/pocketbase/tools/types"
)

// Reglas reutilizadas. Un usuario ve un registro si es administrador o si
// tiene asignada su comuna, su provincia (padre) o su región (padre del padre).
const (
	sesionActiva = `@request.auth.id != "" && @request.auth.activo = true`

	enTerritorio = `(@request.auth.territorios.id ?= comuna || ` +
		`@request.auth.territorios.id ?= comuna.padre || ` +
		`@request.auth.territorios.id ?= comuna.padre.padre)`

	esAdmin = `@request.auth.rol = "admin"`

	reglaVer = sesionActiva + ` && (` + esAdmin + ` || ` + enTerritorio + `)`

	reglaEditarGestion = sesionActiva + ` && (` + esAdmin + ` || (@request.auth.rol = "editor" && ` +
		enTerritorio + ` && @request.body.comuna:isset = false))`

	reglaCrearGestion = sesionActiva + ` && (` + esAdmin + ` || (@request.auth.rol = "editor" && ` + enTerritorio + `))`

	reglaSoloAdmin = sesionActiva + ` && ` + esAdmin
)

func init() {
	m.Register(subir, bajar)
}

func subir(app core.App) error {
	// --- territorios -------------------------------------------------------
	territorios := core.NewBaseCollection("territorios")
	territorios.ListRule = types.Pointer(sesionActiva)
	territorios.ViewRule = types.Pointer(sesionActiva)
	territorios.Fields.Add(
		&core.TextField{Name: "nombre", Required: true, Max: 120},
		&core.TextField{Name: "clave", Required: true, Max: 60, Pattern: `^[a-z0-9-]+$`},
		&core.SelectField{Name: "tipo", Required: true, MaxSelect: 1, Values: []string{"region", "provincia", "comuna"}},
	)
	territorios.AddIndex("idx_territorios_clave", true, "clave", "")
	if err := app.Save(territorios); err != nil {
		return err
	}
	territorios.Fields.Add(&core.RelationField{Name: "padre", CollectionId: territorios.Id, MaxSelect: 1})
	if err := app.Save(territorios); err != nil {
		return err
	}
	if err := sembrarTerritorios(app, territorios); err != nil {
		return err
	}

	// --- usuarios ----------------------------------------------------------
	users, err := app.FindCollectionByNameOrId("users")
	if err != nil {
		return err
	}
	users.Fields.Add(
		&core.SelectField{Name: "rol", Required: true, MaxSelect: 1, Values: []string{"admin", "editor", "consulta"}},
		&core.RelationField{Name: "territorios", CollectionId: territorios.Id, MaxSelect: 100},
		&core.BoolField{Name: "activo"},
	)
	// Nadie se registra solo: solo el administrador crea, cambia o borra cuentas.
	users.ListRule = types.Pointer(`id = @request.auth.id || (` + reglaSoloAdmin + `)`)
	users.ViewRule = users.ListRule
	users.CreateRule = types.Pointer(reglaSoloAdmin)
	users.UpdateRule = types.Pointer(reglaSoloAdmin)
	users.DeleteRule = types.Pointer(reglaSoloAdmin)
	users.AuthRule = types.Pointer(`activo = true`)
	users.AuthToken.Duration = 8 * 60 * 60 // una jornada
	users.OAuth2.Enabled = false
	users.PasswordAuth.Enabled = true
	users.PasswordAuth.IdentityFields = []string{"email"}
	// Segundo factor (clave + código por correo) para quien puede modificar.
	// Requiere configurar el correo saliente (SMTP) antes de crear cuentas.
	users.OTP.Enabled = true
	users.OTP.Duration = 300
	users.OTP.Length = 6
	users.MFA.Enabled = true
	users.MFA.Duration = 300
	users.MFA.Rule = `rol = "admin" || rol = "editor"`
	if err := app.Save(users); err != nil {
		return err
	}

	// --- registros de la carga semanal ------------------------------------
	registros := core.NewBaseCollection("registros")
	registros.ListRule = types.Pointer(reglaVer)
	registros.ViewRule = types.Pointer(reglaVer)
	// Create/Update/Delete quedan en nil: solo el proceso de carga (superusuario) escribe.
	registros.Fields.Add(
		&core.SelectField{Name: "tipo", Required: true, MaxSelect: 1,
			Values: []string{"proyecto", "libro", "movimiento", "historial", "cuadratura", "sgd", "tema"}},
		&core.TextField{Name: "clave", Required: true, Max: 200},
		&core.TextField{Name: "bip", Max: 20},
		&core.TextField{Name: "grupo", Max: 60},
		&core.RelationField{Name: "comuna", CollectionId: territorios.Id, MaxSelect: 1},
		&core.JSONField{Name: "datos", MaxSize: 4 << 20},
		// Nombres y RUT de personas naturales: oculto por defecto; el servidor
		// lo muestra solo a los perfiles autorizados (ver seguridad.go).
		&core.JSONField{Name: "personas", MaxSize: 1 << 20, Hidden: true},
		&core.TextField{Name: "carga", Max: 40},
		&core.AutodateField{Name: "actualizado", OnCreate: true, OnUpdate: true},
	)
	registros.AddIndex("idx_registros_tipo_clave", true, "tipo, clave", "")
	registros.AddIndex("idx_registros_bip", false, "bip", "")
	registros.AddIndex("idx_registros_comuna", false, "comuna", "")
	if err := app.Save(registros); err != nil {
		return err
	}

	// --- documentos globales (meta de la carga, historial de cargas) -------
	documentos := core.NewBaseCollection("documentos")
	documentos.ListRule = types.Pointer(sesionActiva)
	documentos.ViewRule = types.Pointer(sesionActiva)
	documentos.Fields.Add(
		&core.TextField{Name: "clave", Required: true, Max: 60},
		&core.JSONField{Name: "datos", MaxSize: 4 << 20},
		&core.AutodateField{Name: "actualizado", OnCreate: true, OnUpdate: true},
	)
	documentos.AddIndex("idx_documentos_clave", true, "clave", "")
	if err := app.Save(documentos); err != nil {
		return err
	}

	// --- gestión manual por BIP (estados, vigencias, notas, comentarios) ---
	gestion := core.NewBaseCollection("gestion")
	gestion.ListRule = types.Pointer(reglaVer)
	gestion.ViewRule = types.Pointer(reglaVer)
	gestion.CreateRule = types.Pointer(reglaCrearGestion)
	gestion.UpdateRule = types.Pointer(reglaEditarGestion)
	gestion.DeleteRule = types.Pointer(reglaSoloAdmin)
	gestion.Fields.Add(
		&core.TextField{Name: "bip", Required: true, Max: 20},
		&core.RelationField{Name: "comuna", CollectionId: territorios.Id, MaxSelect: 1, Required: true},
		&core.JSONField{Name: "datos", MaxSize: 2 << 20},
		&core.RelationField{Name: "editadoPor", CollectionId: users.Id, MaxSelect: 1},
		&core.AutodateField{Name: "actualizado", OnCreate: true, OnUpdate: true},
	)
	gestion.AddIndex("idx_gestion_bip", true, "bip", "")
	if err := app.Save(gestion); err != nil {
		return err
	}

	// --- bitácora (solo la escribe el servidor; solo la lee el admin) -------
	bitacora := core.NewBaseCollection("bitacora")
	bitacora.ListRule = types.Pointer(reglaSoloAdmin)
	bitacora.ViewRule = types.Pointer(reglaSoloAdmin)
	bitacora.Fields.Add(
		&core.RelationField{Name: "usuario", CollectionId: users.Id, MaxSelect: 1},
		&core.TextField{Name: "correo", Max: 200},
		&core.TextField{Name: "accion", Required: true, Max: 40},
		&core.TextField{Name: "coleccion", Max: 60},
		&core.TextField{Name: "registro", Max: 60},
		&core.JSONField{Name: "detalle", MaxSize: 64 << 10},
		&core.TextField{Name: "ip", Max: 60},
		&core.AutodateField{Name: "fecha", OnCreate: true},
	)
	bitacora.AddIndex("idx_bitacora_fecha", false, "fecha", "")
	if err := app.Save(bitacora); err != nil {
		return err
	}

	// --- ajustes generales -------------------------------------------------
	s := app.Settings()
	s.Meta.AppName = "Cartera DIPIR"
	s.RateLimits.Enabled = true
	// Detrás del túnel de Cloudflare la IP real del usuario llega en esta cabecera.
	s.TrustedProxy.Headers = []string{"CF-Connecting-IP"}
	// Respaldo diario a las 03:00 en pb_data/backups (14 copias). Hay que copiarlos
	// además fuera del PC (disco externo u OneDrive): ver servidor/README.md.
	s.Backups.Cron = "0 3 * * *"
	s.Backups.CronMaxKeep = 14
	return app.Save(s)
}

func bajar(app core.App) error {
	for _, nombre := range []string{"bitacora", "gestion", "documentos", "registros"} {
		c, err := app.FindCollectionByNameOrId(nombre)
		if err == nil {
			if err := app.Delete(c); err != nil {
				return err
			}
		}
	}
	users, err := app.FindCollectionByNameOrId("users")
	if err == nil {
		users.Fields.RemoveByName("rol")
		users.Fields.RemoveByName("territorios")
		users.Fields.RemoveByName("activo")
		users.AuthRule = types.Pointer("")
		if err := app.Save(users); err != nil {
			return err
		}
	}
	if c, err := app.FindCollectionByNameOrId("territorios"); err == nil {
		return app.Delete(c)
	}
	return nil
}
