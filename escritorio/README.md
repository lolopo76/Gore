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

GitHub Actions (`.github/workflows/escritorio.yml`) compila los instaladores de Windows y Mac en cada cambio y los deja como artefactos del workflow. Todavía no van firmados: Windows mostrará "editor desconocido" y Mac pedirá abrirla con clic derecho. La firma y la actualización automática llegan en la etapa 5.

El ícono sale de `icono.png` (`npx tauri icon icono.png -o src-tauri/icons`).
