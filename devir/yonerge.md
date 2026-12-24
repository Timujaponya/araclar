## Proje günlüğü ve mimari

- **İşe başlarken:** `PROJECT_LOG.md` içindeki proje haritasını ve son kayıtları, `PROJECT_ARCHITECTURE.md` içindeki ilgili bölümü oku. Dokunacağın dosyaları buradan seç; geniş taramayı belgeler yetmezse yap.
- **Her kod değişikliğinden sonra:** **Project Map** bölümünde yalnızca etkilenen satırları güncelle ve **Activity Log** sonuna tarihli kayıt ekle: **Change** (değişiklik ve test sonucu), **Logic** (gerekçe), **Debt** (kalan iş veya bilinen sınır). Önceki kayıtları koru.
- **Yapı değişince** (dizin, bileşen sorumluluğu, veri akışı, bağımlılık, çalıştırma biçimi) `PROJECT_ARCHITECTURE.md` içindeki ilgili bölümü güncelle.
- Belgelere sır, kişisel yol, ham sohbet veya doğrulanmamış karar ve test sonucu yazma. Geçmişi geriye dönük yazarken Git kayıtlarını kaynak göster. Projenin diline uy.

## Asistanlar arası devir

Bu depoda birden fazla asistan sırayla ya da aynı anda çalışabilir. Ortak kayıt git klasöründedir, yalnızca `python tools/devir/devir.py` ile yazılır (WSL'de `python3`). Bütün seçenekler ve devralma adımları `devir` skill'indedir (`/devir`, Codex'te `$devir`); devretmeden ve devralmadan önce onu oku.

Ajan adları: Claude Code `claude`, Codex `codex`, Antigravity `antigravity`. Aynı asistanın eşzamanlı ikinci oturumu ayırt edici bir ad kullanır (ör. `claude-git`).

- **Oturum başında:** `durum --ajan <ad>` çalıştır. Gelen mesajları, devredilen işleri ve çakışmaları kullanıcıya özetle. Çıktı özettir; `…` ile kesilen ya da gösterilmeyen bilgi işini etkiliyorsa `durum --mesaj <no>` veya `durum --ajan <ad> --tam` ile tamamını oku. Kesintiden dönünce de yazmadan önce bak; kartın `devredildi` ise eski işi sürdürme.
- **İlk düzenlemeden önce:** `kaydet --ajan <ad> --durum aktif --gorev "..." --alan "<dosya desenleri>" --sonraki "..."` ile hedefi, kısıtları ve sıradaki adımı yaz. `ÇAKIŞMA` uyarısında o dosyalara dokunmadan önce kullanıcıya sor.
- **Anlamlı bir adım bitince ve uzun işlerden önce:** kartta son testi, açık kararı ve sıradaki adımı güncelle.
- **Oturum kapanmadan ya da kota bitmeden:** alıcı belliyse `devret`; değilse kartı `beklemede` ya da `bitti` yap ve `hepsi`'ne `mesaj` bırak. `--sonraki` somut olsun (dosya, komut).
- **“Devral” denince:** ikinci onay bekleme, yeni kart açma. Önce `durum`, sonra kaynak klasörde Git farkları, sonra `devral`. Birden fazla olası iş varsa hangisi olduğunu sor.
- Eşzamanlı işlerde ayrı dal ve worktree kullan. Diğer asistanın kartını değiştirme.
