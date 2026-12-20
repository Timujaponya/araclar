# CLAUDE.md

Ortak talimatlar (proje, kurallar, testler, asistanlar arası devir) `AGENTS.md`'de; Codex ve Antigravity de aynı dosyayı okur:

@AGENTS.md

Proje haritası ve çalışma geçmişi [PROJECT_LOG.md](PROJECT_LOG.md), bileşenler ve veri akışı [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md) içinde. Güncelleme kuralı ortak talimattaki **Proje günlüğü ve mimari** bölümündedir.

## Claude Code'a özel

- Ajan adın `claude`; devir için `/devir` skill'i.
- Worktree'ler `.claude/worktrees/` altında açılır; devir kaydı bütün worktree'lerde ortaktır.
