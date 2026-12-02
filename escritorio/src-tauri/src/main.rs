// Cartera DIPIR: ventana de escritorio que abre el servidor de la cartera.
//
// La app no guarda datos ni credenciales en disco: la interfaz y los datos vienen del
// servidor (por el túnel cifrado) y la sesión vive solo mientras la ventana está abierta.
// Las páginas remotas no tienen acceso a funciones del sistema (no se les otorga ningún permiso).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("no se pudo iniciar la app");
}
