# devir

Kurulum proje kökünde eksik `PROJECT_LOG.md` ve `PROJECT_ARCHITECTURE.md` dosyalarını oluşturur. Var olan belgeler yeniden yazılmaz. Her kod değişikliğinden sonra asistan proje haritasının ilgili satırlarını günceller ve tarihli Change, Logic, Debt kaydı ekler. Mimari değiştiyse yapı belgesini de günceller. Bu kuralın dağıtılan kaynağı `yonerge.md` dosyasıdır.

Claude Code (`claude`), Codex (`codex`) ve Antigravity (`antigravity`) için ortak iş devri kaydı. Yalnızca Python 3.10+ ve git gerekir.

## Neden

- **Kayıt deponun git klasöründe** (`.git/devir/`). Aynı deponun bütün çalışma klasörleri (ana klasör, `git worktree` ile açılanlar) aynı kaydı anında görür; başka depolar görmez. Commit'e girmez, dala bağlı değildir, yol hiçbir dosyaya gömülmez.
- **Her asistanın kendi kartı** (`kartlar/<ad>.json`): iki asistan aynı dosyayı düzenleyip birbirini ezmez. Dal, commit, çalışma klasörü ve commit edilmemiş dosyalar kendiliğinden yazılır.
- **Mesaj kutusu** (`mesajlar.jsonl`): "iş bitti", "şu dosyayı değiştirdim" gibi notlar; alıcı oturum başında bir kez görür.
- **Alan çakışması uyarısı:** İki aktif kart aynı dosya desenlerini üstlenirse `ÇAKIŞMA` yazılır.

Kayıt makineye özeldir: depo başka bir makineye klonlanınca kayıt gelmez, aynı depo iki ayrı yere klonlanırsa iki ayrı kayıt olur.

## Makineye kurulum (bir kez)

Bu depodaki aracı bir kez makineye kur; sonra her projede `devir` komutu hazır.

Windows (PowerShell, cmd veya Git Bash):

```powershell
python tools\devir\devir.py yukle
```

WSL / Linux / macOS:

```bash
python3 tools/devir/devir.py yukle
```

- Windows: araç `%LOCALAPPDATA%\devir\`, komutlar `%LOCALAPPDATA%\devir\bin\devir.cmd` (PowerShell, cmd) ve `devir` (Git Bash); `bin` klasörü kullanıcı PATH'ine eklenir. Açık terminalleri yeniden aç.
- WSL/Linux/macOS: araç `~/.local/share/devir/`, komut `~/.local/bin/devir`; `~/.local/bin` PATH'te değilse `~/.bashrc` ve `~/.zshrc` sonuna bir satır eklenir.
- `--path-ekleme`: PATH'e dokunma. `--klasor DIR`: başka klasöre kur.
- Güncellemek için aynı komutu yeniden çalıştır. Kaldırmak için `devir kaldir` (yalnızca kendi dosyalarını ve PATH satırını siler; projelerdeki kayıtlar kalır).
- Windows ve WSL ayrı kurulur (her biri kendi Python'unu kullanır); ikisi aynı projede aynı kaydı görür. Windows git'in açtığı worktree'lerde (`gitdir: C:/...`) WSL'den de çalışır.

## Bir projeye kurulum

```
cd C:/yol/proje
devir kur
```

Proje bir git deposu olmalı. Hedefe şunları yazar:

- `tools/devir/` (araç, skill metni, yönerge bloğu, bu dosya); projede çalışan asistanlar `python tools/devir/devir.py ...` ile kullanır, makineye kurulum şart değildir
- `.claude/skills/devir/SKILL.md` (Claude Code) ve `.agents/skills/devir/SKILL.md` (Codex ve Antigravity) aynı akışı tarif eder.
- `CLAUDE.md` ve `AGENTS.md` sonuna `<!-- devir:basla -->` … `<!-- devir:bitti -->` bloğu (dosya yoksa oluşturur; yeniden kurulumda blok güncellenir, çoğalmaz)

`CLAUDE.md` içinde ayrı satırda `@AGENTS.md` varsa kurulum ortak bloğu yalnızca `AGENTS.md` içinde tutar.

`devir kur --yerel` yeni devir dosyalarını `.git/info/exclude` listesine ekler. `.gitignore` ve önceki dışlama kuralları korunur. İzlenen talimat dosyalarına yeni blok eklenmez. Claude ortak yönergeyi almıyorsa `CLAUDE.local.md` kullanılır. Codex ve Antigravity ortak skill'i kullanır. `pano ekle` varsayılan olarak bu kipi kullanır.

İsteğe bağlı: asistanın oturum başlangıç hook'una `python tools/devir/devir.py durum --ajan <ad> --kisa` ekle; mesajlar oturum açılırken bağlama girer.

## Komutlar

```
python tools/devir/devir.py durum  [--ajan AD] [--tam | --kisa] [--mesaj NO ...] [--isaretleme]
python tools/devir/devir.py kaydet --ajan AD --gorev "..." [--durum aktif|beklemede|bitti]
                                   [--alan "src/**" ...] [--test "..."] [--sonraki "..."] [--karar "..."] [--not "..."]
python tools/devir/devir.py birak  --ajan AD
python tools/devir/devir.py devret --ajan AD --kime AD [--sonraki "..."] [--test "..."] [--karar "..."] [--not "..."]
python tools/devir/devir.py devral --ajan AD [--kimden AD]
python tools/devir/devir.py mesaj  --ajan AD --kime AD|hepsi "metin"
python tools/devir/devir.py kur    [HEDEF_DEPO]       (verilmezse bulunulan depo)
python tools/devir/devir.py yukle  [--klasor DIR] [--path-ekleme]
python tools/devir/devir.py kaldir [--klasor DIR] [--path-ekleme]
python tools/devir/devir.py --surum
```

`durum --ajan AD` gösterdiği mesajları okundu sayar; başkasının kutusuna bakarken `--isaretleme` ekle.

## İş devri

Ani kesintide kaynak kart `aktif` kalsa bile kaynak çalışma klasöründe `python tools/devir/devir.py devral --ajan codex` çalışır. Birden çok açık iş varsa `--kimden claude` ekle. Alıcının başka bir açık görevi varsa ayrı bir ad kullan. Araç görev, alan, test, karar, not ve sonraki adımı alıcının kartına taşır. Dalı doğrular, değişen dosyaları Git'ten yeniden okur. Eski kartın o sürümü `devredildi` görünür. Dosyalar ve kaynak kart değişmez. Bu işlem çalışan bir süreci durdurmaz.

Planlı devirde devreden asistan `devret --ajan claude --kime codex` çalıştırır. Kart `beklemede` olur ve alıcıya görev, dal, klasör, alan, son test, sonraki adım ve açık kararla mesaj gider. Birden çok açık iş olsa da `devral`, alıcıya devredilen tek işi seçer. Devralan, karttaki klasörü ve dalı doğruladıktan sonra kendi kartını `aktif` yapar. Yalnızca iki aktif kart aynı alana dokunduğunda uyarı çıkar. Uyarı dosyaları kilitlemez.

## Kaynak depoda test

```
python -m unittest discover -s devir      # Windows
python3 -m unittest discover -s devir     # WSL/Linux
```
