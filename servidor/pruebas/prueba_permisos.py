"""Prueba de permisos del servidor con datos ficticios (nunca datos reales).

Uso: python3 -I pruebas/prueba_permisos.py <binario cartera-servidor>
Levanta el servidor en una carpeta temporal, carga un paquete ficticio con
importar.py y verifica qué ve y qué puede hacer cada perfil.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
SU, CLAVE = "su@prueba.cl", "clave-superusuario-de-prueba-123"

PAQUETE = {
    "cargado": "2026-12-01T12:00:00+00:00",
    "docs": {
        "meta": {"cargado": "2026-12-01T12:00:00+00:00", "totalProyectos": 4},
        "cargas": {"items": [{"fecha": "2026-12-01", "nuevos": 3}]},
        "proyectos_paine": {"items": [
            {"bip": "1001", "comuna": "Paine", "sub": "33", "nombre": "Plaza ficticia", "aprobado": 100,
             "empresa": "JUAN PEREZ SOTO", "rutEmpresa": "12.345.678-9"}]},
        "proyectos_buin": {"items": [
            {"bip": "2001", "comuna": "Buin", "sub": "33", "nombre": "Sede ficticia", "aprobado": 200,
             "empresa": "CONSTRUCTORA FICTICIA LTDA", "rutEmpresa": "76.000.000-1"}]},
        "proyectos_caleradetango": {"items": [
            {"bip": "3001", "comuna": "Calera de Tango", "sub": "33", "nombre": "Cancha ficticia", "aprobado": 300}]},
        "proyectos_otros": {"items": [
            {"bip": "9001", "comuna": "Regional", "sub": "29", "nombre": "Proyecto regional ficticio", "aprobado": 900}]},
        "libro": {"items": [
            {"id": "m1", "bip": "1001", "comuna": "Paine", "tipo": "Pago 31", "monto": 50, "proveedor": "MARIA GONZALEZ ROJAS"},
            {"id": "m2", "bip": "2001", "comuna": "Buin", "tipo": "Transferencia 33", "monto": 70, "proveedor": "MUNICIPALIDAD DE BUIN"}]},
        "movimientos": {"items": [{"id": "m1", "bip": "1001", "tipo": "Pago 31", "monto": 50, "proveedor": "MARIA GONZALEZ ROJAS"}]},
        "historial": {"items": {"1001": [{"carga": "2026-11-01", "cambios": {"aprobado": [90, 100]}}]}},
        "cuadratura": {"carga": "2026-12-01", "items": [{"bip": "2001", "fam": "33", "regla": "x", "monto": 1}]},
        "sgd": {"archivo": "x.xls", "items": {"1001": [{"id": "d1", "materia": "Oficio"}]}},
        "temas": {"items": {"2001": [{"tema": "Remesas", "monto": 5}]}},
    },
}

fallos = []


def chequear(cond, texto):
    print(("OK   " if cond else "FALLA") + " " + texto)
    if not cond:
        fallos.append(texto)


def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Cliente:
    def __init__(self, url, token=None):
        self.url, self.token = url, token

    def pedir(self, metodo, ruta, cuerpo=None):
        req = urllib.request.Request(self.url + ruta, method=metodo,
                                     data=json.dumps(cuerpo).encode() if cuerpo is not None else None)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", self.token)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                t = r.read()
                return r.status, (json.loads(t) if t else None)
        except urllib.error.HTTPError as e:
            t = e.read()
            return e.code, (json.loads(t) if t else None)

    def lista(self, col, filtro=""):
        q = urllib.parse.urlencode({"perPage": 500, "filter": filtro})
        return self.pedir("GET", f"/api/collections/{col}/records?{q}")


def main():
    binario = os.path.abspath(sys.argv[1])
    tmp = tempfile.mkdtemp(prefix="cartera-prueba-")
    datos = os.path.join(tmp, "pb_data")
    subprocess.run([binario, "--dir", datos, "migrate", "up"], check=True, capture_output=True)
    subprocess.run([binario, "--dir", datos, "superuser", "upsert", SU, CLAVE], check=True, capture_output=True)
    puerto = puerto_libre()
    url = f"http://127.0.0.1:{puerto}"
    srv = subprocess.Popen([binario, "--dir", datos, "serve", f"--http=127.0.0.1:{puerto}"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(url + "/api/health", timeout=1)
                break
            except Exception:
                time.sleep(0.1)

        paquete = os.path.join(tmp, "sistema.json")
        with open(paquete, "w") as f:
            json.dump(PAQUETE, f)
        gestion = os.path.join(tmp, "gestion.json")
        with open(gestion, "w") as f:
            json.dump({"1001": {"estado": "En ejecución"}, "2001": {"notas": "ficticia"}}, f)
        env = dict(os.environ, CARTERA_SUPERUSUARIO=SU, CARTERA_CLAVE=CLAVE)
        r = subprocess.run([sys.executable, "-I", os.path.join(AQUI, "..", "importar.py"), paquete,
                            "--gestion", gestion, "--url", url], env=env, capture_output=True, text=True)
        print(r.stdout, r.stderr)
        chequear(r.returncode == 0, "el importador termina sin error")

        su = Cliente(url)
        _, a = su.pedir("POST", "/api/collections/_superusers/auth-with-password", {"identity": SU, "password": CLAVE})
        su.token = a["token"]
        _, t = su.lista("territorios")
        terr = {x["clave"]: x["id"] for x in t["items"]}
        chequear(len([x for x in t["items"] if x["tipo"] == "comuna"]) == 52, "hay 52 comunas de la RM")

        def usuario(correo, rol, territorios, activo=True):
            c, u = su.pedir("POST", "/api/collections/users/records", {
                "email": correo, "password": "clave-larga-123", "passwordConfirm": "clave-larga-123",
                "rol": rol, "territorios": [terr[x] for x in territorios], "activo": activo})
            assert c == 200, u
            c, imp = su.pedir("POST", f"/api/collections/users/impersonate/{u['id']}", {})
            return Cliente(url, imp["token"]), u

        admin, _ = usuario("admin@prueba.cl", "admin", [])
        paine, u_paine = usuario("paine@prueba.cl", "consulta", ["paine"])
        maipo, _ = usuario("maipo@prueba.cl", "consulta", ["provincia-maipo"])
        editor_buin, _ = usuario("buin@prueba.cl", "editor", ["buin"])
        _, inactivo = usuario("inactivo@prueba.cl", "consulta", ["paine"], activo=False)
        anonimo = Cliente(url)

        def bips(cliente, filtro='tipo = "proyecto"'):
            c, r = cliente.lista("registros", filtro)
            return sorted(x["bip"] for x in r["items"]) if c == 200 else c

        chequear(bips(admin) == ["1001", "2001", "3001", "9001"], "el admin ve todos los proyectos")
        chequear(bips(paine) == ["1001"], "consulta Paine ve solo Paine")
        chequear(bips(maipo) == ["1001", "2001", "3001"], "consulta provincia Maipo ve sus 3 comunas, no el regional")
        chequear(bips(anonimo) in ([], 401, 403), "sin sesión no se ve nada")
        _, r = paine.lista("registros", 'tipo = "libro"')
        chequear([x["bip"] for x in r["items"]] == ["1001"], "consulta Paine ve solo movimientos de Paine")

        _, r = paine.lista("registros", 'bip = "1001" && tipo = "proyecto"')
        p = r["items"][0]
        chequear("personas" not in p and "empresa" not in p["datos"] and "rutEmpresa" not in p["datos"],
                 "consulta no ve nombre ni RUT de persona natural")
        chequear(p["datos"].get("personaReservada") is True, "el registro marca que hay datos reservados")
        _, r = admin.lista("registros", 'bip = "1001" && tipo = "proyecto"')
        chequear(r["items"][0].get("personas", {}).get("rutEmpresa") == "12.345.678-9", "el admin sí ve el RUT")
        _, r = maipo.lista("registros", 'bip = "2001" && tipo = "proyecto"')
        chequear(r["items"][0]["datos"].get("empresa") == "CONSTRUCTORA FICTICIA LTDA", "las empresas se ven normal")
        c, r = paine.lista("registros", 'personas.rutEmpresa ~ "12"')
        chequear(c != 200 or len(r["items"]) == 0, "consulta no puede buscar por el campo reservado")

        _, r = paine.lista("gestion")
        chequear([x["bip"] for x in r["items"]] == ["1001"], "consulta Paine ve la gestión de Paine")
        g1001 = r["items"][0]["id"]
        c, _ = paine.pedir("PATCH", f"/api/collections/gestion/records/{g1001}", {"datos": {"estado": "x"}})
        chequear(c in (400, 403, 404), "consulta no puede modificar la gestión")
        _, r = editor_buin.lista("gestion")
        g2001 = r["items"][0]["id"]
        c, r2 = editor_buin.pedir("PATCH", f"/api/collections/gestion/records/{g2001}", {"datos": {"notas": "editada"}})
        chequear(c == 200 and r2["editadoPor"], "editor Buin modifica la gestión de Buin y queda registrado")
        c, _ = editor_buin.pedir("PATCH", f"/api/collections/gestion/records/{g2001}", {"comuna": terr["paine"]})
        chequear(c in (400, 403, 404), "editor no puede mover un BIP a otra comuna")
        c, _ = editor_buin.pedir("PATCH", f"/api/collections/gestion/records/{g1001}", {"datos": {"x": 1}})
        chequear(c in (400, 403, 404), "editor Buin no modifica la gestión de Paine")
        c, _ = editor_buin.pedir("DELETE", f"/api/collections/gestion/records/{g2001}")
        chequear(c in (400, 403, 404), "editor no puede borrar gestión")

        _, r = paine.lista("registros", 'tipo = "proyecto"')
        rid = r["items"][0]["id"]
        c, _ = admin.pedir("PATCH", f"/api/collections/registros/records/{rid}", {"datos": {}})
        chequear(c in (400, 403, 404), "ni el admin edita a mano los datos de la carga (solo el importador)")

        _, r = paine.lista("users")
        chequear([x["email"] for x in r["items"]] in ([u_paine["email"]], []), "consulta solo se ve a sí mismo")
        c, _ = paine.pedir("PATCH", f"/api/collections/users/records/{u_paine['id']}", {"rol": "admin"})
        chequear(c in (400, 403, 404), "consulta no puede subirse de perfil")
        c, _ = paine.pedir("POST", "/api/collections/users/records",
                           {"email": "x@prueba.cl", "password": "clave-larga-123", "passwordConfirm": "clave-larga-123",
                            "rol": "admin", "activo": True})
        chequear(c in (400, 403), "nadie se registra solo")
        c, r = admin.pedir("PATCH", f"/api/collections/users/records/{u_paine['id']}", {"territorios": [terr["buin"]]})
        chequear(c == 200, "el admin cambia el territorio de un analista")
        chequear(bips(paine) == ["2001"], "el cambio de territorio rige de inmediato")
        c, _ = admin.pedir("PATCH", f"/api/collections/users/records/{u_paine['id']}",
                           {"password": "clave-nueva-456789", "passwordConfirm": "clave-nueva-456789"})
        chequear(c == 200, "el admin restablece la clave de un analista sin conocer la anterior")
        c, r = paine.lista("registros")
        chequear(c == 401 or r["items"] == [], "al cambiar la clave, la sesión abierta del analista deja de ver datos")
        time.sleep(3.5)
        c, r = Cliente(url).pedir("POST", "/api/collections/users/auth-with-password",
                                  {"identity": "paine@prueba.cl", "password": "clave-nueva-456789"})
        paine.token = r["token"]
        c, _ = editor_buin.pedir("PATCH", f"/api/collections/users/records/{u_paine['id']}",
                                 {"password": "otra-clave-123456", "passwordConfirm": "otra-clave-123456"})
        chequear(c in (400, 403, 404), "un editor no puede cambiar la clave de otro")
        _, r = admin.lista("users")
        chequear(all(x.get("email") for x in r["items"]), "el admin ve los correos de todos los usuarios")

        time.sleep(3.5)  # el servidor limita los intentos de login (2 cada 3 s)
        c, _ = anonimo.pedir("POST", "/api/collections/users/auth-with-password",
                             {"identity": inactivo["email"], "password": "clave-larga-123"})
        chequear(c in (400, 401, 403), "un usuario desactivado no puede entrar")
        c, r = anonimo.pedir("POST", "/api/collections/users/auth-with-password",
                             {"identity": "paine@prueba.cl", "password": "clave-nueva-456789"})
        chequear(c == 200 and r.get("token"), "consulta entra con clave (sin segundo factor)")
        time.sleep(3.5)
        c, r = anonimo.pedir("POST", "/api/collections/users/auth-with-password",
                             {"identity": "admin@prueba.cl", "password": "clave-larga-123"})
        chequear(c == 401 and r and r.get("mfaId"), "el admin necesita segundo factor además de la clave")

        _, r = paine.lista("bitacora")
        chequear(r["items"] == [], "consulta no ve la bitácora")
        _, r = admin.lista("bitacora")
        acciones = {x["accion"] for x in r["items"]}
        chequear({"consulta", "modificar", "inicio_sesion"} <= acciones, f"la bitácora registra accesos ({sorted(acciones)})")

        _, r = paine.lista("documentos")
        chequear(sorted(x["clave"] for x in r["items"])[:2] == ["cargas", "cuadratura_meta"], "documentos globales visibles con sesión")
        _, r = anonimo.lista("documentos")
        chequear(r is None or r.get("items") == [], "documentos no se ven sin sesión")

        # Segunda carga: un proyecto desaparece y se elimina.
        PAQUETE["docs"]["proyectos_caleradetango"]["items"] = []
        with open(paquete, "w") as f:
            json.dump(PAQUETE, f)
        time.sleep(3.5)
        r = subprocess.run([sys.executable, "-I", os.path.join(AQUI, "..", "importar.py"), paquete, "--url", url],
                           env=env, capture_output=True, text=True)
        chequear(r.returncode == 0 and bips(admin) == ["1001", "2001", "9001"], "una nueva carga quita lo que ya no viene")
        _, r = admin.lista("gestion")
        chequear(len(r["items"]) == 2, "la gestión manual se conserva entre cargas")
    finally:
        srv.terminate()
        srv.wait()

    print(f"\n{len(fallos)} fallas")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
