# Tauri v2 Denemesi ve Karşılaştırma Raporu (Y98 · Y100)

Bu klasör, `pencere/web/` arayüzünü ve mevcut `/islem` JSON sözleşmesini koruyan minimal Tauri v2 prototipini içerir.

## Ölçülen Python + Yerel Sunucu Taban Değerleri (`python deneyler/olcum.py`)

| Ölçüt | Python (ölçülen) | Tauri v2 |
|---|---:|---|
| Çekirdek açılış + `acilis()` | **77.75 ms** | Rust/Cargo kurulu makinede `cargo tauri build` ile ölçülecek |
| Çekirdek tepe bellek (`tracemalloc`) | **147.7 KB** | WebView2 + Rust süreci birlikte ölçülecek |
| Kaynak paket boyutu | **827.0 KB** | Release ikili (~4–8 MB beklenir, WebView2 sistemde hazır) |

> **Ortam notu:** Bu Windows makinesinde `rustc` ve `cargo` kurulu olmadığı için Tauri ikilisi derlenmedi; uydurma sayı yazılmadı. Rust kurulduğunda bu klasörde `cargo tauri build` çalıştırılıp aynı ölçütler doldurulabilir.
