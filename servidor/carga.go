package main

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/pocketbase/pocketbase"
	"github.com/pocketbase/pocketbase/core"
)

// Carga automática: el servidor revisa la carpeta de la cartera cada minuto. Cuando aparecen o
// cambian planillas, espera a que terminen de copiarse y lanza carga/carga_automatica.py, que arma
// la carga con los scripts de siempre y la sube. Las apps abiertas se refrescan solas al cambiar
// el documento "meta".

const (
	correoCarga   = "carga-automatica@servidor.local"
	cadaCuanto    = time.Minute
	esperaCopiado = 90 * time.Second
	tiempoMaximo  = 30 * time.Minute
)

type configCarga struct {
	carpeta string
	python  string
	script  string
}

func registrarCarga(app *pocketbase.PocketBase) {
	cfg := configCarga{}
	pythonPorDefecto := "python3"
	if runtime.GOOS == "windows" {
		pythonPorDefecto = "python"
	}
	app.RootCmd.PersistentFlags().StringVar(&cfg.carpeta, "carpeta", os.Getenv("CARTERA_CARPETA"),
		"carpeta \"Control Cartera Maipo\" a vigilar (vacío = sin carga automática)")
	app.RootCmd.PersistentFlags().StringVar(&cfg.python, "python", pythonPorDefecto, "intérprete de Python")
	app.RootCmd.PersistentFlags().StringVar(&cfg.script, "scriptCarga", scriptPorDefecto(),
		"ruta de carga_automatica.py")

	app.OnServe().BindFunc(func(e *core.ServeEvent) error {
		if cfg.carpeta != "" {
			url := "http://" + e.Server.Addr
			go vigilar(e.App, cfg, url)
			e.App.Logger().Info("carga automática activa", "carpeta", cfg.carpeta)
		}
		return e.Next()
	})
}

func scriptPorDefecto() string {
	candidatos := []string{}
	if exe, err := os.Executable(); err == nil {
		candidatos = append(candidatos, filepath.Join(filepath.Dir(exe), "carga", "carga_automatica.py"))
	}
	candidatos = append(candidatos, filepath.Join("carga", "carga_automatica.py"))
	for _, c := range candidatos {
		if _, err := os.Stat(c); err == nil {
			return c
		}
	}
	return candidatos[len(candidatos)-1]
}

// huellaCarpeta resume las planillas presentes (nombre, tamaño, fecha) para detectar cambios.
func huellaCarpeta(carpeta string) (string, time.Time) {
	var b strings.Builder
	var ultimo time.Time
	for _, sub := range []string{"", "movimientos"} {
		entradas, err := os.ReadDir(filepath.Join(carpeta, sub))
		if err != nil {
			continue
		}
		for _, en := range entradas {
			n := strings.ToLower(en.Name())
			if en.IsDir() || !(strings.HasSuffix(n, ".xls") || strings.HasSuffix(n, ".xlsx")) {
				continue
			}
			info, err := en.Info()
			if err != nil {
				continue
			}
			if info.ModTime().After(ultimo) {
				ultimo = info.ModTime()
			}
			b.WriteString(sub + "/" + en.Name() + "|" + info.ModTime().UTC().Format(time.RFC3339Nano) +
				"|" + strconv.FormatInt(info.Size(), 10) + "\n")
		}
	}
	return b.String(), ultimo
}

func vigilar(app core.App, cfg configCarga, url string) {
	var mu sync.Mutex
	procesada := ""
	for {
		huella, ultimo := huellaCarpeta(cfg.carpeta)
		if huella != "" && huella != procesada && time.Since(ultimo) >= esperaCopiado && mu.TryLock() {
			// Si falla no se reintenta en bucle: se reintenta cuando cambien los archivos.
			cargar(app, cfg, url)
			procesada = huella
			mu.Unlock()
		}
		time.Sleep(cadaCuanto)
	}
}

func cargar(app core.App, cfg configCarga, url string) bool {
	token, err := tokenCarga(app)
	if err != nil {
		app.Logger().Error("carga automática: sin token", "error", err)
		return false
	}
	ctx, cancel := context.WithTimeout(context.Background(), tiempoMaximo)
	defer cancel()
	cmd := exec.CommandContext(ctx, cfg.python, "-I", cfg.script, "--carpeta", cfg.carpeta, "--url", url)
	cmd.Env = append(os.Environ(), "CARTERA_TOKEN="+token, "PYTHONIOENCODING=utf-8")
	salida, err := cmd.CombinedOutput()
	texto := string(salida)
	if len(texto) > 4000 {
		texto = "…" + texto[len(texto)-4000:]
	}
	ok := err == nil
	if strings.Contains(texto, "Sin archivos nuevos") {
		return true // nada que anotar
	}
	detalle := map[string]any{"ok": ok, "salida": texto}
	if err != nil {
		detalle["error"] = err.Error()
		app.Logger().Error("carga automática falló", "error", err, "salida", texto)
	} else {
		app.Logger().Info("carga automática lista", "salida", texto)
	}
	anotar(app, nil, nil, "carga_automatica", "registros", "", detalle)
	return ok
}

// tokenCarga entrega un token de 30 minutos de un superusuario dedicado a la carga, que se crea
// con una clave aleatoria que nadie conoce.
func tokenCarga(app core.App) (string, error) {
	su, err := app.FindAuthRecordByEmail(core.CollectionNameSuperusers, correoCarga)
	if err != nil {
		col, err := app.FindCollectionByNameOrId(core.CollectionNameSuperusers)
		if err != nil {
			return "", err
		}
		su = core.NewRecord(col)
		su.SetEmail(correoCarga)
		su.SetRandomPassword()
		if err := app.Save(su); err != nil {
			return "", err
		}
	}
	return su.NewStaticAuthToken(tiempoMaximo)
}
