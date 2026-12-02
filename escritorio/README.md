# App de escritorio Cartera DIPIR

Ventana de escritorio (Tauri 2) para Windows y Mac que abre el servidor de la cartera (`servidor/`).

- La primera vez pide la dirección del servidor (solo `https://`, o `http://127.0.0.1` en el PC del administrador) y la recuerda.
- Todo lo demás (ingreso, panel, datos) lo entrega el servidor, así que las mejoras del panel llegan sin reinstalar.
- No guarda datos ni claves en disco, y las páginas no tienen ningún permiso sobre el sistema (`capabilities/default.json` vacío).

## Compilar

```sh
cd escritorio
npm ci
npx tauri build            # en Windows: .msi y .exe; en Mac: .dmg
```

GitHub Actions (`.github/workflows/escritorio.yml`) compila los instaladores de Windows y Mac en cada cambio y los deja como artefactos del workflow.

## Versiones y actualización automática

Al abrir, la app consulta `latest.json` en https://github.com/lolopo76/cartera-dipir-versiones (repositorio público que solo tiene instaladores). Si hay una versión más nueva, la descarga, verifica la firma con la llave pública de `tauri.conf.json`, la instala y se reinicia. Una versión sin esa firma no se instala.

Para publicar una versión: subir `version` en `src-tauri/tauri.conf.json` y `src-tauri/Cargo.toml`, y crear el tag `app-vX.Y.Z`. El workflow `versiones.yml` compila, firma y publica. Necesita tres secretos en este repositorio: `TAURI_SIGNING_PRIVATE_KEY`, `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` y `VERSIONES_TOKEN` (token fine-grained con Contents: Read and write solo sobre `cartera-dipir-versiones`).

Los instaladores aún no llevan firma de editor (Windows muestra "editor desconocido"; Mac pide abrir con clic derecho). Eso requiere un certificado de Windows y la cuenta de desarrollador de Apple.

El ícono sale de `icono.png` (`npx tauri icon icono.png -o src-tauri/icons`).
