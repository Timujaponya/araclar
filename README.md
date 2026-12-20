# araclar

[Proje günlüğü](PROJECT_LOG.md) · [Mimari ve klasör yapısı](PROJECT_ARCHITECTURE.md)

Sohbette **Ctrl+K** ile işlem, proje veya sohbet ara. Pano'da **Devir kur** seçildiğinde eksik günlük ve mimari belgeleri projeye göre oluşturulur. Daha önce yazılmış belgeler korunur.

[Ortak yol haritası ve zorluk sırası](YOL_HARITASI.md) · Sohbeti art arda açtığında aynı sunucu kullanılır. Pencere tekrar bağlandığında yanıt otomatik güncellenir. [Taslaklar, kota kesintisi, devir özeti ve yedekler](REHBER.md#sohbet-penceresi) · [Claude’un fikirleriyle karşılaştırma](CLAUDE_FIKIRLERI.md)

Yerel kurulum sorunlarını kontrol etmek için `araclar doktor` çalıştır. Sohbette **Odak** ile listeyi gizleyebilir, **İndir** ile konuşmayı Markdown dosyasına kaydedebilirsin.

Terminalde `araclar` proje özetini ve ana menüyü açar. Ok tuşları ve Enter, fare veya 1–5 ile bir araç aç. Ana menüde **F2** ile araçları gizle veya göster. Alt araçta **F9** ile araç değiştir, **F10** ile ana menüye dön. Basit numaralı menü için `araclar --metin`, kaynaktan çalıştırmak için `python araclar.py` kullan.

Windows (PowerShell, cmd, Git Bash) ve WSL'de aynı şekilde çalışan geliştirici araçları:

- **pano**: kayıtlı git projelerini, dallarını, worktree'lerini, commit edilmemiş değişikliklerini ve devir kartlarını gösteren terminal panosu. Kendisi yalnızca okur; commit, dal, birleştirme, stash, çakışma çözümü ve push için seçili worktree'de **lazygit**'i açar. lazygit yerine pano'nun kendi git ekranı da kullanılabilir (`G`, `pano git`; lazygit kurulu değilse kendiliğinden o açılır).
- Adım adım günlük kullanım: [REHBER.md](REHBER.md).
- **devir** ile Claude Code, Codex ve Antigravity aynı depoda görev paylaşır, birbirine mesaj bırakır ve yarım işi devralır. [Günlük kullanım](REHBER.md#7-asistanlarla-çalışırken-devir) ve [komutlar](devir/README.md).
- **bakim**: bu bilgisayardaki bakım ve temizlik araçlarını tek menüde toplayan merkez (worktree/dal temizliği, devir kayıtları, Windows bakımı, kurulumu kaldırma). Her araç bir eklenti dosyasıdır; yenisini eklemek bir dosya bırakmak kadar kolay. Ayrıntı: [bakim](#bakim-bakım-ve-temizlik-merkezi).

## Kurulum

Kota biterse diğer asistana **“devral”** demen yeterli. Asistan son görev kartını ve diskteki değişiklikleri kontrol eder. [Kesintiden devam etme](REHBER.md#7-asistanlarla-çalışırken-devir)

Gerekenler: Python 3.10+, git, (pano için) lazygit.

Windows'ta (PowerShell):

```powershell
python kur.py yukle
```

WSL'de:

```bash
python3 kur.py yukle
```

Kurulum planını gösterip onay ister (`--evet` sormadan kurar, `--path-ekleme` PATH'e dokunmaz). Yaptığı:

| | Windows | WSL / Linux |
|---|---|---|
| araçlar + venv (Textual) | `%LOCALAPPDATA%\araclar\` | `~/.local/share/araclar/` |
| komutlar | `%LOCALAPPDATA%\araclar\bin\` → `devir.cmd`, `pano.cmd`, `bakim.cmd` (PowerShell, cmd), `devir`, `pano`, `bakim` (Git Bash); kullanıcı PATH'ine eklenir | `~/.local/bin/devir`, `~/.local/bin/pano`, `~/.local/bin/bakim`; PATH'te değilse `~/.bashrc` sonuna bir satır |
| proje listesi | `%USERPROFILE%\.config\pano\projeler.json` | Windows'takiyle aynı dosya (`PANO_AYAR`, başlatıcıya yazılır) |
| Windows Terminal | `pano` ve `pano (WSL)` profilleri (fragment dosyası; `--terminal-profili-yok` ile atlanır) | - |

Windows ve WSL ayrı kurulur (her biri kendi Python'u ve venv'iyle) ama aynı proje listesini görür. Yollar ortak biçimde (`C:/...`) saklanır, WSL'de `/mnt/c/...` olarak açılır. Windows git'in açtığı worktree'ler (`.git` dosyasında `gitdir: C:/...`) WSL'den de okunur.

Güncellemek: depoda aynı komutu yeniden çalıştır. Durum: `python kur.py durum`. Kaldırmak: `python kur.py kaldir` ya da `bakim kurulum kaldir` (proje listesi ve projelerdeki `.git/devir/` kayıtları kalır).

Kurulumdan sonra yeni bir terminal aç.

### lazygit

`kur.py` lazygit'i kurmaz, yalnızca bulunup bulunmadığını söyler.

- Windows: `winget install --id JesseDuffield.lazygit -e`
- WSL (Ubuntu 24.04; sudo istemeden `~/.local/bin`'e, sağlama toplamı doğrulanarak):

```bash
V=$(curl -s https://api.github.com/repos/jesseduffield/lazygit/releases/latest | grep -Po '"tag_name": *"v\K[^"]*')
cd "$(mktemp -d)"
curl -sSLO "https://github.com/jesseduffield/lazygit/releases/download/v$V/lazygit_${V}_linux_x86_64.tar.gz"
curl -sSLO "https://github.com/jesseduffield/lazygit/releases/download/v$V/checksums.txt"
grep " lazygit_${V}_linux_x86_64.tar.gz\$" checksums.txt | sha256sum -c -
tar xf "lazygit_${V}_linux_x86_64.tar.gz" lazygit && install -D -t ~/.local/bin lazygit
```

(Ubuntu 25.10 ve sonrası: `sudo apt install lazygit`.)

## Kullanım

**Sohbet penceresi** için Başlat menüsünden **Araçlar**'ı aç ya da `araclar sohbet` çalıştır. Projeyi seç, ne istediğini yaz. Claude, Codex ve Antigravity arasında aynı sohbette geçiş yapabilir, terminalde yarım kalan işi **Devral** ile sürdürebilirsin. Dosya değişikliklerini ve komutları onay kartından yanıtla, beğenmediğini **Geri al** ile geri çevir. Aynı soruyu bütün asistanlara sorabilir, büyük işi **Proje** ekranında parçalara ayırabilir, arayüzü İngilizce yapabilirsin. **Asistan geçmişi** Claude Code, Codex ve Antigravity'de başlattığın sohbetleri tarar ve Araçlar'a alır; Araçlar'da yazdıkların da o asistanın kendi listesinde görünür. [Modlar, devir, kayıt ve sınırlar](REHBER.md#sohbet-penceresi)

### Canlı yanıt prototipi

Proje klasöründe `araclar baglanti` ile yerel istemcilerin durumunu kontrol et. `araclar baglanti codex --sohbet` tek mesaj alır ve yanıtı geldikçe gösterir. Diğer seçenekler `claude` ve `antigravity`. [Kota, kayıt ve sınırlar](REHBER.md#canlı-yanıt-prototipi)

### 6 Skills

`pano` içinde **6 Skills → + Yeni skill** ile talimat yapıştır, kategori ve asistan seç. Kaynak filtresiyle yalnızca projedeki veya kütüphanendeki kayıtları göster. **Preset / Kur** ile özel seçim yap veya bir preset kaydet. **Proje eklerken kur** seçeneği o preseti varsayılan yapar. [Ayrıntılı kullanım](REHBER.md#skills)

Sohbet penceresinde **Skills** ekranı hangi asistanda hangi skill'in (kullanıcı, proje ya da eklenti) kurulu olduğunu tek tabloda gösterir; skill oluşturma, düzenleme, asistanlar arasında kopyalama, silme ve kütüphaneye alma oradan yapılır.

```powershell
pano skills --ajan claude
pano kur --onizle
pano kur --preset Web
pano kur --skill kod-inceleme test-yaz --ajan claude
```

```
pano [--yenile SN] [--git lazygit|pano]
                          arayüz (SN saniyede bir kendini yeniler; 0: kapalı; varsayılan 30).
                          --git: Enter/g hangi git arayüzünü açsın (varsayılan PANO_GIT, yoksa lazygit)
pano git [YOL] [--panel status|branch|log|stash]
                          pano'nun kendi git ekranı (bulunulan worktree'de; aşağıya bak)
pano ekle [YOL|AD] [--ad AD] [--devirsiz] [--paylasilan]
                          projeyi listeye ekle (worktree verilirse ana depo eklenir; varsayılan: bulunulan klasör)
                          ve devir dosyalarını yalnızca bu bilgisayar için yaz (git dışı, push'lanmaz; aşağıya bak).
                          Zaten kayıtlıysa eksikleri tamamlar. --devirsiz: yazma. --paylasilan: commit'lenecek biçimde yaz
pano ekle YOL --depo-yap  klasör git deposu değilse sormadan git init -b main yapıp ekle
pano depo [YOL]           klasörü yalnızca git deposu yap (dosyalara dokunmaz, commit atmaz, listeye eklemez)
pano cikar AD|YOL         listeden çıkar (dosyalara dokunmaz)
pano liste                kayıtlı projeler
pano tara [KLASÖR] [--derinlik 3] [--ekle]   klasör altındaki git depolarını bul (--ekle: yenileri listeye ekle)
pano ozet [YOL]           bir deponun özeti: worktree'ler, devir kartları, okunmamış mesajlar
pano dal [DAL] [--kok YOL] dalların ana dala göre önde/geride ve birleşmiş durumu
pano gecmis [YOL] [-n 40] commit grafiği
pano temizle [YOL] [--evet]  ana dala girmiş worktree ve dalları listele (--evet: güvenli biçimde sil)
pano ayar                 proje listesi dosyasının yolu
pano rehber [--duz]       kullanım rehberi (REHBER.md)
```

### Arayüz

Üstte projeler, altta seçili projenin altı sekmesi var. **F3** ile işlem ara. **F4** ile ek sütunları ve devir kartlarının ayrıntılarını aç veya kapat. Her proje ve worktree satırında renkli bir durum noktası ve **Ne yapmalı?** sütunu var: kırmızı sorun (çakışma, devir alan çakışması, klasör yok), sarı iş bekliyor (commit, push, pull), camgöbeği bilgi (ana dala girmiş/silinebilir, birleştirilebilir, okunmamış mesaj), yeşil temiz.

- **Proje tablosu**: Ne yapmalı?, dal, değişen, uzak (↑ gönderilmemiş ↓ çekilmemiş, `eşit`, `uzak yok`), worktree sayısı, devir (etkin/toplam kart, `✉` okunmamış, `ÇAKIŞMA`), son commit ve zamanı.
1. **Worktree'ler**: kısa ad (`ana klasör`, `claude · upbeat-x`), dal, Ne yapmalı?, değişen, uzak, ana dala göre (`girmiş`, `↑2 ↓0`), son değişiklik zamanı
2. **Dallar**: son commit tarihi, ana dala (origin/HEAD > main > master) göre önde/geride, birleşmiş mi; `Enter` lazygit'i dallar panelinde açar
3. **Değişenler**: seçili worktree'nin değişen dosyaları ve fark önizlemesi
4. **Devir**: kartlar, çakışma uyarıları, son mesajların metni ve kimin okumadığı (pano okundu saymaz)
5. **Geçmiş**: bütün dalların renkli commit grafiği, dal/etiket rozetleri, seçili commit'in ayrıntısı; `Enter` lazygit'i commit'ler panelinde açar

| Tuş | İş |
|---|---|
| `Enter` | proje satırında: ana klasörde lazygit · worktree satırında: o worktree'de lazygit |
| `g` | seçili worktree'de lazygit |
| `G` | seçili worktree'de pano'nun git ekranı (Dallar/Geçmiş sekmesindeyken o sekmeyle açılır) |
| `o` / `c` / `t` / `e` | seçili worktree'yi dosya gezgininde / VS Code'da / yeni Windows Terminal sekmesinde / Godot editöründe aç |
| `k` | temizlik: ana dala girmiş worktree ve dalları seç, onayla, sil |
| `f` | fetch (uzak depoları oku; yerel dallara dokunmaz) |
| `/` | proje ara (`Esc` temizler) |
| `b` | yalnızca iş bekleyen projeler / hepsi |
| `s` | sırala: ad → iş bekleyen önce → son commit |
| `a` / `T` / `x` | proje ekle / klasörde depo tara / listeden çıkar (onaylı); ekle ve tara devir dosyalarını da yazar (kutu işaretliyse) |
| `i` | seçili projeye eksik devir dosyalarını yalnızca bu bilgisayar için kur (onaylı; git dışı) |
| `r` | hemen yenile (ayrıca 30 sn'de bir ve lazygit'ten dönünce) |
| `1`–`5` · `[` `]` | sekmeler (doğrudan · önceki/sonraki) |
| `Tab` | proje tablosu ↔ sekmedeki tablo |
| `?` / `F1` | kullanım rehberi (Esc ile kapanır) |
| `q` | çık |

Alt satır hedefi gösterir: tuşlar o projede ve o worktree'de çalışır. Godot `GODOT` ortam değişkeninden, PATH'ten ya da `%LOCALAPPDATA%\Programs\Godot` altından bulunur.

Pano kendiliğinden hiçbir şeyi değiştirmez. Yazan işlemler: lazygit'te (commit, birleştirme, push, dal silme; kendi onay pencereleriyle), pano'nun git ekranında (senin tuşunla; geri alınamayanlar onaylı), panoda yalnızca açık onayla temizlikte (`k`) ve proje eklerken ya da `i` ile devir dosyalarını yazarken (commit atmaz). Temizlik `git worktree remove` (değişiklik varsa reddeder) ve `git branch -d` (birleşmemişse reddeder) kullanır, `--force` kullanmaz; öteki ortamın (Windows/WSL) açtığı worktree'leri silmez.

### Proje eklerken devir dosyaları: yalnızca bu bilgisayar

`pano ekle` projeye devir dosyalarını yazar ama **git'e sokmaz**; arkadaşlarınla paylaştığın depoda bu dosyalar push'lanmaz:

- `tools/devir/`, `.claude/skills/devir/`, `.agents/skills/devir/` yazılır.
- `CLAUDE.md` ve `AGENTS.md` depoda yoksa (izlenmiyorsa) oluşturulur ya da sonuna devir bloğu eklenir.
- İzlenen `CLAUDE.md` ortak yönergeyi zaten alıyorsa ek blok gerekmez. Aksi halde Claude için `CLAUDE.local.md` kullanılır. Codex ve Antigravity `.agents/skills/devir` klasörünü paylaşır. Daha önce paylaşılan dosyaya eklenmiş ama commit'lenmemiş devir bloğu oradan alınır.
- Yazılanların hepsi deponun yerel dışlama listesine, `.git/info/exclude`'a eklenir. Bu dosya `.gitignore` gibi çalışır ama commit'lenmez, push'lanmaz, yalnızca senin klonunda geçerlidir. `.gitignore`'a hiç dokunulmaz; `exclude`'daki önceki satırlar korunur, devir kendi işaretli bloğunu ekler (yeniden kurulumda blok güncellenir, çoğalmaz).

Kendi projende devir'i depoya koymak (herkes kullansın) istersen: `pano ekle --paylasilan` ve dosyaları commit'le. Panoda **Ne yapmalı?** sütunu, devir dosyaları commit'lenmemiş ve git dışı da bırakılmamışsa (push'lanmaya açıksa) "devir dosyaları eksik: i ile kur" der.

Not: git dışı dosyalar yeni worktree'lere gelmez; asistanlar worktree'de devir'i makineye kurulu `devir` komutuyla kullanır.

### Windows Terminal profili

Windows'ta kurulum, Windows Terminal'e `pano` ve `pano (WSL)` profillerini ekler (sekme açılır menüsünde). Bunu `settings.json`'a dokunmadan, ayrı bir "fragment" dosyasıyla yapar: `%LOCALAPPDATA%\Microsoft\Windows Terminal\Fragments\araclar\araclar.json`. İstemiyorsan `--terminal-profili-yok`; `kur.py kaldir` dosyayı siler.

### lazygit eklemeleri

lazygit'in panel düzeni değişmez; eksik kalan bilgiler `customCommands` ile eklenir ([pano/lazygit.yml](pano/lazygit.yml)). pano lazygit'i açarken bu dosyayı senin kendi `config.yml`'inin ardından `LG_CONFIG_FILE` ile ekler; kendi ayarın değişmez. lazygit'i doğrudan açtığında bu tuşlar yoktur.

| Tuş | Nerede | İş |
|---|---|---|
| `X` | her yerde | `pano ozet`: worktree'ler, devir kartları, okunmamış mesajlar |
| `Y` | Yerel dallar | seçili dalın ana dala göre önde/geride ve birleşmiş mi |
| `Y` | Worktree'ler | worktree'lerin dalı ve commit edilmemiş değişiklikleri |

### pano'nun git ekranı (lazygit'e seçenek)

lazygit akışı değişmedi: `Enter` ve `g` varsayılan olarak lazygit'i açar. pano'nun kendi git ekranı:

- panoda `G` ile seçili worktree'de, ya da tek başına `pano git [YOL]` ile açılır; `Esc`/`q` panoya döner ve pano yenilenir;
- `PANO_GIT=pano` ortam değişkeni ya da `pano --git pano` ile `Enter`/`g` de bu ekranı açar;
- lazygit kurulu değilse `Enter`/`g` kendiliğinden bu ekrana düşer (uyarıyla).

Üstte worktree, dal, uzak (↑↓), yarım kalmış birleştirme uyarısı, panodaki **Ne yapmalı?** önerileri ve bu worktree'ye/dala ait devir kartları (görev, sıradaki adım) görünür. Dört sekme:

1. **Değişiklikler**: hazırlanmamış (çakışmalılar kırmızı, başta) ve hazırlanan dosyalar, sağda fark önizlemesi, altta commit mesajı
2. **Dallar**: ana dala göre önde/geride, birleşmiş mi, hangi worktree'de açık
3. **Stash**: saklananlar ve içerikleri (stash listesi bütün worktree'lerde ortaktır)
4. **Geçmiş**: commit grafiği ve seçili commit'in ayrıntısı

| Tuş | İş |
|---|---|
| `boşluk` / `Enter` | dosyada: hazırla ↔ geri al · dalda: o dala geç · stash'te: uygula |
| `a` / `u` | hepsini hazırla / hepsinin hazırlığını geri al |
| `c` | commit mesajı kutusu (`Enter` commit'ler, `Esc` listeye döner) · `A`: son commit'i düzelt (onaylı) |
| `n` | yeni dal (açık daldan oluşturur ve geçer) |
| `m` | Dallar'da seçili dalı açık dala birleştir (onaylı, `git merge --no-edit`) |
| `x` | yarım kalan birleştirmeyi iptal et (onaylı, `git merge --abort`) |
| `D` | Dallar'da dal sil (`git branch -d`, onaylı) · Stash'te stash sil (onaylı) |
| `s` / `g` | değişiklikleri sakla (izlenmeyenler dahil) / Stash'te seçiliyi uygula ve listeden çıkar |
| `f` / `p` / `P` | fetch / pull / push |
| `e` | seçili dosyayı VS Code'da aç (çakışma çözmek için) |
| `1`–`4` · `[` `]` · `r` · `?` | sekmeler · yenile · rehber |

Güvenlik: hiçbir yerde `--force` yok. Dal silme yalnızca `git branch -d` (birleşmemiş ya da başka worktree'de açık dalı git reddeder); pull yalnızca `--ff-only` (dallar ayrıştıysa kendiliğinden birleştirmez, söyler); push zorlamasızdır, uzak dal yoksa `origin`'e aynı adla gönderip izletir. Çakışma işaretleri (`<<<<<<<`) duran dosya "çözüldü" diye hazırlanmaz. Parola sorulmaz (gerekirse hata verir), ağ işleri 3 dakikada zaman aşımına uğrar. Yazan git işleri [pano/gitislem.py](pano/gitislem.py)'de, ekran [pano/gitekran.py](pano/gitekran.py)'de.

## bakim: bakım ve temizlik merkezi

`bakim` arayüzü açar: solda araçlar, sağda seçili aracın eylemleri (**Salt okuma**, **Değiştirir** veya **Terminal**), altta çıktı. Araç listesinden Enter ile eylemlere geç, Esc ile geri dön. Enter seçili eylemi çalıştırır. Seçim isteyen eylemler işaretlenebilir bir liste açar (`boşluk` işaretle, `a` hepsi, `Enter` uygula, `Esc` vazgeç), onay isteyenler Evet/Hayır penceresi. `d` bütün araçların durum raporu, `t` bütün temizlikler, `c` çıktıyı siler, `y` eklentileri yeniden yükler (yeni eklenti dosyası için kapatmaya gerek yok), `q` çıkar. Arayüz Textual ister; kurulumun venv'inde vardır, yoksa ya da `bakim --metin` ile numaralı metin menüsü açılır. Kendi kurulumunu silen `kurulum kaldir` yalnızca komut satırından çalışır.

Eski `pano temizle`, `scripts\bakim.ps1` ve `kur.py kaldir` işleri burada tek yerde:

| Araç | Eylemler | İş |
|---|---|---|
| `pano` | `durum`, `temizle` | kayıtlı bütün projelerde ana dala girmiş worktree ve dallar, kopuk worktree kayıtları (`git worktree prune`). Silme `pano temizle` ile aynı güvenli yoldan: değişiklikli worktree'yi ve birleşmemiş dalı git reddeder, `--force` yok |
| `devir` | `durum`, `temizle` | klasörü silinmiş ama hâlâ aktif görünen kartları boşta yapar (sahte ÇAKIŞMA'yı önler); bitmiş/boşta ve 30 günden eski kartları, herkesin okuduğu 30 günden eski mesajları `<.git>/devir/arsiv/`'e taşır. `--gun N`, `--proje AD` |
| `sistem` (Windows) | `durum`, `temizle`, `path`, `baslangic`, `wsl-kucult`, `cop` | disk özeti; Downloads'taki yarım indirme, açılmış zip ve eski yükleyicileri `~\.trash\<tarih>`'e taşır, 7 günden eski Temp dosyalarını siler; ölü/tekrar eden kullanıcı PATH girişleri (yedekli); açılışta başlayan programlar; WSL/Docker sanal diskini küçültme (UAC ister); çöpü kalıcı boşaltma |
| `gelistirici` | `durum`, `temizle` | kendiliğinden yeniden oluşan önbellekler (pip, uv, npm, Yarn, Gradle, NuGet, Dart/Flutter pub, Unity, Godot, JetBrains ve Android Studio'nun caches/index/tmp/log klasörleri), `docker system prune` (birimler kalır) ve proje derleme klasörleri (Unity `Library`/`Temp`/`obj`/`Logs`, Godot `.godot`, Unreal `Intermediate`/`DerivedDataCache`, `node_modules`/`.next`, Flutter `build`/`.dart_tool`, Gradle `.gradle`/`build`, .NET `bin`/`obj`; yalnızca o türün işaret dosyası varsa). Yeniden oluştukları için çöpe taşınmaz, doğrudan silinir; ilgili program (Unity, Godot, IDE) açıksa atlanır. `--gun N` yalnızca N gündür dokunulmamış projeler, `--sadece onbellek\|docker\|proje`, `--kok KLASÖR`. Taranan klasörler: pano'nun proje listesi ve Belgeler altındaki Unity/Godot/Unreal Projects, GitHub, GameDev (`ayar.json`'da `"gelistirici": {"klasorler": [...]}` ile değişir) |
| `kurulum` | `durum`, `kaldir` | araclar kurulumunun durumu; bu bilgisayardan kaldırma (eski, tek başına kurulmuş `devir` varsa onu da) |

```
bakim [--metin]                arayüz (--metin: numaralı metin menüsü)
bakim liste                    araçlar, eylemler, kapalı olanlar, yüklenemeyen eklentiler
bakim durum                    açık araçların hepsinin durum raporu
bakim temizle [--evet]         açık araçların hepsinin temizliği (her biri kendi seçimini/onayını ister)
bakim ARAÇ [EYLEM] [--evet]    ör. bakim pano temizle · bakim sistem path · bakim devir temizle --gun 60
bakim EYLEM                    eylem tek araçtaysa onu çalıştırır: bakim path, bakim cop, bakim wsl-kucult
bakim kapat|ac ARAÇ            aracı menüden çıkar / geri al (dosyaya dokunmaz)
bakim yeni AD                  kendi aracın için şablon yaz
bakim ayar                     ayar dosyası ve eklenti klasörleri
```

Değiştiren her eylem önce ne yapacağını listeler, seçim ya da onay ister; etkileşimsiz çalıştırmada `--evet` yoksa hiçbir şeyi değiştirmez. `--evet` uygun adayların hepsini seçer.

### Araç eklemek ve çıkarmak

Her araç, içinde `ARAC = Arac(...)` tanımlayan bir Python dosyasıdır. `bakim` açılışta şu klasörlerdeki `*.py` dosyalarını yükler (`_` ile başlayanlar atlanır; aynı adlı araçta sonraki klasör kazanır):

1. `bakim/eklentiler/` (depodakiler, kurulumla gelir)
2. `~/.config/bakim/eklentiler/` (senin araçların; güncellemede ve kaldırmada dokunulmaz)
3. `~/.config/bakim/ayar.json` içindeki `"eklenti_klasorleri"` listesi

```powershell
bakim yeni yedekle
```

`~/.config/bakim/eklentiler/yedekle.py` şablonunu yazar; düzenleyip `bakim yedekle` ile çalıştırırsın. Eylem bir `Baglam` alır: `b.sec(liste)` numaralı seçim, `b.onay(soru)`, `b.secenek("gun", "30")` ek argüman, `b.baslik(...)`. `durum` ve `temizle` adlı eylemler `bakim durum` ve `bakim temizle`'ye kendiliğinden katılır. Bozuk bir eklenti ötekileri durdurmaz; `bakim liste` hatasını gösterir. Aracı geçici çıkarmak: `bakim kapat AD`; kalıcı çıkarmak: dosyasını sil (depodakiler için `kur.py`'deki `BAKIM_DOSYALARI`'ndan da çıkar).

## Geliştirme ve test

```powershell
python -m unittest discover -s devir
python -m unittest discover -s pano
python -m unittest discover -s bakim
python -m unittest test_kur.py
```

WSL'de aynı komutlar `python3` ile. Arayüz testleri Textual ister, yoksa atlanır; bir geliştirme venv'iyle çalıştır (`python -m venv .venv` ve `.venv\Scripts\pip install -r gereksinimler.txt`). WSL'de Windows'un açtığı worktree testi `/mnt/c/Users/<ad>` altında geçici depo kurar: `PANO_TEST_WIN_KULLANICI=<ad>` (varsayılan `Public`).

Düzen: `devir/devir.py` (tek dosya, standart kütüphane); `pano/` altında standart kütüphaneyle `cekirdek.py` (git ayrıştırma, yollar, proje listesi, öneriler), `gecmis.py` (commit grafiği), `eylemler.py` (aç, fetch, temizlik, tarama), `komutlar.py` (komut satırı); Textual ile `arayuz.py` ve `ekranlar.py` (açılır pencereler); `bakim/` altında `merkez.py` (metin menüsü, komut satırı, eklenti keşfi), `arayuz.py` (Textual arayüzü) ve `eklentiler/` (pano, devir, sistem, gelistirici, kurulum; standart kütüphane); `kur.py` (kurulum).

## Lisans ve güvenlik

MIT lisansı ([LICENSE](LICENSE)). Güvenlik açığı bildirmek için [SECURITY.md](SECURITY.md).
