## Proje günlüğü ve mimari

- İşe başlarken `PROJECT_LOG.md` içindeki proje haritasını, son kayıtları ve `PROJECT_ARCHITECTURE.md` içindeki ilgili bölümü oku.
- Her kod değişikliğinden sonra `PROJECT_LOG.md` içindeki **Project Map** bölümünde yalnızca etkilenen satırları güncelle. **Activity Log** sonuna tarihli bir kayıt ekle. **Change:** değişiklik ve test sonucu, **Logic:** gerekçe, **Debt:** kalan iş veya bilinen sınır. Önceki kayıtları koru.
- Dizinler, bileşen sorumlulukları, veri akışı, bağımlılıklar veya çalıştırma biçimi değiştiğinde `PROJECT_ARCHITECTURE.md` içindeki ilgili bölümleri güncelle. Sırları, kişisel yolları ve ham sohbetleri belgelere yazma.
- Mevcut belgelere ve projenin diline uy. Geçmişi geriye dönük yazarken Git kayıtlarını kaynak göster ve doğrulanmamış karar veya test sonucu ekleme. Günlük ve mimari, asistanlar arası devir kartından ayrı tutulur.

## Asistanlar arası devir

Bu depoda birden fazla asistan (Claude Code, Codex, Antigravity, ...) sırayla ya da aynı anda çalışabilir. Ortak kayıt deponun git klasöründedir ve `tools/devir/devir.py` ile yönetilir; ayrıntılı akış `devir` skill'inde (`.claude/skills/devir/SKILL.md`, `.agents/skills/devir/SKILL.md`). Claude Code'da `/devir`, Codex'te `$devir`, Antigravity'de `/devir` (ya da skill kendiliğinden).

Ajan adları: Claude Code `claude`, Codex `codex`, Antigravity `antigravity`. Aynı asistanın aynı anda iki oturumu varsa ikincisi ayırt edici bir ad kullanır (ör. `claude-git`).

- **Oturum başında:** `python tools/devir/devir.py durum --ajan <ad>`. Sana gelen mesajları, devredilen işleri ve çakışmaları kullanıcıya özetle.
- **Yeni işe başlarken:** ilk düzenlemeden önce `kaydet --durum aktif` ile kullanıcının hedefini, kısıtları, dosya desenlerini (`--alan`) ve sıradaki adımı yaz. Önceki işten kalan test, karar ve notları güncelle. Uzun sürecek işlerden önce kartı güncelle. `ÇAKIŞMA` uyarısında ilgili dosyalara dokunmadan önce kullanıcıya sor.
- **Anlamlı bir adım bitince:** `kaydet` ile son testi, açık kararı ve sıradaki adımı güncelle.
- **Devrederken (oturum kapanmadan, kota bitmeden):** alıcı belliyse `devret --ajan <ad> --kime <diğer> --sonraki "..."` kartı beklemeye alır ve alıcıya mesaj bırakır. Belli değilse kartı `--durum beklemede` (yarım) ya da `bitti` yap, `hepsi`'ne `mesaj` bırak. `--sonraki` somut olsun (hangi dosya, hangi komut).
- **“Devral” denince:** önce `durum` ile kaynağı bul. Kaynak klasörde dalı, Git farklarını ve yeni dosyaları kontrol et. Yeni kart açmadan `python tools/devir/devir.py devral --ajan <ad>` çalıştır. Kaynak belliyse `--kimden <kaynak>` ekleyebilirsin. Önceden mesaj veya ikinci onay gerekmez, kesintide kart `aktif` kalabilir. Birden fazla olası iş varsa hangisini devralacağını sor. Başka bir aktif asistanla çakışmayı atlama.
- **Kesintiden dönünce:** yazmadan önce `durum` çıktısını kontrol et. Kartın `devredildi` görünüyorsa eski işi sürdürme.
- Eşzamanlı işlerde ayrı dal ve worktree kullan. Diğer asistanın kartını değiştirme.
