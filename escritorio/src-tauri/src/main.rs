// Cartera DIPIR: ventana de escritorio que abre el servidor de la cartera.
//
// La app no guarda datos ni credenciales en disco: la interfaz y los datos vienen del
// servidor (por el túnel cifrado) y la sesión vive solo mientras la ventana está abierta.
// Las páginas remotas no tienen acceso a funciones del sistema (no se les otorga ningún permiso).
//
// Al abrir, busca una versión nueva en GitHub Releases. Solo instala versiones firmadas con la
// llave del proyecto (la pública va en tauri.conf.json), y luego se reinicia.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri_plugin_updater::UpdaterExt;

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_updater::Builder::new().build())
        .setup(|app| {
            let handle = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                if let Err(e) = actualizar(handle).await {
                    eprintln!("actualización: {e}");
                }
            });
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("no se pudo iniciar la app");
}

async fn actualizar(app: tauri::AppHandle) -> tauri_plugin_updater::Result<()> {
    if let Some(version) = app.updater()?.check().await? {
        version.download_and_install(|_, _| {}, || {}).await?;
        app.restart();
    }
    Ok(())
}
