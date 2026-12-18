# AGENTS.md

Bu dosya bu depoda çalışan bütün asistanların (Claude Code, Codex, Antigravity, ...) ortak talimatıdır. Codex ve Antigravity bu dosyayı doğrudan okur; Claude Code `CLAUDE.md` içindeki `@AGENTS.md` satırıyla okur. Ortak kuralı yalnızca burada değiştir; asistana özel not o asistanın dosyasına (`CLAUDE.md`, `.agents/rules/`) gider.

## Proje

`araclar`: Windows (PowerShell, cmd, Git Bash) ve WSL'de aynı çalışan geliştirici araçları. Kullanıcı belgesi `README.md` ve `REHBER.md`.

- `devir/devir.py`: asistanlar arası iş devri kaydı (tek dosya, yalnızca standart kütüphane). **Kaynak burası.** `tools/devir/`, `.claude/skills/devir/` ve `.agents/skills/devir/` bundan üretilen kopyalardır; elle düzenleme, `devir/` altında değiştirip `python devir/devir.py kur` çalıştır.
- `pano/`: git projeleri panosu. `cekirdek.py`, `gecmis.py`, `eylemler.py`, `komutlar.py`, `gitislem.py` standart kütüphane; `arayuz.py`, `ekranlar.py`, `gitekran.py` Textual.
- `bakim/`: bakım ve temizlik merkezi; araçlar `bakim/eklentiler/*.py`.
- `kur.py`: makineye kurulum. Yeni bir kaynak dosya eklersen `kur.py`'deki dosya listelerine de ekle.

## Kurallar

- Dil Türkçe: kod adları, iletiler, belgeler ve commit mesajları. Commit mesajı biçimi: `<bileşen>: <ne değişti>` (ör. `pano: ...`, `bakim wsl-kucult: ...`).
- Python 3.10+. Çekirdek kod yalnızca standart kütüphane; Textual yalnızca arayüz dosyalarında (`gereksinimler.txt`).
- Her değişiklik Windows'ta ve WSL'de çalışmalı: yolları `pathlib` ile kur, satır sonlarına dikkat et (`.gitattributes`: LF, `.cmd` CRLF).
- Davranış değişikliğine test ekle ve bitirmeden çalıştır:

```
python -m unittest discover -s devir
python -m unittest discover -s pano
python -m unittest discover -s bakim
python -m unittest test_kur.py
```

WSL'de `python3`. Arayüz testleri Textual yoksa atlanır.

- Kullanıcıya görünen bir davranış değişirse `README.md`/`REHBER.md`'yi de güncelle.
- Commit, push, birleştirme ve dal silme kullanıcının isteğiyle yapılır.

<!-- devir:basla -->
## Asistanlar arası devir

Bu depoda birden fazla asistan (Claude Code, Codex, Antigravity, ...) sırayla ya da aynı anda çalışabilir. Ortak kayıt deponun git klasöründedir ve `tools/devir/devir.py` ile yönetilir; ayrıntılı akış `devir` skill'inde (`.claude/skills/devir/SKILL.md`, `.agents/skills/devir/SKILL.md`). Claude Code'da `/devir`, Codex'te `$devir`, Antigravity'de `/devir` (ya da skill kendiliğinden).

Ajan adları: Claude Code `claude`, Codex `codex`, Antigravity `antigravity`. Aynı asistanın aynı anda iki oturumu varsa ikincisi ayırt edici bir ad kullanır (ör. `claude-git`).

- **Oturum başında:** `python tools/devir/devir.py durum --ajan <ad>`. Sana gelen mesajları, devredilen işleri ve çakışmaları kullanıcıya özetle.
- **İşe başlarken:** `kaydet` ile görevini, dokunacağın dosya desenlerini (`--alan`) ve sıradaki adımı yaz. `ÇAKIŞMA` uyarısında o dosyalara dokunmadan önce kullanıcıya sor.
- **Anlamlı bir adım bitince:** `kaydet` ile son testi, açık kararı ve sıradaki adımı güncelle.
- **Devrederken (oturum kapanmadan, kota bitmeden):** kartı `--durum beklemede` (yarım) ya da `bitti` yap; `--sonraki` somut olsun (hangi dosya, hangi komut). Devralacak asistana ya da `hepsi`'ne `mesaj` bırak.
- **Devralırken:** devredenin kartındaki dal ve klasörde `git status` ile durumu doğrula, sonra kendi kartını aynı görev ve alanla aç.
- Eşzamanlı işlerde ayrı dal ve worktree kullan. Diğer asistanın kartını değiştirme.
<!-- devir:bitti -->
