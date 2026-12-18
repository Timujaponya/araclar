## Asistanlar arası devir

Bu depoda birden fazla asistan (Claude Code, Codex, Antigravity, ...) sırayla ya da aynı anda çalışabilir. Ortak kayıt deponun git klasöründedir ve `tools/devir/devir.py` ile yönetilir; ayrıntılı akış `devir` skill'inde (`.claude/skills/devir/SKILL.md`, `.agents/skills/devir/SKILL.md`). Claude Code'da `/devir`, Codex'te `$devir`, Antigravity'de `/devir` (ya da skill kendiliğinden).

Ajan adları: Claude Code `claude`, Codex `codex`, Antigravity `antigravity`. Aynı asistanın aynı anda iki oturumu varsa ikincisi ayırt edici bir ad kullanır (ör. `claude-git`).

- **Oturum başında:** `python tools/devir/devir.py durum --ajan <ad>`. Sana gelen mesajları, devredilen işleri ve çakışmaları kullanıcıya özetle.
- **İşe başlarken:** `kaydet` ile görevini, dokunacağın dosya desenlerini (`--alan`) ve sıradaki adımı yaz. `ÇAKIŞMA` uyarısında o dosyalara dokunmadan önce kullanıcıya sor.
- **Anlamlı bir adım bitince:** `kaydet` ile son testi, açık kararı ve sıradaki adımı güncelle.
- **Devrederken (oturum kapanmadan, kota bitmeden):** kartı `--durum beklemede` (yarım) ya da `bitti` yap; `--sonraki` somut olsun (hangi dosya, hangi komut). Devralacak asistana ya da `hepsi`'ne `mesaj` bırak.
- **Devralırken:** devredenin kartındaki dal ve klasörde `git status` ile durumu doğrula, sonra kendi kartını aynı görev ve alanla aç.
- Eşzamanlı işlerde ayrı dal ve worktree kullan. Diğer asistanın kartını değiştirme.
