// Araçlar Tauri v2 JSON ileti köprüsü prototipi (Y98 · Y100)
use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Deserialize)]
struct IslemIstegi {
    islem: String,
    #[serde(default)]
    veri: Value,
}

#[derive(Serialize)]
struct IslemYaniti {
    veri: Value,
}

#[tauri::command]
fn islem(istek: IslemIstegi) -> Result<IslemYaniti, String> {
    // Mevcut /islem JSON sözleşmesini yerel Python sunucusuna veya yerleşik çekirdeğe iletir.
    Ok(IslemYaniti {
        veri: serde_json::json!({
            "islem": istek.islem,
            "alindi": true,
            "veri": istek.veri
        }),
    })
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![islem])
        .run(tauri::generate_context!())
        .expect("Tauri penceresi başlatılamadı");
}
