# AGENTS.md

Bu dosya bu depoda çalışan bütün asistanların (Claude Code, Codex, Antigravity, ...) ortak talimatıdır. Codex ve Antigravity bu dosyayı doğrudan okur; Claude Code `CLAUDE.md` içindeki `@AGENTS.md` satırıyla okur. Ortak kuralı yalnızca burada değiştir; asistana özel not o asistanın dosyasına (`CLAUDE.md`, `.agents/rules/`) gider.

## Uygulama planı

Bütün araçlar uzun vadede aynı sohbet penceresinden kullanılacak. Hiçbir araç için ayrı bir pencere geliştirme. 1.0 sonrası planı `YOL_HARITASI.md` dosyasında takip et.

## Proje

[Proje haritası ve geçmiş](PROJECT_LOG.md) · [Mimari ve veri akışı](PROJECT_ARCHITECTURE.md). Kurulumla dağıtılan günlük kuralının kaynağı `devir/yonerge.md` dosyasıdır.

`araclar`: Windows (PowerShell, cmd, Git Bash) ve WSL'de aynı çalışan geliştirici araçları. Kullanıcı belgesi `README.md` ve `REHBER.md`.

- `devir/devir.py`: asistanlar arası iş devri kaydı (tek dosya, yalnızca standart kütüphane). **Kaynak burası.** `tools/devir/`, `.claude/skills/devir/` ve `.agents/skills/devir/` bundan üretilen kopyalardır; elle düzenleme, `devir/` altında değiştirip `python devir/devir.py kur` çalıştır.
- `pano/`: git projeleri panosu. `cekirdek.py`, `gecmis.py`, `eylemler.py`, `komutlar.py`, `gitislem.py` standart kütüphane; `arayuz.py`, `ekranlar.py`, `gitekran.py` Textual.
- `bakim/`: bakım ve temizlik merkezi; araçlar `bakim/eklentiler/*.py`.
- `asistanlar/`: sohbet penceresinin asistan adaptörleri (ortak sözleşme `temel.py`, ACP konuşanlar için `acp.py`, sohbette asistan değiştirme `gecis.py`). Yeni asistan tek dosyadır; adımlar `asistanlar/__init__.py` başında. Pencere koduna asistana özel dal ekleme.
- `pencere/`: sohbet penceresi (`araclar sohbet`). `merkez.py` sohbetler, izinler ve kayıt; `isler.py` sohbetlerin devir kartları, yarım işler ve ayrı çalışma kopyası; `sohbet_ek.py` ekler, hepsine sorma, test ve yedek; `isplani.py` iş planı, kapsam ve eklentiler; `tarayici.py` ortak tarayıcı (Playwright MCP); `gerial.py` yanıtlardaki değişiklikleri geri alma; `sunucu.py` yalnızca bu bilgisayara açık, anahtarlı yerel sunucu; `web/` arayüz (metinler Türkçe, İngilizcesi `web/en.js`). İki taraf yalnızca JSON iletileriyle konuşur, iletilere Python'a özgü nesne koyma.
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
python -m unittest test_kur.py test_asistanlar.py test_pencere.py
```

WSL'de `python3`. Arayüz testleri Textual yoksa atlanır.

- Kullanıcıya görünen bir davranış değişirse `README.md`/`REHBER.md`'yi de güncelle.
- Commit, push, birleştirme ve dal silme kullanıcının isteğiyle yapılır.

<!-- devir:basla -->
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
<!-- devir:bitti -->
