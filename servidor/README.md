# Servidor de la Cartera DIPIR (etapas 1 a 4)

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

### Carga automática

```sh
./cartera-servidor serve --http=127.0.0.1:8090 --carpeta "C:/Users/<usuario>/.../Control Cartera Maipo"
```

Con `--carpeta`, el servidor revisa cada minuto las planillas (`.xls`, `.xlsx`) de la carpeta y de `movimientos/`. Cuando algo cambia y lleva 90 segundos sin moverse (ya terminó de copiarse), lanza `carga/carga_automatica.py`, que:

1. Elige los archivos: la planilla de proyectos más reciente seguida de las anteriores (para completar los subtítulos que no traiga), el SAGIR y DAF más recientes, todos los tramos SGD de la última fecha, y `cartera_33`/`cartera_31` solo si no son más viejos que la planilla de esos subtítulos.
2. Corre `build_data.py`, `overlay_cartera.py`, `ledger.py` (con `panel/estado/` y `libro-movimientos.xlsx` de la carpeta) y `build_sgd.py`.
3. Deja el paquete en `panel/data/sistema.json`, como hoy, conservando los temas de reunión del paquete anterior.
4. Lo sube al servidor. El documento `meta` se escribe al final, y las apps abiertas se refrescan al verlo cambiar.

Si los archivos elegidos son los mismos de la última carga, no hace nada. El resultado (o el error) queda en la bitácora como `carga_automatica`. Se ejecuta con un superusuario interno (`carga-automatica@servidor.local`) con clave aleatoria y un token de 30 minutos. En el PC hace falta Python con `pip install xlrd openpyxl`. A mano: `python carga/carga_automatica.py --carpeta "..." [--solo-armar] [--forzar]`.

### Interfaz (ingreso y panel)

El servidor entrega también la interfaz, dentro del mismo ejecutable (`web/`):

- `index.html`: ingreso con correo y clave, y código por correo cuando el perfil lo exige.
- `panel.html`: el panel de siempre, generado desde `panel/cartera-maipo.html` con `python3 -I web/armar_panel.py` (la integración continua revisa que esté al día). No se edita a mano.
- `puente.js`: le da al panel la misma forma de base de datos que tenía en el artefacto, pero sobre el servidor. Arma los documentos con lo que el perfil puede ver, guarda la gestión (si el perfil puede) y refresca solo al llegar una carga o un cambio de gestión. A los datos reservados les muestra "Reservado (persona natural)".

- `admin.html` (solo administrador, botón "Usuarios y bitácora" del panel): crear usuarios con perfil y territorios, cambiar perfil, territorio o estado, restablecer claves (cerrar la sesión abierta del usuario), y revisar la bitácora filtrando por usuario, acción y fecha, incluido el resultado de cada carga automática.

La sesión vive solo en la ventana abierta (8 horas como máximo). Las respuestas llevan política de contenido estricta y prohibición de incrustar el panel en otros sitios. El panel de superusuario (`/_/`) y su login solo responden desde el propio PC, nunca por el túnel.

Se usa desde el navegador (Edge o Chrome). El sitio trae manifiesto e ícono (`app.webmanifest`), así que cada analista puede instalarlo como aplicación con ventana propia, y las mejoras llegan a todos sin reinstalar. La app de escritorio de `escritorio/` queda como alternativa, sin publicar.

### Respaldos

El servidor hace un respaldo diario a las 03:00 en `pb_data/backups` y guarda 14. Como quedan en el mismo disco, hay que copiarlos fuera del PC (disco externo u OneDrive) y cifrar el disco del PC con BitLocker (Windows) o FileVault (Mac).

## Pruebas

```sh
python3 -I pruebas/prueba_permisos.py ./cartera-servidor
python3 -I pruebas/prueba_carga.py
```

Levanta un servidor temporal con datos ficticios y revisa qué ve y qué puede hacer cada perfil. Corre también en GitHub Actions, que además compila el ejecutable para Windows y Mac.

## Instalación

Instalación en el PC servidor: ver [INSTALAR.md](INSTALAR.md) (paquete `cartera-servidor-windows` que arma GitHub Actions, script `instalar-servidor.ps1`, servicio de Windows con `cartera-servidor servicio instalar`, túnel de Cloudflare).
