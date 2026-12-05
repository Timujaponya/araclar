# AGENTS.md

<!-- devir:basla -->
## Asistanlar arası devir

Bu depoda birden fazla asistan (Claude, Codex, ...) çalışabilir. Ortak kayıt deponun git klasöründedir ve `tools/devir/devir.py` ile yönetilir; ayrıntılı akış `devir` skill'inde (`.claude/skills/devir/SKILL.md`, `.agents/skills/devir/SKILL.md`). Claude Code'da `/devir`, Codex'te `$devir`.

- **Oturum başında:** `python tools/devir/devir.py durum --ajan <ad>` (Claude: `claude`, Codex: `codex`). Sana gelen mesajları ve çakışmaları kullanıcıya özetle.
- **İşe başlarken:** `kaydet` ile görevini, dokunacağın dosya desenlerini (`--alan`) ve sıradaki adımı yaz. `ÇAKIŞMA` uyarısında o dosyalara dokunmadan önce kullanıcıya sor.
- **Anlamlı bir adım bitince ve devrederken:** `kaydet` ile son testi, açık kararı ve sıradaki adımı güncelle; diğer asistanın bilmesi gerekeni `mesaj` ile bırak.
- Eşzamanlı işlerde ayrı dal ve worktree kullan. Diğer asistanın kartını değiştirme.
<!-- devir:bitti -->
