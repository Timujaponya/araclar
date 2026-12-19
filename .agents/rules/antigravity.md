---
trigger: always_on
---

# Antigravity'ye özel

Ortak talimatlar `AGENTS.md`'de (Antigravity onu kendiliğinden yükler). Bu dosya yalnızca Antigravity'ye özgü olanı tutar.

- Devir kaydındaki ajan adın `antigravity`. Oturumun ilk işi: `python tools/devir/devir.py durum --ajan antigravity`; çıkan mesajları, devredilen işleri ve çakışmaları kullanıcıya özetle.
- Devir akışı `.agents/skills/devir/SKILL.md` skill'inde; `/devir` ile de çağrılır.
- Aynı anda iki Antigravity ajanı (Agent Manager) çalıştırıyorsan ikincisi `antigravity-2` gibi ayrı bir ad ve ayrı bir worktree kullanır.
