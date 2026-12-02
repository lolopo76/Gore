"""Sube el paquete de la carga semanal (data/sistema.json) al servidor de la Cartera DIPIR.

Uso:
    CARTERA_SUPERUSUARIO=correo CARTERA_CLAVE=clave (o CARTERA_TOKEN) \
    python3 -I importar.py <sistema.json> [--gestion gestion.json] [--url http://127.0.0.1:8090]

- Cada elemento queda como un registro con su comuna, para que el servidor aplique
  los permisos por territorio.
- Nombres y RUT de personas naturales se separan al campo oculto "personas".
- Registros que ya no vienen en el paquete se eliminan (salvo la gestión manual,
  que nunca se toca desde aquí si no se pasa --gestion).
Solo usa la biblioteca estándar de Python.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

# --- normalización y datos sensibles -----------------------------------------

EMPRESA = re.compile(
    r"\b(LTDA|LIMITADA|SPA|S\.?\s?A\.?|E\.?I\.?R\.?L\.?|SOCIEDAD|CONSTRUCTORA|INGENIERIA|INGENIERÍA|"
    r"COMERCIAL|EMPRESA|EMPRESAS|SERVICIOS|MUNICIPALIDAD|CORPORACION|CORPORACIÓN|FUNDACION|FUNDACIÓN|"
    r"ASOCIACION|ASOCIACIÓN|COOPERATIVA|CLUB|JUNTA|GOBIERNO|SERVICIO|UNIVERSIDAD|INSTITUTO|CIA|COMPAÑIA|COMPAÑÍA)\b",
    re.I,
)
CAMPOS_PERSONA = ("empresa", "rutEmpresa", "proveedor")


def clave_territorio(nombre):
    s = unicodedata.normalize("NFD", str(nombre).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", s)


def rut_numero(rut):
    m = re.match(r"\s*([\d.]+)\s*-?\s*[\dkK]?\s*$", str(rut or ""))
    return int(m.group(1).replace(".", "")) if m else None


def es_persona_natural(nombre=None, rut=None):
    """RUT bajo 50.000.000 es persona natural; sin RUT se mira si el nombre parece empresa."""
    n = rut_numero(rut)
    if n:
        return n < 50_000_000
    nombre = str(nombre or "").strip()
    if not nombre:
        return False
    return not EMPRESA.search(nombre)


def separar_personas(item):
    """Devuelve (datos_sin_personas, personas) para un elemento del paquete."""
    datos = dict(item)
    personas = {}
    if es_persona_natural(datos.get("empresa"), datos.get("rutEmpresa")) and (
        datos.get("empresa") or datos.get("rutEmpresa")
    ):
        for k in ("empresa", "rutEmpresa"):
            if k in datos:
                personas[k] = datos.pop(k)
    if datos.get("proveedor") and es_persona_natural(datos.get("proveedor")):
        personas["proveedor"] = datos.pop("proveedor")
    if personas:
        datos["personaReservada"] = True
    return datos, personas


def separar_historial(entradas):
    datos, personas = [], []
    for e in entradas:
        cambios = dict(e.get("cambios") or {})
        quitados = {k: cambios.pop(k) for k in list(cambios) if k in CAMPOS_PERSONA}
        e2 = dict(e)
        if "cambios" in e:
            e2["cambios"] = cambios
        datos.append(e2)
        if quitados:
            personas.append({"carga": e.get("carga"), "cambios": quitados})
    return datos, personas


def id_registro(*partes):
    return hashlib.sha1("|".join(map(str, partes)).encode()).hexdigest()[:15]


# --- cliente HTTP mínimo -----------------------------------------------------

class Servidor:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.token = None

    def pedir(self, metodo, ruta, cuerpo=None, ok404=False):
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(self.url + ruta, data=datos, method=metodo)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", self.token)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                txt = r.read()
                return json.loads(txt) if txt else None
        except urllib.error.HTTPError as e:
            if ok404 and e.code == 404:
                return None
            raise SystemExit(f"{metodo} {ruta} -> {e.code}: {e.read()[:500]!r}")

    def entrar(self, correo, clave):
        r = self.pedir("POST", "/api/collections/_superusers/auth-with-password",
                       {"identity": correo, "password": clave})
        self.token = r["token"]

    def todos(self, coleccion, filtro="", campos="id"):
        out, pagina = [], 1
        while True:
            q = urllib.parse.urlencode({"page": pagina, "perPage": 500, "filter": filtro,
                                        "fields": campos, "skipTotal": 1})
            r = self.pedir("GET", f"/api/collections/{coleccion}/records?{q}")
            out += r["items"]
            if len(r["items"]) < 500:
                return out
            pagina += 1

    def guardar(self, coleccion, rid, cuerpo):
        base = f"/api/collections/{coleccion}/records"
        if self.pedir("PATCH", f"{base}/{rid}", cuerpo, ok404=True) is None:
            self.pedir("POST", base, dict(cuerpo, id=rid))

    def borrar(self, coleccion, rid):
        self.pedir("DELETE", f"/api/collections/{coleccion}/records/{rid}", ok404=True)


# --- armado de registros -----------------------------------------------------

def armar_registros(docs, comunas):
    """Convierte el paquete en registros {id, tipo, clave, bip, grupo, comuna, datos, personas}."""
    carga = (docs.get("meta") or {}).get("cargado", "")
    bip_comuna, sin_territorio = {}, set()

    def comuna_id(nombre):
        c = clave_territorio(nombre)
        if c == "regional":
            c = "rm"
        if nombre and c not in comunas:
            sin_territorio.add(nombre)
        return comunas.get(c, "")

    regs = []

    def agregar(tipo, clave, bip, comuna, datos, personas=None, grupo=""):
        regs.append({"id": id_registro(tipo, clave), "tipo": tipo, "clave": str(clave), "bip": str(bip or ""),
                     "grupo": grupo, "comuna": comuna, "datos": datos, "personas": personas or None,
                     "carga": carga})

    for nombre, doc in docs.items():
        if not nombre.startswith("proyectos_"):
            continue
        grupo = nombre[len("proyectos_"):]
        for p in doc.get("items", []):
            cid = comuna_id(p.get("comuna"))
            bip_comuna.setdefault(str(p["bip"]), cid)
            datos, personas = separar_personas(p)
            agregar("proyecto", f'{p["bip"]}-{p.get("sub", "")}-{grupo}', p["bip"], cid, datos, personas, grupo)

    def comuna_de(item):
        if item.get("comuna"):
            return comuna_id(item["comuna"])
        return bip_comuna.get(str(item.get("bip", "")), "")

    for tipo, nombre in (("libro", "libro"), ("movimiento", "movimientos")):
        for it in (docs.get(nombre) or {}).get("items", []):
            datos, personas = separar_personas(it)
            cid = comuna_de(it)
            if cid:  # BIP que ya no vienen en la planilla conservan su comuna por el libro
                bip_comuna.setdefault(str(it.get("bip", "")), cid)
            agregar(tipo, it["id"], it.get("bip"), cid, datos, personas)

    for i, it in enumerate((docs.get("cuadratura") or {}).get("items", [])):
        agregar("cuadratura", f'{it.get("bip")}-{it.get("fam")}-{it.get("regla")}-{i}', it.get("bip"),
                comuna_de(it), it)

    for tipo, nombre in (("historial", "historial"), ("sgd", "sgd"), ("tema", "temas")):
        for bip, entradas in ((docs.get(nombre) or {}).get("items") or {}).items():
            if tipo == "historial":
                datos, personas = separar_historial(entradas)
            else:
                datos, personas = entradas, None
            agregar(tipo, bip, bip, bip_comuna.get(str(bip), ""), datos, personas)

    globales = {"meta": docs.get("meta") or {}, "cargas": docs.get("cargas") or {}}
    for nombre in ("cuadratura", "sgd", "temas"):
        d = {k: v for k, v in (docs.get(nombre) or {}).items() if k != "items"}
        if d:
            globales[f"{nombre}_meta"] = d
    return regs, globales, sin_territorio


def subir(s, docs, gestion=None):
    """Sube el paquete con la sesión de superusuario s. Devuelve líneas de resumen.

    El documento "meta" se escribe al final: las apps lo escuchan en vivo y, cuando cambia,
    la carga ya está completa.
    """
    comunas = {t["clave"]: t["id"] for t in s.todos("territorios", campos="id,clave")}
    regs, globales, sin_territorio = armar_registros(docs, comunas)
    nuevos = {r["id"] for r in regs}
    for r in regs:
        s.guardar("registros", r["id"], {k: v for k, v in r.items() if k != "id"})
    viejos = [x["id"] for x in s.todos("registros")]
    borrados = [rid for rid in viejos if rid not in nuevos]
    for rid in borrados:
        s.borrar("registros", rid)

    lineas, migrada = [], 0
    if gestion:
        bip_comuna = {r["bip"]: r["comuna"] for r in regs if r["tipo"] == "proyecto" and r["comuna"]}
        for bip, datos in gestion.items():
            if bip not in bip_comuna:
                lineas.append(f"Gestión sin comuna conocida, se omite: BIP {bip}")
                continue
            s.guardar("gestion", id_registro("gestion", bip), {"bip": bip, "comuna": bip_comuna[bip], "datos": datos})
            migrada += 1

    for clave_doc in sorted(globales, key=lambda k: k == "meta"):
        s.guardar("documentos", id_registro("doc", clave_doc), {"clave": clave_doc, "datos": globales[clave_doc]})

    por_tipo = {}
    for r in regs:
        por_tipo[r["tipo"]] = por_tipo.get(r["tipo"], 0) + 1
    lineas.append("Registros: " + ", ".join(f"{k} {v}" for k, v in sorted(por_tipo.items())))
    lineas.append(f"Eliminados por no venir en la carga: {len(borrados)}. Gestión migrada: {migrada}.")
    lineas.append(f"Con datos de personas reservados: {sum(1 for r in regs if r['personas'])}.")
    sin = sum(1 for r in regs if not r["comuna"])
    if sin:
        lineas.append(f"Sin territorio (solo los ve el administrador): {sin}.")
    if sin_territorio:
        lineas.append("Nombres de comuna no reconocidos: " + ", ".join(sorted(sin_territorio)))
    return lineas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paquete")
    ap.add_argument("--gestion", help="JSON {bip: datos} con la gestión manual a migrar")
    ap.add_argument("--url", default=os.environ.get("CARTERA_URL", "http://127.0.0.1:8090"))
    a = ap.parse_args()

    s = Servidor(a.url)
    if os.environ.get("CARTERA_TOKEN"):
        s.token = os.environ["CARTERA_TOKEN"]
    else:
        correo, clave = os.environ.get("CARTERA_SUPERUSUARIO"), os.environ.get("CARTERA_CLAVE")
        if not correo or not clave:
            sys.exit("Faltan CARTERA_TOKEN, o CARTERA_SUPERUSUARIO y CARTERA_CLAVE")
        s.entrar(correo, clave)

    with open(a.paquete, encoding="utf-8") as f:
        paquete = json.load(f)
    gestion = None
    if a.gestion:
        with open(a.gestion, encoding="utf-8") as f:
            gestion = json.load(f)
    for linea in subir(s, paquete.get("docs", paquete), gestion):
        print(linea)


if __name__ == "__main__":
    main()
