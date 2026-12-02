package main

import (
	"os"
	"strings"

	"github.com/pocketbase/pocketbase/core"
)

// mostrarPersonasAConsulta indica si el perfil de consulta puede ver nombres y
// RUT de personas naturales. Por defecto no (CARTERA_PERSONAS_CONSULTA=si lo habilita).
func mostrarPersonasAConsulta() bool {
	return strings.EqualFold(os.Getenv("CARTERA_PERSONAS_CONSULTA"), "si")
}

func rol(auth *core.Record) string {
	if auth == nil {
		return ""
	}
	if auth.IsSuperuser() {
		return "superusuario"
	}
	return auth.GetString("rol")
}

func registrarSeguridad(app core.App) {
	// Datos de personas naturales: ocultos salvo para quien está autorizado.
	app.OnRecordEnrich("registros").BindFunc(func(e *core.RecordEnrichEvent) error {
		switch rol(e.RequestInfo.Auth) {
		case "superusuario", "admin", "editor":
			e.Record.Unhide("personas")
		case "consulta":
			if mostrarPersonasAConsulta() {
				e.Record.Unhide("personas")
			}
		}
		return e.Next()
	})

	// Quien edita la gestión queda registrado en el propio registro.
	marcarEditor := func(e *core.RecordRequestEvent) error {
		if e.Auth != nil && !e.Auth.IsSuperuser() {
			e.Record.Set("editadoPor", e.Auth.Id)
		}
		return e.Next()
	}
	app.OnRecordCreateRequest("gestion").BindFunc(marcarEditor)
	app.OnRecordUpdateRequest("gestion").BindFunc(marcarEditor)

	// --- bitácora ----------------------------------------------------------
	app.OnRecordAuthWithPasswordRequest("users").BindFunc(func(e *core.RecordAuthWithPasswordRequestEvent) error {
		err := e.Next()
		if err != nil {
			anotar(e.App, e.RequestEvent, nil, "intento_fallido", "users", "", map[string]any{"identidad": e.Identity})
		}
		return err
	})
	app.OnRecordAuthRequest("users").BindFunc(func(e *core.RecordAuthRequestEvent) error {
		err := e.Next()
		if err == nil {
			anotar(e.App, e.RequestEvent, e.Record, "inicio_sesion", "users", e.Record.Id,
				map[string]any{"metodo": e.AuthMethod})
		}
		return err
	})
	app.OnRecordsListRequest("registros", "gestion", "documentos", "users", "bitacora").BindFunc(func(e *core.RecordsListRequestEvent) error {
		err := e.Next()
		if err == nil {
			anotar(e.App, e.RequestEvent, e.Auth, "consulta", e.Collection.Name, "", map[string]any{
				"filtro": e.Request.URL.Query().Get("filter"), "pagina": e.Result.Page, "cantidad": len(e.Records),
			})
		}
		return err
	})
	app.OnRecordViewRequest("registros", "gestion", "users").BindFunc(func(e *core.RecordRequestEvent) error {
		err := e.Next()
		if err == nil {
			anotar(e.App, e.RequestEvent, e.Auth, "ver", e.Collection.Name, e.Record.Id, nil)
		}
		return err
	})
	cambio := func(accion string) func(e *core.RecordRequestEvent) error {
		return func(e *core.RecordRequestEvent) error {
			err := e.Next()
			if err == nil {
				detalle := map[string]any{}
				switch e.Collection.Name {
				case "gestion":
					detalle["bip"] = e.Record.GetString("bip")
				case "users":
					detalle["correo"] = e.Record.Email()
					detalle["rol"] = e.Record.GetString("rol")
					detalle["territorios"] = e.Record.GetStringSlice("territorios")
					detalle["activo"] = e.Record.GetBool("activo")
				}
				anotar(e.App, e.RequestEvent, e.Auth, accion, e.Collection.Name, e.Record.Id, detalle)
			}
			return err
		}
	}
	app.OnRecordCreateRequest("gestion", "users").BindFunc(cambio("crear"))
	app.OnRecordUpdateRequest("gestion", "users").BindFunc(cambio("modificar"))
	app.OnRecordDeleteRequest("gestion", "users").BindFunc(cambio("eliminar"))
}

// anotar guarda una línea en la bitácora. Nunca interrumpe la petición: si la
// escritura falla, queda en el log del servidor.
func anotar(app core.App, re *core.RequestEvent, auth *core.Record, accion, coleccion, registro string, detalle map[string]any) {
	col, err := app.FindCachedCollectionByNameOrId("bitacora")
	if err != nil {
		return
	}
	r := core.NewRecord(col)
	r.Set("accion", accion)
	r.Set("coleccion", coleccion)
	r.Set("registro", registro)
	if detalle != nil {
		r.Set("detalle", detalle)
	}
	if re != nil {
		r.Set("ip", re.RealIP())
	}
	if auth != nil {
		if auth.IsSuperuser() {
			r.Set("correo", "superusuario:"+auth.Email())
		} else {
			r.Set("usuario", auth.Id)
			r.Set("correo", auth.Email())
		}
	}
	if err := app.Save(r); err != nil {
		app.Logger().Error("bitacora", "error", err, "accion", accion)
	}
}
