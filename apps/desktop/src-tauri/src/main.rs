// Release builds don't open a console window next to the app.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod engine;

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_http::init())
        .manage(engine::EngineSlot::default())
        .invoke_handler(tauri::generate_handler![engine::connect_engine])
        .run(tauri::generate_context!())
        .expect("the Meyzra window could not be opened");
}
