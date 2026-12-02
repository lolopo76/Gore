package main

import (
	"fmt"
	"os"
	"path/filepath"

	"github.com/kardianos/service"
	"github.com/pocketbase/pocketbase"
	"github.com/spf13/cobra"
)

// Servicio de Windows (o launchd en Mac): el servidor arranca solo con el PC, aunque nadie
// haya iniciado sesión, y se reinicia si se cae.
//
//	cartera-servidor servicio instalar --carpeta "C:\...\Control Cartera Maipo"
//	cartera-servidor servicio desinstalar | iniciar | detener | estado

const nombreServicio = "CarteraDIPIR"

type programa struct{ app *pocketbase.PocketBase }

func (p *programa) Start(s service.Service) error {
	go func() {
		if err := p.app.Start(); err != nil {
			p.app.Logger().Error("el servidor se detuvo", "error", err)
			os.Exit(1)
		}
	}()
	return nil
}

func (p *programa) Stop(s service.Service) error { return nil }

func configServicio(args []string) *service.Config {
	return &service.Config{
		Name:        nombreServicio,
		DisplayName: "Cartera DIPIR (servidor)",
		Description: "Servidor de la cartera de proyectos DIPIR. Solo escucha en 127.0.0.1; el acceso externo entra por el túnel cifrado.",
		Arguments:   args,
		Option: service.KeyValue{
			"StartType":              "automatic",
			"OnFailure":              "restart",
			"OnFailureDelayDuration": "30s",
			"RunAtLoad":              true,
			"KeepAlive":              true,
		},
	}
}

// ejecutarComoServicio devuelve true si el proceso lo lanzó el administrador de servicios.
func ejecutarComoServicio(app *pocketbase.PocketBase) bool {
	if service.Interactive() {
		return false
	}
	s, err := service.New(&programa{app: app}, configServicio(nil))
	if err != nil {
		return false
	}
	if err := s.Run(); err != nil {
		app.Logger().Error("servicio", "error", err)
	}
	return true
}

func registrarComandoServicio(app *pocketbase.PocketBase) {
	var carpeta, python, http string
	cmd := &cobra.Command{
		Use:       "servicio [instalar|desinstalar|iniciar|detener|estado]",
		Short:     "Instala o controla el servidor como servicio del sistema",
		Args:      cobra.ExactArgs(1),
		ValidArgs: []string{"instalar", "desinstalar", "iniciar", "detener", "estado"},
		RunE: func(c *cobra.Command, args []string) error {
			datos, err := filepath.Abs(app.DataDir())
			if err != nil {
				return err
			}
			argumentos := []string{"serve", "--http=" + http, "--dir", datos}
			if carpeta != "" {
				abs, err := filepath.Abs(carpeta)
				if err != nil {
					return err
				}
				argumentos = append(argumentos, "--carpeta", abs)
			}
			if python != "" {
				argumentos = append(argumentos, "--python", python)
			}
			s, err := service.New(&programa{app: app}, configServicio(argumentos))
			if err != nil {
				return err
			}
			switch args[0] {
			case "instalar":
				if err := s.Install(); err != nil {
					return err
				}
				fmt.Println("Servicio instalado. Datos en:", datos)
				return s.Start()
			case "desinstalar":
				_ = s.Stop()
				return s.Uninstall()
			case "iniciar":
				return s.Start()
			case "detener":
				return s.Stop()
			case "estado":
				st, err := s.Status()
				if err != nil {
					return err
				}
				fmt.Println(map[service.Status]string{service.StatusRunning: "funcionando", service.StatusStopped: "detenido"}[st])
				return nil
			}
			return fmt.Errorf("acción desconocida: %s", args[0])
		},
	}
	cmd.Flags().StringVar(&carpeta, "carpeta", "", "carpeta \"Control Cartera Maipo\" para la carga automática")
	cmd.Flags().StringVar(&python, "python", "", "intérprete de Python (por defecto python)")
	cmd.Flags().StringVar(&http, "http", "127.0.0.1:8090", "dirección local donde escucha")
	app.RootCmd.AddCommand(cmd)
}
