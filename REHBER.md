# Kullanım rehberi

Ana menüde **F2** ile görünür araçları belirle. Boşlukla işaretle, Ctrl+S ile kaydet. Aynı yerden gizlediğin araçları geri getirebilirsin. Kısayol numaraları değişmez. **F9** alt araçlarda geçiş listesini açar. Esc ile seçimden vazgeçebilirsin.

**Genel bakış** kayıtlı proje sayısını, aktif ve bekleyen devir kartlarını gösterir. Kart durumu bir asistanın şu anda çalıştığını garanti etmez. Değişiklik sayısı projenin ana klasörüne aittir. Diğer çalışma klasörleri için Pano'yu aç. **R** ile özeti yenile. Küçük terminalde özet gizlenir.

`araclar` ile ana menüyü aç. **1** Pano, **2** Skills, **3** Bakım ve temizlik, **4** Devir, **5** Rehber. Rakamlar aracı doğrudan açar. Fareyle veya ↑ ↓ ve Enter ile de seçebilirsin. **F10** ile son seçimin korunduğu ana menüye dön. Önce açık iletişim kutularını kapat. Ana menüde **q** veya **Esc** ile çık. Basit menü için `araclar --metin` kullan.

Günlük işler için adım adım anlatım. Bütün komutlar ve ayrıntılar için [README.md](README.md) dosyasına bak.

**pano** projeleri ve çalışma klasörlerini gösterir. **devir** Claude Code, Codex ve Antigravity'nin görevlerini, mesajlarını ve sonraki adımlarını aynı bilgisayarda tutar.

Bu rehberi her zaman açabilirsin: terminalde `pano rehber`, panoda `?` (ya da `F1`; `Esc` kapatır).

Komutlar PowerShell'de, Git Bash'te ve WSL'de aynıdır. Kurulumdan sonra ilk kez yeni bir terminal aç.

---

## 1. İlk kez: projeleri panoya ekle

```powershell
pano ekle "C:\Users\Timucin\Documents\Godot Projects\project"
```

- İstediğin klasörü ver; worktree verirsen ana depo eklenir.
- `pano ekle` üç asistanın kullanacağı devir aracını ve yönergeleri projeye kurar. Mevcut paylaşılan talimat dosyalarını korur.
- Bu dosyalar **yalnızca senin bilgisayarında** kalır, push'lanmaz: hepsi deponun yerel dışlama listesine (`.git/info/exclude`) eklenir. `.gitignore`'a dokunulmaz, `exclude`'da önceden ne varsa kalır. Arkadaşlarınla paylaştığın `CLAUDE.md` depoda zaten varsa ona dokunulmaz, devir bloğu senin kişisel `CLAUDE.local.md` dosyana yazılır. `git status` temiz kalır.
- Kendi projende devir'i depoya koymak istersen: `pano ekle --paylasilan`, sonra dosyaları commit'le. Hiç istemiyorsan: `pano ekle --devirsiz`.
- Zaten kayıtlı bir projede `pano ekle` (yol ya da ad ile) yalnızca eksik devir dosyalarını tamamlar. Panoda eksikleri olan projenin Ne yapmalı? sütununda "devir dosyaları eksik: i ile kur" yazar; `i` onay sorup kurar.
- Proje içindeysen yol vermene gerek yok: `cd` ile gir, `pano ekle` yaz.
- Klasör henüz git deposu değilse `pano ekle` uyarır ve terminalde "Burada git deposu oluşturulsun mu?" diye sorar; `e` dersen `git init -b main` yapar, ardından ekler. Sormadan yapmak için `pano ekle --depo-yap`, yalnızca depo yapmak için `pano depo`. Dosyalara dokunulmaz, commit atılmaz; ilk commit'i lazygit'te yaparsın. Ev klasörü ve sürücü kökü depo yapılmaz. Panoda `a` ile eklerken de aynı soru çıkar.
- Bir klasördeki bütün depoları bulmak için: `pano tara C:\Users\Timucin\Documents` (yalnızca listeler; `--ekle` ile yenilerin hepsini ekler). Panoda `T` aynı işi, seçtiklerini ekleyerek yapar.
- Liste Windows'ta ve WSL'de ortaktır. Birinde eklediğin proje diğerinde de görünür.
- `pano liste` kayıtlı projeleri gösterir. `pano cikar project` projeyi listeden çıkarır, dosyalara dokunmaz. Panoda: `a` ekle (devir kutusu ve altındaki "yalnızca bu bilgisayarda" kutusu işaretli gelir), `x` çıkar.

## 2. Güne başlarken: panoyu aç

```powershell
pano
```

Windows Terminal'in açılır menüsünde (sekme yanındaki ⌄) **pano** ve **pano (WSL)** profilleri de var.

### Renkler ve "Ne yapmalı?"

Her proje ve worktree satırının başında renkli bir nokta, yanında **Ne yapmalı?** sütunu var. En önemli iş başta yazılır; geri kalanların sayısı `+2` gibi görünür.

| Renk | Anlamı | Örnek |
|---|---|---|
| kırmızı | sorun: önce bunu çöz | `2 dosyada çakışma: çöz`, `devir: iki asistan aynı alanda`, klasör yok |
| sarı | iş bekliyor | `15 dosya commit bekliyor`, `2 commit gönderilmedi (push)`, `1 commit çekilmedi (pull)` |
| camgöbeği | bilgi, fırsat | `ana dala girmiş: silinebilir`, `ana dala göre 3 commit önde: birleştirilebilir`, `codex için 3 okunmamış mesaj` |
| yeşil | temiz | yapılacak bir şey yok |

Proje satırında işin hangi worktree'de olduğu da yazar: `claude · upbeat-x: 4 dosya commit bekliyor`, iş Claude'un worktree'sinde demektir.

### Proje tablosu

**F3** ile işlem menüsünü aç. Örneğin terminal yazıp Enter ile seçili çalışma klasöründe terminal açabilirsin. Esc ile vazgeç. **F4** ile Uzak, Worktree, Devir ve Son commit sütunlarını göster veya tekrar gizle. Aynı tuş Devir sekmesinde kart ayrıntılarını ve eski mesajları açar. Sade görünümde bekleyen görevler önce gelir ve son beş mesaj görünür.

| Sütun | Anlamı |
|---|---|
| Dal | ana klasörde açık olan dal |
| Değişen | ana klasörde commit edilmemiş dosya sayısı |
| Uzak | uzak dala göre ↑ gönderilmemiş, ↓ çekilmemiş commit; `eşit`; `uzak yok` (dalın uzakta karşılığı yok) |
| Worktree | çalışma klasörü sayısı (Claude'un açtıkları dahil) |
| Devir | etkin/toplam asistan kartı, `✉3` okunmamış mesaj, kırmızı `ÇAKIŞMA` |
| Son commit | ana klasördeki son commit ve ne zaman |

### Sekmeler

↑/↓ ile proje seç. Alttaki sekmeler seçili projeyi gösterir:

- **1 Worktree'ler**: her çalışma klasörü kısa adıyla (`ana klasör`, `claude · upbeat-x`), dalı, ne yapılması gerektiği, ana dala göre durumu (`girmiş`, `↑2 ↓0`) ve en son ne zaman değiştiği.
- **2 Dallar**: her dal ana dala göre ↑ kaç commit önde, ↓ kaç commit geride ve birleşmiş mi. "evet: silinebilir" ise dal ana dala tamamen girmiştir. Bir dalda `Enter` lazygit'i dallar panelinde açar.
- **3 Değişenler**: seçili worktree'deki dosyalar. Bir dosyaya gelince sağda farkı görünür.
- **4 Devir**: asistan kartları (görev, dal, sıradaki adım, açık karar), çakışma uyarıları ve son mesajların metni. Mesajı henüz okumamış asistan `✉ yeni: codex` diye işaretlenir. Pano mesajları okundu saymaz.
- **5 Geçmiş**: bütün dalların commit grafiği. Renkli şeritler dalları, `●` commit'leri gösterir; dal ve etiket adları rozet olarak yazar (mavi zemin: şu an açık dal, açık mavi: diğer dallar, mor: uzak dal, sarı: etiket). Bir commit'e gelince sağda ayrıntısı ve değişen dosyaları görünür; `Enter` lazygit'i commit'ler panelinde açar.

- **6 Skills** ile asistan talimatlarını bul, düzenle ve projeye kur.

### Gezinme ve bulma

- `Tab`: proje tablosu ile alttaki sekmenin tablosu arasında geçer. `1`–`6`: sekme değiştirir.
- `/`: proje ara (ad ya da yol). `Enter` aramayı bırakıp tabloya döner, `Esc` aramayı temizler.
- `b`: yalnızca iş bekleyen (sarı ya da kırmızı) projeleri göster / hepsini göster.
- `s`: sırala: ada göre → iş bekleyen önce → son commit'e göre.
- Pano 30 saniyede bir kendini yeniler (alt satırda "yenilendi 12:03:44"). Hemen yenilemek için `r`. Aralığı değiştirmek: `pano --yenile 10`, kapatmak: `pano --yenile 0`.

En alttaki satır **hedefi** gösterir (`hedef: project / claude · upbeat-x`): `g`, `o`, `c`, `t`, `e`, `k`, `f` tuşları bu projede ve bu worktree'de çalışır.

## 3. Bir worktree'de çalışmak

1. Projeyi seç, `Tab` ile Worktree'ler tablosuna geç, ↑/↓ ile worktree'yi seç.
2. Ne yapacaksan:

| Tuş | Ne açar |
|---|---|
| `Enter` / `g` | lazygit (commit, dal, birleştirme, stash, çakışma) |
| `G` | pano'nun kendi git ekranı (lazygit'e seçenek; 4. bölümün sonu) |
| `o` | dosya gezgini |
| `c` | VS Code |
| `t` | yeni Windows Terminal sekmesi (pano WSL'deyse WSL sekmesi) |
| `e` | Godot editörü (klasörde `project.godot` varsa) |

3. lazygit'ten `q` ile çıkınca pano kendiliğinden yenilenir.

Proje satırında `Enter` lazygit'i ana klasörde açar.

Godot'u pano kendisi bulur (`%LOCALAPPDATA%\Programs\Godot` altındaki en yeni sürüm). Başka bir sürüm istersen `GODOT` ortam değişkenine exe yolunu yaz.

## 4. lazygit'te sık işler

lazygit'te paneller solda numaralıdır: `1` durum, `2` dosyalar (ve `]` ile worktree'ler), `3` dallar, `4` commit'ler, `5` stash. `?` bulunduğun panelin bütün tuşlarını gösterir, `Esc` geri döner.

| Ne yapmak istiyorsun | lazygit'te |
|---|---|
| Dosyayı commit'e ekle / çıkar | `2` → dosya → `boşluk` (hepsi için `a`) |
| Commit at | `2` → `c` → mesajı yaz → `Enter` |
| Değişiklikleri kenara koy (stash) | `2` → `s` · geri almak: `5` → `g` |
| Dal değiştir | `3` → dal → `boşluk` |
| Yeni dal | `3` → `n` |
| Seçili dalı şu anki dala birleştir | `3` → dal → `M` |
| Gönder / çek | `P` / `p` |
| Birleşmiş dalı sil | `3` → dal → `d` (ya da panoda `k`) |
| Worktree'leri gör, aç, sil | `2` → `]` ile Worktrees sekmesi → `boşluk` ile o worktree'ye geç, `d` sil |
| Geri al | `z` (yinele: `Z`) |

Pano'nun eklediği iki tuş (yalnızca lazygit pano'dan açılınca çalışır):

- `X`: her yerde. Worktree'lerin durumu, devir kartları, okunmamış mesajlar.
- `Y`: dallar panelinde, seçili dalın ana dala göre önde/geride olduğunu ve birleşip birleşmediğini gösterir; worktree sekmesinde worktree özetini gösterir.

### lazygit yerine pano'nun git ekranı

lazygit'e alışmak istemiyorsan ya da kurulu değilse: panoda `G` (ya da terminalde `pano git`). lazygit yoksa `Enter`/`g` da kendiliğinden bu ekranı açar; her zaman bunu istersen `PANO_GIT=pano` ortam değişkenini ayarla (ya da `pano --git pano`). `Esc` ile panoya dönersin.

| Ne yapmak istiyorsun | pano git ekranında |
|---|---|
| Dosyayı commit'e ekle / çıkar | `1` → dosya → `boşluk` (hepsi: `a`, hepsini çıkar: `u`) |
| Commit at | `c` → mesajı yaz → `Enter` |
| Son commit'in mesajını düzelt | `A` (onay ister; push'lanmışsa uyarır) |
| Değişiklikleri kenara koy (stash) | `s` · geri almak: `3` → stash → `g` (listede bırakmak için `boşluk`) |
| Dal değiştir | `2` → dal → `boşluk` |
| Yeni dal | `n` |
| Seçili dalı şu anki dala birleştir | `2` → dal → `m` → `e` |
| Gönder / çek / uzakları oku | `P` / `p` / `f` |
| Birleşmiş dalı sil | `2` → dal → `D` → `e` (birleşmemişse git reddeder) |

Sağdaki önizleme seçili dosyanın farkını gösterir: hazırlanmamış listede çalışma klasörü ile hazırlanan arası, hazırlanan listede commit'e girecek olan. Alt satır son işlemin sonucunu yazar (✓ yeşil, ✗ kırmızı). Üstte bu worktree'nin "Ne yapmalı?" önerileri ve bu dalda çalışan asistanın devir kartı görünür; bir asistanın etkin çalıştığı dalı birleştirirken ya da silerken onay penceresi bunu hatırlatır.

## 5. Claude'un dalını ana dala almak (örnek akış)

1. `pano` → projeyi seç. Worktree'ler sekmesinde Claude'un worktree'si "ana dala göre N commit önde: birleştirilebilir" diyorsa iş hazırdır.
2. `4` Devir: kartında "son test" ve "açık karar" ne diyor, bak. Açık karar varsa önce onu çöz.
3. `5` Geçmiş: Claude'un dalının commit'lerine göz at; bir commit'e gelince sağda neyi değiştirdiği görünür.
4. Proje satırında `Enter`: lazygit ana klasörde açılır. Ana dalda olduğunu `1` panelinde kontrol et.
5. Ana klasörde commit edilmemiş değişiklik varsa önce commit'le ya da `s` ile stash'le.
6. `3` → Claude'un dalı → `M` → birleştirme yöntemini seç.
7. Çakışma çıkarsa 6. bölüme geç. Çıkmazsa `q` ile pano'ya dön; worktree artık "ana dala girmiş: silinebilir" görünür.
8. Toparlamak için panoda `k` (8. bölüm).

## 6. Çakışma çözmek

Pano'da çakışan worktree kırmızı "N dosyada çakışma: çöz" ile görünür; dosyalar Değişenler sekmesinde `UU` koduyla kırmızıdır.

1. O worktree'de lazygit'i aç (`Enter`).
2. `2` → çakışan dosya → `Enter`.
3. `←` `→` çakışmalar arasında gezer, `↑` `↓` hangi tarafın kalacağını seçer, `boşluk` seçili tarafı alır, `b` ikisini birden alır. Elle düzenlemek için `e`.
4. Bütün çakışmalar bitince lazygit birleştirmeyi tamamlamayı sorar; onayla.

pano'nun git ekranında: üstte kırmızı "BİRLEŞTİRME SÜRÜYOR" yazar, çakışan dosyalar listenin başında kırmızıdır. Dosyayı seçip `e` ile VS Code'da aç, `<<<<<<<` ile `>>>>>>>` arasını düzelt, kaydet; sonra `boşluk` ile hazırla (işaretler duruyorsa pano hazırlamaz) ve `c` ile commit'le. Vazgeçmek için `x`.

## Bakım ekranı

Ana menüde **3** ile Bakım ve temizliği aç. Bir araç seçip Enter ile işlem listesine geç. **Salt okuma** rapor verir. **Değiştirir** dosyaları veya ayarları etkileyebilir. **Terminal** yalnızca gösterilen komutla çalışır. Esc ile araçlara, F10 ile ana menüye dön. İşlem sürerken tamamlanmasını bekle.

## Sohbet penceresi

`araclar sohbet` Edge içinde ayrı bir uygulama penceresi açar. İlk açılışta projeyi seç ya da **Klasör ekle** ile güvendiğin bir klasörü ekle. Önceki sohbetler aynı listede durur.

**Enter** gönderir, **Shift+Enter** yeni satır açar. Yanıt sürerken gönder düğmesi **Durdur** olur.

**Asistan değiştirme:** Yazma alanının altındaki asistan adına bas ve başkasını seç. Sonraki mesajı o yanıtlar ve sohbetin görmediği kısmını alır. Önceki asistan onayını bekliyorsa önce onu yanıtla.

| Mod | Ne yapar |
| --- | --- |
| Planla | Dosyaya dokunmaz, plan yazar. Karttaki düğmeyle planı uygulatabilirsin. |
| Sor | Her dosya değişikliği ve komuttan önce sorar. Varsayılan budur. |
| Düzenlemeye izin ver | Dosyaları değiştirir, komutları sorar. |
| Otomatik | Kendi ilerler, riskli adımda sorar. Codex'te kapalıdır. |

**Geri al** yalnız son yanıtın dosya değişikliklerini geri çevirir ve git deposu ister. Dosyalardan biri sonradan değiştiyse ya da commit atıldıysa hiçbirine dokunmaz. `.env`, anahtar dosyaları ve 5 MB'tan büyük dosyalar geri alma için saklanmaz. Git'in yok saydığı dosyalar ve komutların proje dışındaki etkileri geri alınmaz.

**Araçlar** asistanların bu projede gördüğü skill'leri ve MCP sunucularını listeler. "Bilinmiyor", asistanın bu bilgiyi vermediği anlamına gelir.

Aynı klasörde aynı anda tek asistan çalışır. Planla modu bunun dışındadır. Pencereyi kapatırsan süren yanıt bitene kadar komut açık kalır, en çok bir saat bekler. Onay bekleyen iş için `araclar sohbet` ile pencereyi yeniden aç.

Sohbetler `~/.config/araclar/sohbetler.sqlite3` içinde şifrelenmeden saklanır. Çöp kutusu düğmesi bir sohbeti kalıcı olarak siler. Pencere yalnızca bu bilgisayardan ve her açılışta değişen bir anahtarla erişilebilen yerel bir adres kullanır. Edge bulunamazsa başka tarayıcı açılır. `araclar sohbet --adres` pencere açmadan adresi yazar. Bu adresi paylaşma.

## Grafik sohbet (önceki ekran)

`araclar sohbet --eski` ile aç. 1.0'da kaldırılacak. Tkinter gerekir. Pano projelerinden birini seç veya **Klasör ekle** ile güvendiğin bir çalışma klasörü ekle. Klasör eklemek depoya dosya yazmaz. Ana klasör ve farklı worktree'ler ayrı geçmiş tutar.

Asistanı seç. **Varsayılan** seçimi istemciye bırakır. Model kimliğini elle de yazabilirsin. **Kota yenile** ile hesap bilgilerini tekrar al. Parantezdeki yenilenme saatleri yerel saattir. Model kataloğu erişim garantisi vermez. Claude Code için kota ve model listesini kendi istemcisinde kontrol et.

**Ctrl+Enter** gönderir. Enter yeni satır açar. **Durdur** yerel akışı keser, alınmış metni korur. Sağlayıcıda başlamış kullanım ücretlendirilebilir. Tek seferde bir istek çalışır.

Her istek yeni bir istemci oturumu açar. Bağlam için son 12 soru ve yanıt çiftinden en fazla 16.000 karakter kullanılır. Başka bir asistanın mesajları varsa gönderimden önce onay istenir. İptal edersen taslak kalır. Geçmişi paylaşmadan başlamak için **Yeni sohbet** seç. İstemci seçili proje bağlamına erişebilir.

Yalnız bu pencerede başlatılan sohbetler `~/.config/araclar/sohbetler.sqlite3` içinde şifrelenmeden saklanır. Gizli bilgi girme. Mevcut istemcilerin eski sohbetleri içe aktarılmaz. Bu sürüm sohbet odaklıdır. Codex salt okunur, Claude yerleşik araçları kapalı, Antigravity kendi sandbox seçeneğiyle çalışır.

### Bir dosyayı düzenletme

1. **Dosya düzenle** ile projeden tek bir dosya seç. UTF-8 metin olmalı, en çok 64 KB. `.env` ve anahtar dosyaları kabul edilmez.
2. İstediğin değişikliği yazıp gönder. Dosyanın tamamı seçili asistanla paylaşılmadan önce onay istenir.
3. Öneri gelince önceki ve sonraki hali gösterilir. **Dosyaya uygula** demeden hiçbir şey yazılmaz. **Vazgeç** veya Esc dosyayı olduğu gibi bırakır.
4. **Geri al** yalnız son uygulanan düzenlemeyi geri çevirir. Proje değiştirince veya pencereyi kapatınca bu seçenek kaybolur.

Her öneri dosyanın tek bir bölümünü değiştirir. Dosya bu arada başka yerde değiştiyse üzerine yazılmaz. Dosyayı yeniden seçip tekrar iste.

## Canlı yanıt prototipi

Proje klasöründe terminal aç. `araclar baglanti` istemcilerden hesap ve model bilgisi ister, modele mesaj göndermez. Codex kataloğu erişim garantisi vermez. Claude için model ve kota bilgilerini kendi istemcisinden kontrol et.

```powershell
araclar baglanti codex --sohbet
araclar baglanti claude --sohbet
araclar baglanti antigravity --sohbet
```

İstersen `--model MODEL_KIMLIGI` ve `--proje "KLASÖR"` ekle. Mesajı yazıp Enter'a bas. Boş giriş gönderimi iptal eder. Her çağrı yeni bir konuşma başlatır. Ctrl+C yerel akışı durdurur, sağlayıcıda başlamış kullanım yine ücretlendirilebilir.

Yalnızca güvendiğin proje klasörlerinde kullan. İstemcilerin oturum, kota ve ücret ayarları geçerlidir. Proje bağlamı sağlayıcıya iletilebilir. Codex salt okunur, Claude yerleşik araçları kapalı, Antigravity kendi sandbox seçeneğiyle başlar. Uygulama otomatik sağlayıcı değiştirmez.

Mesaj, proje yolu, oturum kimliği ve yanıt parçaları `~/.config/araclar/sohbetler` altında düz metin olarak kaydedilir. Gizli bilgi girme. Kesilen kaydın son durumu “yarım” olur. Uygulama aniden kapanırsa son durum satırı bulunmayabilir.

## Skills

1. `pano` açıp **6 Skills** sekmesine geç. Ad veya kategori ara, asistan ve kaynak filtrelerini birlikte kullan. Kütüphane kaydında Enter düzenleyiciyi açar. Diğer satırlarda Enter dosyanın yolunu ve salt okunur önizlemesini açar. Esc ile listeye dön. Kullanıcı, seçili proje ve eklenti önbelleği ayrı etiketlenir. Önbellekte farklı sürümler veya etkin olmayan eklentiler olabilir.
2. **+ Yeni skill** ile talimatı yapıştır. Örneğin ad olarak `kod-inceleme`, kategori olarak `Kalite`, açıklama olarak “Kod incelemesi istendiğinde kullan” yaz. Tam SKILL.md yapıştırırsan basit tek satırlık name ve description alanları okunur. Ek dosyalar ve diğer üstbilgi alanları aktarılmaz. Asistanları boşlukla seçip kaydet. Kütüphane proje listesi yanındaki `skills.json` dosyasında düz metin tutulur. Gizli anahtar ekleme.
3. **Preset / Kur** ekranında kullanacağın kayıtları seç. İstersen ad verip **Preset kaydet** ile tekrar kullan. **Proje eklerken kur** işaretliyse bu seçim varsayılan olur. Bundan sonraki `pano ekle` ve arayüzde devir kurulumuyla eklenen projeler bu seçimi de alır. `--devirsiz` bunu atlar.
4. Seçili çalışma klasöründe **Önizle → Kur** kullan. Terminalde proje içinden `pano kur` varsayılan preseti, yoksa tüm kütüphaneyi kurar. `pano kur --preset Web` veya `pano kur --skill kod-inceleme --ajan claude` ile sınırla. `--onizle` yazmadan gösterir. Gerekiyorsa asistan oturumunu yeniden aç.

Claude için `.claude/skills`, Codex için `.agents/skills`, yalnız Antigravity için `.agent/skills` kullanılır. Codex ve Antigravity ortak `.agents` klasörünü okuyabilir. Seçim erişim engeli sağlamaz. Kurulum yalnız kütüphanedeki talimatları yazar. Git dışlamaları yereldir. Değiştirdiğin dosyalar korunur. Seçimden çıkarmak daha önce kurulan dosyaları silmez.

## 7. Asistanlarla çalışırken: devir

**Sırayla çalışmak için** Claude'a “İşi Codex'e devret, son testi ve kalan adımı yaz” de. Claude `devret` komutuyla kartını `beklemede` yapar ve Codex'e görevi, son testi ve kalan adımı yazar. Aynı klasörü Codex'te açıp “devral” de. Codex'ten Antigravity'ye geçerken aynı adımları tekrarla. Kaydedilmemiş editör içeriği ve sohbet geçmişi aktarılmaz. Commit edilmemiş dosyalar yalnızca düzenlendikleri çalışma klasöründe bulunur.

**Aynı anda çalışmak için** her asistana ayrı dal, çalışma klasörü ve dosya alanı ver. Örneğin Claude `pano/**`, Codex `devir/**`, Antigravity `bakim/**` üzerinde çalışabilir. Aynı yerel deponun worktree'leri kayıtları paylaşır. Ayrı klonların kayıtları ayrıdır.

**Kota biterse veya oturum durursa** aynı yerel depoyu diğer asistanda açıp **“devral”** de. Eski asistanın mesaj bırakması gerekmez. Birden fazla açık iş varsa “Claude'dan devral” diyebilirsin. Araç eski süreci kapatmaz. Eski oturum yeniden açılırsa iki asistana aynı dosyaları düzenletme.

Yeni asistan son kayıtla diskteki güncel dosyaları karşılaştırır. Sohbette kalmış bilgiler, henüz kaydedilmemiş hedefler ve editör tamponları kurtarılamaz. İlk kart bile oluşmamışsa hedefi kısaca belirtmen gerekebilir.

Asistanlar oturum başında ve iş bittiğinde kendi kartlarını günceller; sen çoğunlukla yalnızca okursun. Panoda `4` Devir sekmesi kartları ve mesajları okundu saymadan gösterir.

```powershell
devir durum                  # bütün kartlar ve çakışma uyarıları
devir durum --ajan codex --isaretleme   # Codex'e bırakılmış mesajlar (okundu saymadan)
devir mesaj --ajan ben --kime claude "master'a birleştirdim, yeni worktree aç"
```

- Proje tablosundaki `✉3`, asistanların bir sonraki oturumunda göreceği mesajlardır.
- **ÇAKIŞMA** görürsen iki asistan aynı dosya alanını üstlenmiş demektir; birini durdur ya da alanları ayır.
- Yeni bir projede devir'i kurmak için: `pano ekle <proje>` ya da panoda `i` (yalnızca bu bilgisayar, git dışı). Depoya koymak için `pano ekle --paylasilan` ya da proje içinde `devir kur`, sonra çıkan dosyaları commit'le.

## 8. Toparlamak: birleşmiş worktree ve dalları silmek

Claude'un işi ana dala girdikten sonra worktree'si ve dalı kalır. Panoda `k`:

1. Ana dala tamamen girmiş worktree'ler ve dallar listelenir. Değişikliği olan, kilitli ya da öteki ortamın (Windows/WSL) açtığı worktree'ler **Atlananlar** altında nedeniyle yazar ve silinemez.
2. `boşluk` ile silineceklerini seç, **Seçilenleri sil…** düğmesine bas.
3. Onay penceresi tam listeyi gösterir; `e` ile onayla, `Esc` ile vazgeç.

Pano güvenli git komutlarını kullanır: değişikliği olan worktree'yi ya da birleşmemiş dalı git de reddeder. Commit'ler ana dalda kalır; yalnızca worktree klasörü ve dal adı gider.

Komut satırında: `pano temizle` yalnızca listeler, `pano temizle --evet` uygun olanların hepsini siler.

Bütün projeleri birden temizlemek için `bakim pano temizle` (numarayla seçersin). `bakim temizle` bunu devir kayıtlarının toparlanması ve Windows temizliğiyle (Downloads, Temp) birlikte, her adımda ayrı onayla yapar. `bakim` menüsü ve kendi aracını ekleme: README'deki "bakim" bölümü.

Uzaktaki değişiklikleri görmek için `f` (fetch): uzak depoları okur, yerel dallara dokunmaz; ardından Uzak sütunundaki ↓ sayıları güncellenir.

## 9. Sorun olursa

| Belirti | Çözüm |
|---|---|
| `pano` ya da `devir` bulunamadı | Yeni bir terminal aç. Hâlâ yoksa: `python kur.py durum` (araclar klasöründe) |
| "lazygit bulunamadı" | README'deki lazygit bölümüne bak; o zamana kadar pano'nun git ekranı açılır (`G`) |
| git ekranında push/pull "ayrışmış" ya da "zorla push yok" | Uzakta senin olmayan commit'ler var ve dallar ayrışmış. pano bunları kendiliğinden birleştirmez: lazygit'te `p` ile ya da terminalde `git pull --no-rebase` ile birleştir, çakışma çıkarsa 6. bölüm |
| "Godot bulunamadı" | `GODOT` ortam değişkenine Godot exe'sinin yolunu yaz |
| WSL'de proje "bu ortamdan erişilemez" | Proje bir Linux yolunda (`/home/...`); Windows'tan açılamaz, yalnızca WSL'de görünür |
| Worktree'de "klasör yok (budanabilir)" | Klasör silinmiş; lazygit'te `2` → `]` → worktree'yi seç → `d` |
| Temizlikte "Windows git'i açmış" | O worktree'yi Windows terminalindeki panodan temizle (WSL'nin git'i Windows yollarını çözemez) |
| fetch "başarısız" | Uzak depo parola istiyor olabilir; bir kez lazygit'te `p` ile çek ya da kimlik bilgisini kaydet |
| Liste bozuldu | `pano ayar` dosyanın yerini söyler; JSON'u düzelt ya da sil ve projeleri yeniden ekle |
| Araçları güncellemek | araclar klasöründe `git pull` (varsa), sonra `python kur.py yukle` (WSL'de `python3`) |
