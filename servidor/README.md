# Servidor de la Cartera DIPIR (etapa 1)

Servidor central de la app de escritorio. Corre en el PC del administrador y guarda la cartera con login, perfiles por territorio, datos de personas reservados y bitácora. Está hecho sobre [PocketBase](https://pocketbase.io) v0.40, compilado como un solo ejecutable (`cartera-servidor`) con el esquema y las reglas incluidas.

Este repositorio no guarda datos. Las pruebas usan datos ficticios.

## Perfiles

| Perfil | Ve | Puede |
|---|---|---|
| `admin` | Todo | Crear, modificar y desactivar usuarios; editar gestión; leer la bitácora |
| `editor` | Sus territorios | Editar la gestión por BIP de sus territorios (no moverla de comuna ni borrarla) |
| `consulta` | Sus territorios | Solo mirar |

- Un territorio puede ser comuna, provincia o región. Asignar "Provincia de Maipo" da acceso a sus 4 comunas. Vienen cargadas las 52 comunas de la Región Metropolitana.
- Los datos de la carga semanal (`registros`) solo los escribe el importador con la cuenta de superusuario. Ningún perfil los edita a mano.
- Nadie se registra solo. Un usuario con `activo = false` no puede entrar, y su sesión vigente deja de ver datos.
- La sesión dura 8 horas. `admin` y `editor` necesitan segundo factor (clave + código por correo), así que hay que configurar el correo saliente (SMTP) en el panel de PocketBase antes de crear esas cuentas.
- Nombres y RUT de personas naturales (RUT bajo 50.000.000, o proveedor sin forma de empresa) van al campo oculto `personas`. Los ven `admin` y `editor`; `consulta` solo si se arranca con `CARTERA_PERSONAS_CONSULTA=si`. Tampoco se puede filtrar por ese campo.
- La bitácora guarda inicios de sesión, intentos fallidos, consultas, vistas y cambios, con la IP real del usuario (cabecera `CF-Connecting-IP` del túnel).
- Los intentos de login están limitados (2 cada 3 segundos por IP).

## Uso

```sh
cd servidor
go build -o cartera-servidor .
./cartera-servidor migrate up
./cartera-servidor superuser upsert correo@gore.cl 'una-clave-larga'
./cartera-servidor serve --http=127.0.0.1:8090
```

Escuchar siempre en `127.0.0.1`: nadie entra por un puerto abierto. El acceso desde fuera del PC entra por Cloudflare Tunnel (etapa 5 lo deja automatizado):

1. Crear una cuenta gratuita de Cloudflare y un dominio (unos USD 10 al año).
2. Instalar `cloudflared` y crear un túnel hacia `http://127.0.0.1:8090`.
3. En Cloudflare Zero Trust, crear una aplicación de Access para ese dominio con la política "correo dentro de la lista autorizada" (código por correo). Así nadie fuera de la lista llega siquiera al login.

### Cargar datos

```sh
CARTERA_SUPERUSUARIO=correo@gore.cl CARTERA_CLAVE='...' \
python3 -I importar.py "../Control Cartera Maipo/panel/data/sistema.json" [--gestion gestion.json]
```

Sube el paquete que hoy arman `build_data.py` y `ledger.py`. Cada elemento queda con su comuna; lo que ya no viene en la carga se elimina; la gestión manual nunca se toca salvo con `--gestion`. Los registros de historial de BIP que ya no aparecen en ninguna planilla quedan sin comuna y solo los ve el administrador.

### Respaldos

El servidor hace un respaldo diario a las 03:00 en `pb_data/backups` y guarda 14. Como quedan en el mismo disco, hay que copiarlos fuera del PC (disco externo u OneDrive) y cifrar el disco del PC con BitLocker (Windows) o FileVault (Mac).

## Pruebas

```sh
python3 -I pruebas/prueba_permisos.py ./cartera-servidor
```

Levanta un servidor temporal con datos ficticios y revisa qué ve y qué puede hacer cada perfil. Corre también en GitHub Actions, que además compila el ejecutable para Windows y Mac.

## Próximas etapas

2. Carga automática al dejar archivos en la carpeta.
3. App de escritorio (Tauri) con el panel actual, login y refresco en vivo.
4. Pantalla de administración de usuarios y bitácora.
5. Instaladores y actualización automática desde GitHub Releases; túnel y servicio de Windows/Mac.
