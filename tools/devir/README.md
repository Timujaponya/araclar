# devir

Aynı depoda çalışan yapay zekâ asistanları (Claude Code, Codex, Antigravity, ...) için ortak iş devri kaydı. Tek dosyalık Python aracı; bağımlılığı yalnızca Python 3.10+ ve git.

## Neden

- **Kayıt deponun git klasöründe** (`.git/devir/`). Aynı deponun bütün çalışma klasörleri (ana klasör, `git worktree` ile açılanlar) aynı kaydı anında görür; başka depolar görmez. Commit'e girmez, dala bağlı değildir, yol hiçbir dosyaya gömülmez.
- **Her asistanın kendi kartı** (`kartlar/<ad>.json`): iki asistan aynı dosyayı düzenleyip birbirini ezmez. Dal, commit, çalışma klasörü ve commit edilmemiş dosyalar kendiliğinden yazılır.
- **Mesaj kutusu** (`mesajlar.jsonl`): "iş bitti", "şu dosyayı değiştirdim" gibi notlar; alıcı oturum başında bir kez görür.
- **Alan çakışması uyarısı:** İki aktif kart aynı dosya desenlerini üstlenirse `ÇAKIŞMA` yazılır.

- **Devret:** `devret` işi bir asistandan ötekine geçirir: devredenin kartı `beklemede` olur, alanı bırakılır, alıcıya görev, dal, son test, sıradaki adım ve açık kararla `DEVİR:` mesajı gider.

## Asistanlar ve ajan adları

| Asistan | Ajan adı | Yönergeyi okuduğu yer | Skill |
| --- | --- | --- | --- |
| Claude Code | `claude` | `CLAUDE.md` (izleniyorsa `CLAUDE.local.md`) | `.claude/skills/devir/` (`/devir`) |
| Codex | `codex` | `AGENTS.md` | `.agents/skills/devir/` (`$devir`) |
| Antigravity | `antigravity` | `AGENTS.md` | `.agents/skills/devir/` (kendiliğinden ya da "devir skill'ini kullan") |

Antigravity çalışma klasöründeki `AGENTS.md`'yi ve `.agents/skills/` altındaki skill'leri okur; ayrı bir dosya gerekmez. Ad listesi sabit değildir: başka bir asistan için kendi adını (küçük harf) kullanman yeter.

Dönüşümlü çalışma (ör. Claude'un kotası bitince Codex, sonra Antigravity):

```
python tools/devir/devir.py devret --ajan claude --kime codex --sonraki "test_x'i düzelt"
# Codex oturumu açılınca:
python tools/devir/devir.py durum --ajan codex      # DEVİR: mesajını görür
python tools/devir/devir.py kaydet --ajan codex --gorev "..." --alan "src/**"
```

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
- `.claude/skills/devir/SKILL.md` (Claude Code, `/devir`) ve `.agents/skills/devir/SKILL.md` (Codex `$devir`, Antigravity); ikisi aynı metin
- `CLAUDE.md` ve `AGENTS.md` sonuna `<!-- devir:basla -->` … `<!-- devir:bitti -->` bloğu (dosya yoksa oluşturur; yeniden kurulumda blok güncellenir, çoğalmaz)

Bunları commit'le.

Arkadaşlarınla paylaştığın bir depoda bu dosyaları git'e sokmak istemiyorsan: `devir kur --yerel`. Dosyalar yazılır ama deponun yerel dışlama listesine (`.git/info/exclude`; commit'lenmez, push'lanmaz) eklenir; `.gitignore`'a ve `exclude`'daki önceki satırlara dokunulmaz. Depoda izlenen `CLAUDE.md` değiştirilmez, blok `CLAUDE.local.md`'ye yazılır; izlenen `AGENTS.md` değiştirilmez (Codex ve Antigravity skill'i kullanır). `pano ekle` bu kipi varsayılan olarak kullanır.

İsteğe bağlı: asistanın oturum başlangıç hook'una `python tools/devir/devir.py durum --ajan <ad> --kisa` ekle; mesajlar oturum açılırken bağlama girer.

## Komutlar

```
python tools/devir/devir.py durum  [--ajan AD] [--kisa] [--isaretleme]
python tools/devir/devir.py kaydet --ajan AD --gorev "..." [--durum aktif|beklemede|bitti]
                                   [--alan "src/**" ...] [--test "..."] [--sonraki "..."] [--karar "..."] [--not "..."]
python tools/devir/devir.py birak  --ajan AD
python tools/devir/devir.py devret --ajan AD --kime AD [--sonraki "..."] [--test "..."] [--karar "..."] [--not "..."]
python tools/devir/devir.py mesaj  --ajan AD --kime AD|hepsi "metin"
python tools/devir/devir.py kur    [HEDEF_DEPO]       (verilmezse bulunulan depo)
python tools/devir/devir.py yukle  [--klasor DIR] [--path-ekleme]
python tools/devir/devir.py kaldir [--klasor DIR] [--path-ekleme]
python tools/devir/devir.py --surum
```

`durum --ajan AD` gösterdiği mesajları okundu sayar; başkasının kutusuna bakarken `--isaretleme` ekle.

## Test

```
python -m unittest tools/devir/test_devir.py      # Windows
python3 -m unittest tools/devir/test_devir.py     # WSL/Linux
```
