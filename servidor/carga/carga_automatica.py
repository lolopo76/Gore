"""Carga automática: arma la carga semanal con los archivos más recientes de la carpeta y la sube al servidor.

Uso:
    python -I carga_automatica.py --carpeta "C:/.../Control Cartera Maipo" [--url http://127.0.0.1:8090]
                                  [--scripts <repo>/panel] [--solo-armar] [--forzar]

La lanza el servidor (cartera-servidor) cuando cambian archivos en la carpeta; también se puede
correr a mano. Pasos, los mismos del proceso manual de los viernes:
  1. elegir los archivos más recientes de cada tipo (ver elegir_archivos);
  2. build_data.py -> overlay_cartera.py -> ledger.py -> build_sgd.py;
  3. armar panel/data/sistema.json (el paquete que usa el panel);
  4. subirlo al servidor con importar.py.
Si los archivos elegidos son los mismos de la última carga, no hace nada (salvo --forzar).
Credenciales: CARTERA_TOKEN (lo entrega el servidor) o CARTERA_SUPERUSUARIO + CARTERA_CLAVE.
Requiere xlrd y openpyxl.
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))  # importar.py vive en servidor/
import importar  # noqa: E402

FECHA_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})-(\d{6,7})")
FECHA_DMY = re.compile(r"(\d{2})-(\d{2})-(\d{4})")

TIPOS = {
    "pagos": r"^pagos31_fechas_creacion-",
    "transferencias": r"^transferencias-rendiciones-",
    "daf31": r"^pagos_enviados_a_daf31-",
    "daf33": r"^pagos_enviados_a_daf33-",
    "cartera33": r"^cartera_33-",
    "cartera31": r"^cartera_31-",
    "sgd": r"^sgd_todos_fechas-",
}


def fecha_archivo(nombre):
    """Fecha (y hora, si viene) escrita en el nombre del archivo; None si no trae."""
    base = os.path.basename(nombre)
    m = FECHA_ISO.search(base)
    if m:
        y, mo, d, h = m.groups()
        return dt.datetime(int(y), int(mo), int(d), int(h[:2]), int(h[2:4]), int(h[4:6]))
    m = FECHA_DMY.search(base)
    if m:
        d, mo, y = m.groups()
        try:
            return dt.datetime(int(y), int(mo), int(d))
        except ValueError:
            return None
    return None


def listar(carpeta):
    out = []
    for sub in ("", "movimientos"):
        for p in glob.glob(os.path.join(carpeta, sub, "*")):
            if os.path.isfile(p) and p.lower().endswith((".xls", ".xlsx")) and fecha_archivo(p):
                out.append(p)
    return out


def elegir_archivos(archivos, subtitulos_de=None, max_planillas=4):
    """Elige qué archivo usar de cada tipo.

    - Planilla de proyectos: la más reciente, seguida de las anteriores (hasta max_planillas); build_data
      completa con las anteriores los subtítulos que la nueva no trae.
    - SAGIR y DAF: el más reciente de cada tipo.
    - SGD: todos los tramos con la fecha más reciente.
    - cartera_33 / cartera_31: solo si no son más viejos que la planilla que aporta esos subtítulos.
    subtitulos_de(ruta) -> set de subtítulos de una planilla (para decidir lo anterior).
    """
    eleccion = {}
    planillas = sorted((a for a in archivos if re.match(r"^proyectos-", os.path.basename(a))),
                       key=lambda a: (fecha_archivo(a), os.path.basename(a)), reverse=True)
    if not planillas:
        raise SystemExit("No hay planilla de proyectos (proyectos-AAAA-MM-DD-HHMMSS.xls) en la carpeta.")
    eleccion["proyectos"] = planillas[:max_planillas]
    for tipo, patron in TIPOS.items():
        cands = sorted((a for a in archivos if re.match(patron, os.path.basename(a))), key=lambda a: (fecha_archivo(a), os.path.basename(a)), reverse=True)
        if not cands:
            eleccion[tipo] = [] if tipo == "sgd" else None
            continue
        if tipo == "sgd":
            ultima = fecha_archivo(cands[0]).date()
            eleccion[tipo] = sorted(c for c in cands if fecha_archivo(c).date() == ultima)
        else:
            eleccion[tipo] = cands[0]

    def fecha_planilla_con(subs):
        for p in eleccion["proyectos"]:
            if subtitulos_de is None or subtitulos_de(p) & subs:
                return fecha_archivo(p).date()
        return None

    for tipo, subs in (("cartera33", {"33"}), ("cartera31", {"22", "29", "31"})):
        archivo = eleccion.get(tipo)
        ref = fecha_planilla_con(subs)
        if archivo and ref and fecha_archivo(archivo).date() < ref:
            eleccion[tipo] = None
    for obligatorio in ("pagos", "transferencias"):
        if not eleccion[obligatorio]:
            raise SystemExit(f"Falta el archivo de {obligatorio} de SAGIR en la carpeta.")
    return eleccion


def huella(eleccion):
    partes = []
    for tipo in sorted(eleccion):
        v = eleccion[tipo]
        for p in (v if isinstance(v, list) else [v] if v else []):
            st = os.stat(p)
            partes.append(f"{tipo}|{os.path.basename(p)}|{st.st_size}|{int(st.st_mtime)}")
    return hashlib.sha256("\n".join(partes).encode()).hexdigest()


def correr(script, *args, scripts):
    cmd = [sys.executable, "-I", "-W", "ignore", os.path.join(scripts, script), *args]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise SystemExit(f"{script} falló:\n{r.stderr[-2000:]}")
    return r.stdout.strip()


def armar_paquete(out_dir, sgd_json, anterior):
    docs = {}
    for f in sorted(glob.glob(os.path.join(out_dir, "*.json"))):
        nombre = os.path.splitext(os.path.basename(f))[0]
        with open(f, encoding="utf-8") as fh:
            docs[nombre] = json.load(fh)
    if sgd_json and os.path.exists(sgd_json):
        with open(sgd_json, encoding="utf-8") as fh:
            docs["sgd"] = json.load(fh)
    # Documentos que no salen de los scripts (temas de reunión, SGD si esta vez no vino) se conservan.
    for clave in ("temas", "sgd"):
        if clave not in docs and clave in (anterior or {}):
            docs[clave] = anterior[clave]
    return {"cargado": docs["meta"]["cargado"], "docs": docs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--carpeta", required=True)
    ap.add_argument("--scripts", default=os.path.join(AQUI, "..", "..", "panel"))
    ap.add_argument("--url", default=os.environ.get("CARTERA_URL", "http://127.0.0.1:8090"))
    ap.add_argument("--solo-armar", action="store_true", help="arma sistema.json sin subirlo")
    ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args()

    carpeta, scripts = os.path.abspath(a.carpeta), os.path.abspath(a.scripts)
    estado = os.path.join(carpeta, "panel", "estado")
    paquete_path = os.path.join(carpeta, "panel", "data", "sistema.json")

    sys.path.insert(0, scripts)
    import build_data  # noqa: E402  (solo para leer los subtítulos de cada planilla)

    def subtitulos_de(p):
        try:
            return {str(x.get("sub")) for x in build_data.load_projects(p)}
        except Exception:
            return set()

    eleccion = elegir_archivos(listar(carpeta), subtitulos_de)
    h = huella(eleccion)
    marca = os.path.join(estado, "ultima_carga_automatica.json")
    if not a.forzar and os.path.exists(marca):
        with open(marca, encoding="utf-8") as fh:
            if json.load(fh).get("huella") == h:
                print("Sin archivos nuevos: no hay nada que cargar.")
                return

    base = os.path.basename
    print("Archivos elegidos:")
    for tipo, v in eleccion.items():
        print(f"  {tipo}: {', '.join(map(base, v)) if isinstance(v, list) else base(v) if v else '-'}")

    trabajo = tempfile.mkdtemp(prefix="cartera-carga-")
    try:
        out = os.path.join(trabajo, "data")
        correr("build_data.py", "+".join(eleccion["proyectos"]), eleccion["pagos"], eleccion["transferencias"], out,
               eleccion["daf31"] or "-", eleccion["daf33"] or "-", scripts=scripts)
        if eleccion["cartera33"] or eleccion["cartera31"]:
            print(correr("overlay_cartera.py", out, eleccion["cartera33"] or "-", eleccion["cartera31"] or "-",
                         scripts=scripts))
        xlsx = os.path.join(carpeta, "libro-movimientos.xlsx")
        print("Libro:", correr("ledger.py", out, estado, xlsx, scripts=scripts).splitlines()[-1])
        sgd_json = None
        if eleccion["sgd"]:
            sgd_json = os.path.join(estado, "sgd.json")
            print("SGD:", correr("build_sgd.py", "+".join(eleccion["sgd"]), out, sgd_json, scripts=scripts))

        anterior = None
        if os.path.exists(paquete_path):
            with open(paquete_path, encoding="utf-8") as fh:
                anterior = json.load(fh).get("docs")
        paquete = armar_paquete(out, sgd_json, anterior)
        os.makedirs(os.path.dirname(paquete_path), exist_ok=True)
        tmp = paquete_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(paquete, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, paquete_path)
        print(f"Paquete listo: {paquete_path}")

        if not a.solo_armar:
            s = importar.Servidor(a.url)
            if os.environ.get("CARTERA_TOKEN"):
                s.token = os.environ["CARTERA_TOKEN"]
            else:
                s.entrar(os.environ["CARTERA_SUPERUSUARIO"], os.environ["CARTERA_CLAVE"])
            for linea in importar.subir(s, paquete["docs"]):
                print(linea)

        with open(marca, "w", encoding="utf-8") as fh:
            json.dump({"huella": h, "fecha": dt.datetime.now().isoformat(timespec="seconds"),
                       "archivos": {k: (list(map(base, v)) if isinstance(v, list) else base(v) if v else None)
                                    for k, v in eleccion.items()}, "subido": not a.solo_armar},
                      fh, ensure_ascii=False, indent=1)
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)


if __name__ == "__main__":
    main()
