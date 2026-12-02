# Instalar la Cartera DIPIR en el PC servidor (Windows)

Pasos para dejar el servidor funcionando en el PC del administrador y abrirlo a los analistas por un túnel cifrado. Antes de empezar, conviene tener la autorización de TI del GORE.

## Lo que se necesita

- Permisos de administrador en el PC (o que TI ejecute los pasos 2 y 4).
- Python 3 (https://www.python.org, marcando "Add python.exe to PATH").
- El paquete `cartera-servidor-windows.zip` (artefacto del workflow "Servidor" en GitHub).
- Una cuenta gratuita de Cloudflare y un dominio (unos USD 10 al año).
- Un correo saliente (SMTP) para los códigos de ingreso: el del GORE (lo entrega TI) o una cuenta dedicada.

## 1. Cifrar el disco

En Windows: Configuración > Privacidad y seguridad > Cifrado de dispositivo (o BitLocker). Así, si el PC se pierde, los datos no se pueden leer.

## 2. Instalar el servidor

Descomprimir el paquete y, en PowerShell como administrador:

```powershell
powershell -ExecutionPolicy Bypass -File .\servidor\instalar-servidor.ps1 `
  -Carpeta "C:\Users\<usuario>\...\Control Cartera Maipo" -Correo tu@correo.cl
```

El script instala las librerías de Python, copia el programa a `C:\CarteraDIPIR`, crea la base de datos y deja el servidor como servicio de Windows ("Cartera DIPIR (servidor)"). Ese servicio arranca solo con el PC y vigila la carpeta. Al final muestra dos claves: la de superusuario, que solo sirve en este PC, y tu clave para entrar a la app. Guárdalas en un lugar seguro.

## 3. Correo saliente

Abrir http://127.0.0.1:8090/_/ en este PC y entrar con el superusuario. En Settings > Mail settings, poner los datos SMTP y enviar un correo de prueba. Sin esto, el administrador y los editores no pueden recibir el código de ingreso.

## 4. Túnel de Cloudflare (acceso desde fuera)

1. En https://one.dash.cloudflare.com: Networks > Tunnels > Create a tunnel > Cloudflared. Nombre: `cartera-dipir`.
2. Elegir Windows y copiar el comando `cloudflared.exe service install <token>`. Ejecutarlo en PowerShell como administrador (antes: `winget install Cloudflare.cloudflared`).
3. En "Public hostname": subdominio `cartera`, tu dominio, servicio `HTTP` y URL `127.0.0.1:8090`.
4. En Access > Applications > Add an application > Self-hosted, poner el mismo dominio. Crear una política "Allow" con los correos de los analistas autorizados (método: código por correo, One-time PIN).

Así, nadie que no esté en la lista llega siquiera a la pantalla de ingreso, y no se abre ningún puerto del PC.

## 5. Respaldos

El servidor guarda un respaldo diario en `C:\CarteraDIPIR\datos\backups`. Agregar esa carpeta a OneDrive, o copiarla a un disco externo cada semana.

## 6. Usuarios y app

1. Abrir `https://cartera.<tu-dominio>` en Edge o Chrome y entrar con tu correo y la clave del paso 2.
2. Para dejarla como aplicación (ícono en el escritorio y ventana propia): en Edge, menú `...` > Aplicaciones > "Instalar este sitio como aplicación"; en Chrome, menú `⋮` > "Transmitir, guardar y compartir" > "Instalar página como aplicación". No hay que instalar nada más, y las mejoras llegan solas.
3. En "Usuarios y bitácora", crear a cada analista con su perfil y su provincia o comuna. Agregar su correo también a la política de Cloudflare Access (paso 4). Cada analista hace lo mismo del punto 2 en su equipo.

## Si algo falla

- Ver si el servicio está corriendo: `C:\CarteraDIPIR\servidor\cartera-servidor.exe servicio estado --dir C:\CarteraDIPIR\datos`.
- La bitácora de la app (como administrador) muestra cada carga automática con su resultado o error.
