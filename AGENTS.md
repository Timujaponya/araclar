# AGENTS.md

Bu dosya bu depoda çalışan bütün asistanların (Claude Code, Codex, Antigravity, ...) ortak talimatıdır. Codex ve Antigravity bu dosyayı doğrudan okur; Claude Code `CLAUDE.md` içindeki `@AGENTS.md` satırıyla okur. Ortak kuralı yalnızca burada değiştir; asistana özel not o asistanın dosyasına (`CLAUDE.md`, `.agents/rules/`) gider.

## Temel ilke — Kullanım kolaylığı

Her tasarım kararında arayüzün anlaşılır, net ve sade olmasını önceliklendir. Özellik sayısı ile kullanım kolaylığı çatıştığında daha sade çözümü seç.

Sohbet ayrı bir penceredir: Claude Code, Codex ve Antigravity uygulamalarına benzeyen ama daha sade bir düzen kullanır ve devir amacına hizmet eder. Bütün araçlar uzun vadede bu pencereden kullanılacak. 1.0'da pencerede yalnızca Skill'lerin açılıp kapatılması ve Pano özeti var; Bakım ve geri kalan işler terminalde kalır. Hiçbir araç için ayrı bir pencere geliştirme. Terminal ekranlarını modern, sade ve kolay taranabilir tasarla. Başlık, seçili öğe ve ana işlemi tutarlı hizalama, boşluk ve ölçülü vurguyla ayır. Durumu yalnızca renkle anlatma. Gereksiz çerçeve, simge ve sürekli görünen kısayol listelerinden kaçın.

- Kullanıcı ilk bakışta nerede olduğunu, hangi proje veya öğe üzerinde çalıştığını ve sırada ne yapabileceğini görebilsin.
- Her ekranda ana işlemi öne çıkar. Seyrek kullanılan ayarları ihtiyaç anında göster. Her yeni özellik için ayrı menü açma.
- Kısa, somut Türkçe etiketler kullan. Aynı işlem her araçta aynı adla, benzer yerde ve aynı kısayolla sunulsun. Temel işler için komut ezberlemek gerekmesin.
- Sık yapılan işleri güvenli varsayılanlarla kısalt. Geri dönüş ve vazgeçme yolları görünür olsun. Riskli işlemlerde onaydan önce neyin etkileneceğini göster.
- Sonucu açıkça bildir. Hata olursa kullanıcının ne yapabileceğini söyle. Ayrıntılı teknik çıktıyı isteğe bağlı göster.
- Arayüzü teslim etmeden önce dar terminalde de kontrol et. İlk kez kullanan biri rehberi açmadan ana işi bulup tamamlayabiliyor ve geri dönebiliyor mu?

## Proje

`araclar`: Windows (PowerShell, cmd, Git Bash) ve WSL'de aynı çalışan geliştirici araçları. Kullanıcı belgesi `README.md` ve `REHBER.md`.

- `devir/devir.py`: asistanlar arası iş devri kaydı (tek dosya, yalnızca standart kütüphane). **Kaynak burası.** `tools/devir/`, `.claude/skills/devir/` ve `.agents/skills/devir/` bundan üretilen kopyalardır; elle düzenleme, `devir/` altında değiştirip `python devir/devir.py kur` çalıştır.
- `pano/`: git projeleri panosu. `cekirdek.py`, `gecmis.py`, `eylemler.py`, `komutlar.py`, `gitislem.py` standart kütüphane; `arayuz.py`, `ekranlar.py`, `gitekran.py` Textual.
- `bakim/`: bakım ve temizlik merkezi; araçlar `bakim/eklentiler/*.py`.
- `asistanlar/`: sohbet penceresinin asistan adaptörleri (ortak sözleşme `temel.py`, ACP konuşanlar için `acp.py`, sohbette asistan değiştirme `gecis.py`). Yeni asistan tek dosyadır; adımlar `asistanlar/__init__.py` başında. Pencere koduna asistana özel dal ekleme.
- `pencere/`: sohbet penceresi (`araclar sohbet`). `merkez.py` sohbetler, izinler ve kayıt; `isler.py` sohbetlerin devir kartları, yarım işler ve ayrı çalışma kopyası; `tarayici.py` ortak tarayıcı (Playwright MCP); `gerial.py` yanıtlardaki değişiklikleri geri alma; `sunucu.py` yalnızca bu bilgisayara açık, anahtarlı yerel sunucu; `web/` arayüz. İki taraf yalnızca JSON iletileriyle konuşur, iletilere Python'a özgü nesne koyma.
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
