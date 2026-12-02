"""Prueba de la elección de archivos de la carga automática (nombres ficticios, sin datos).

Uso: python3 -I pruebas/prueba_carga.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "carga"))
import carga_automatica as C  # noqa: E402

fallos = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA") + " " + texto)
    if not cond:
        fallos.append(texto)


d = tempfile.mkdtemp()
os.makedirs(os.path.join(d, "movimientos"))
nombres = [
    "proyectos-2026-11-06-092000-sub33.xls", "proyectos-2026-11-06-092000-sub22-29-31.xls",
    "proyectos-2026-11-25-120000.xls", "proyectos-2026-11-25-164000.xls", "proyectos-2026-10-16-1435001.xls",
    "movimientos/pagos31_fechas_creacion-16-11-2026.xls", "movimientos/pagos31_fechas_creacion-25-11-2026.xls",
    "movimientos/transferencias-rendiciones-25-11-2026.xls", "movimientos/transferencias-rendiciones-05-10-2026.xls",
    "movimientos/pagos_enviados_a_daf31-25-11-2026.xlsx", "movimientos/pagos_enviados_a_daf33-30-10-2026.xlsx",
    "movimientos/pagos_enviados_a_daf33-25-11-2026.xlsx", "movimientos/cartera_33-16-11-2026.xlsx",
    "movimientos/cartera_31-16-11-2026.xlsx", "movimientos/sgd_todos_fechas-06-11-2026.xls",
    "movimientos/sgd_todos_fechas-25-11-2026.xls", "movimientos/sgd_todos_fechas-25-11-2026 (2).xls",
    "pagos_enviados_a_daf31 (2).xlsx", "movimientos/notas.txt",
]
for n in nombres:
    open(os.path.join(d, n), "w").close()

subs = {  # subtítulos que trae cada planilla ficticia
    "proyectos-2026-11-25-164000.xls": {"33"}, "proyectos-2026-11-25-120000.xls": {"33"},
    "proyectos-2026-11-06-092000-sub33.xls": {"33"}, "proyectos-2026-11-06-092000-sub22-29-31.xls": {"22", "29", "31"},
}
e = C.elegir_archivos(C.listar(d), lambda p: subs.get(os.path.basename(p), set()))
b = os.path.basename
chequear([b(x) for x in e["proyectos"]] == ["proyectos-2026-11-25-164000.xls", "proyectos-2026-11-25-120000.xls",
                                            "proyectos-2026-11-06-092000-sub33.xls",
                                            "proyectos-2026-11-06-092000-sub22-29-31.xls"],
         "planilla más nueva primero, seguida de las anteriores para completar subtítulos")
chequear(b(e["pagos"]) == "pagos31_fechas_creacion-25-11-2026.xls", "pagos SAGIR más reciente")
chequear(b(e["transferencias"]) == "transferencias-rendiciones-25-11-2026.xls", "transferencias SAGIR más reciente")
chequear(b(e["daf33"]) == "pagos_enviados_a_daf33-25-11-2026.xlsx", "DAF33 más reciente")
chequear(b(e["daf31"]) == "pagos_enviados_a_daf31-25-11-2026.xlsx", "se ignoran copias sin fecha en el nombre")
chequear(e["cartera33"] is None, "cartera_33 más vieja que la planilla Sub 33 no se usa")
chequear(b(e["cartera31"]) == "cartera_31-16-11-2026.xlsx", "cartera_31 más nueva que la planilla Sub 31 sí se usa")
chequear(sorted(map(b, e["sgd"])) == ["sgd_todos_fechas-25-11-2026 (2).xls", "sgd_todos_fechas-25-11-2026.xls"],
         "SGD: todos los tramos de la fecha más reciente")
h1 = C.huella(e)
chequear(h1 == C.huella(C.elegir_archivos(C.listar(d), lambda p: subs.get(os.path.basename(p), set()))),
         "misma carpeta, misma huella (no se recarga)")
open(os.path.join(d, "movimientos", "pagos31_fechas_creacion-02-12-2026.xls"), "w").close()
chequear(h1 != C.huella(C.elegir_archivos(C.listar(d), lambda p: subs.get(os.path.basename(p), set()))),
         "un archivo nuevo cambia la huella (se recarga)")
print(f"\n{len(fallos)} fallas")
sys.exit(1 if fallos else 0)
