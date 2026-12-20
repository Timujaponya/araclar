# En Yavaş İşlem Ölçümü ve Rust Geçiş Denemesi (Y99)

`python deneyler/olcum.py` çalıştırıldığında elde edilen gerçek süreler:

| İşlem | Ölçülen süre (Python) |
|---|---:|
| 2.000 satır fark hesaplama (`fark_satirlari`) | **48.39 ms** (en yavaş CPU işlemi) |
| 5.000 satır sır tarama (`sir_maskele`) | 8.05 ms |
| 5.000 mesajda SQLite tam metin arama (`ara`) | 1.01 ms |

## Sonuç ve Köprü

- Saf CPU yükünde en yavaş işlem `fark_satirlari` (48.39 ms) çıktı.
- Sıfır bağımlılıklı Rust karşılığı `deneyler/rust-hiz/src/main.rs` olarak yazıldı.
- `deneyler/rust-hiz/kopru.py` ikili derlendiğinde (`cargo build --release`) otomatik Rust motorunu kullanır; Rust kurulu olmayan makinelerde sessizce Python uygulamasına düşer.
