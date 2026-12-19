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
