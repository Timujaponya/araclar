# CLAUDE.md

<!-- devir:basla -->
## Asistanlar arası devir

Bu depoda birden fazla asistan (Claude Code, Codex, Antigravity, ...) sırayla ya da aynı anda çalışabilir. Ortak kayıt deponun git klasöründedir ve `tools/devir/devir.py` ile yönetilir; ayrıntılı akış `devir` skill'inde (`.claude/skills/devir/SKILL.md`, `.agents/skills/devir/SKILL.md`). Claude Code'da `/devir`, Codex'te `$devir`; Antigravity `.agents/skills/` altındaki skill'i kendisi bulur, "devir skill'ini kullan" demek yeter.

- **Ajan adları:** Claude Code `claude`, Codex `codex`, Antigravity `antigravity`. Her asistan yalnızca kendi adıyla yazar.
- **Oturum başında:** `python tools/devir/devir.py durum --ajan <ad>`. Sana gelen mesajları (özellikle `DEVİR:` ile başlayanları) ve çakışmaları kullanıcıya özetle.
- **İşe başlarken:** `kaydet` ile görevini, dokunacağın dosya desenlerini (`--alan`) ve sıradaki adımı yaz. `ÇAKIŞMA` uyarısında o dosyalara dokunmadan önce kullanıcıya sor.
- **Anlamlı bir adım bitince:** `kaydet` ile son testi, açık kararı ve sıradaki adımı güncelle; diğerlerinin bilmesi gerekeni `mesaj` ile bırak.
- **İşi başka asistana bırakırken:** `devret --ajan <ad> --kime <diğer> --sonraki "..."`. Kartın `beklemede` olur, alanın bırakılır, alıcıya görev, dal, son test, sıradaki adım ve açık kararla bir devir mesajı gider. Devralan önce `durum` ile okur, kendi `kaydet`'ini açar.
- Eşzamanlı işlerde ayrı dal ve worktree kullan. Diğer asistanın kartını değiştirme.
<!-- devir:bitti -->
