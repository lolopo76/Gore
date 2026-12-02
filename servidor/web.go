package main

import (
	"embed"
	"io/fs"
	"net"
	"strings"

	"github.com/pocketbase/pocketbase/apis"
	"github.com/pocketbase/pocketbase/core"
)

// La interfaz (ingreso + panel) va dentro del ejecutable: la app de escritorio solo abre la
// dirección del servidor, así que cualquier mejora del panel llega a todos sin reinstalar.
//
//go:embed web/index.html web/panel.html web/puente.js web/admin.html web/app.webmanifest web/icono-192.png web/icono-512.png
var archivosWeb embed.FS

const politicaContenido = "default-src 'self'; script-src 'self' 'unsafe-inline'; " +
	"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; " +
	"img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"

func registrarWeb(app core.App) {
	web, _ := fs.Sub(archivosWeb, "web")
	app.OnServe().BindFunc(func(e *core.ServeEvent) error {
		e.Router.BindFunc(func(re *core.RequestEvent) error {
			h := re.Response.Header()
			h.Set("X-Content-Type-Options", "nosniff")
			h.Set("X-Frame-Options", "DENY")
			h.Set("Referrer-Policy", "no-referrer")
			h.Set("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
			h.Set("Strict-Transport-Security", "max-age=31536000")
			// El panel de superusuario de PocketBase y el login de superusuario solo desde el propio PC:
			// nada que llegue por el túnel (trae CF-Connecting-IP) ni desde otra máquina.
			p := re.Request.URL.Path
			if strings.HasPrefix(p, "/_/") || strings.HasPrefix(p, "/api/collections/_superusers/") {
				if re.Request.Header.Get("CF-Connecting-IP") != "" || !esLocal(re.Request.RemoteAddr) {
					return re.NotFoundError("", nil)
				}
			}
			return re.Next()
		})
		e.Router.GET("/{path...}", func(re *core.RequestEvent) error {
			re.Response.Header().Set("Content-Security-Policy", politicaContenido)
			re.Response.Header().Set("Cache-Control", "no-cache")
			return apis.Static(web, false)(re)
		})
		return e.Next()
	})
}

func esLocal(remoto string) bool {
	host, _, err := net.SplitHostPort(remoto)
	if err != nil {
		host = remoto
	}
	ip := net.ParseIP(host)
	return ip != nil && ip.IsLoopback()
}
