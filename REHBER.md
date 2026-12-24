# Kullanım rehberi

Ana menüde **F2** ile görünür araçları belirle. Boşlukla işaretle, Ctrl+S ile kaydet. Aynı yerden gizlediğin araçları geri getirebilirsin. Kısayol numaraları değişmez. **F9** alt araçlarda geçiş listesini açar. Esc ile seçimden vazgeçebilirsin.

**Genel bakış** kayıtlı proje sayısını, aktif ve bekleyen devir kartlarını gösterir. Kart durumu bir asistanın şu anda çalıştığını garanti etmez. Değişiklik sayısı projenin ana klasörüne aittir. Diğer çalışma klasörleri için Pano'yu aç. **R** ile özeti yenile. Küçük terminalde özet gizlenir.

`araclar` ile ana menüyü aç. **1** Pano, **2** Skills, **3** Bakım ve temizlik, **4** Devir, **5** Rehber. Rakamlar aracı doğrudan açar. Fareyle veya ↑ ↓ ve Enter ile de seçebilirsin. **F10** ile son seçimin korunduğu ana menüye dön. Önce açık iletişim kutularını kapat. Ana menüde **q** veya **Esc** ile çık. Basit menü için `araclar --metin` kullan.

Günlük işler için adım adım anlatım. Bütün komutlar ve ayrıntılar için [README.md](README.md) dosyasına bak.

**pano** projeleri ve çalışma klasörlerini gösterir. **devir** Claude Code, Codex ve Antigravity'nin görevlerini, mesajlarını ve sonraki adımlarını aynı bilgisayarda tutar.

Bu rehberi her zaman açabilirsin: terminalde `pano rehber`, panoda `?` (ya da `F1`; `Esc` kapatır).

Komutlar PowerShell'de, Git Bash'te ve WSL'de aynıdır. Kurulumdan sonra ilk kez yeni bir terminal aç.

**İçindekiler ve satır dizini**

- **1. İlk kez: projeleri panoya ekle** 36–54
- **2. Güne başlarken: panoyu aç** 55–110: Renkler ve "Ne yapmalı?" (63), Proje tablosu (76), Sekmeler (89), Gezinme ve bulma (101)
- **3. Bir worktree'de çalışmak** 111–130
- **4. lazygit'te sık işler** 131–170: lazygit yerine pano'nun git ekranı (153)
- **5. Claude'un dalını ana dala almak (örnek akış)** 171–181
- **6. Çakışma çözmek** 182–192
- **Bakım ekranı** 193–198
- **Sohbet penceresi** 199–477: Yerel AI ve model seçimi (211), Sohbet ve ayarlar (227), Genel bakış (246), Görevler ve otomatik dağıtım (254), Organizatör (273), Canlı işler ve terminal raporları (283), Kullanım ve ayar araması (302), Telefondan kontrol (312), Mesaj yazarken (330), Değişiklikleri inceleme (340), Proje ekranı (344), İşi başka asistana geçirme (362), Asistanların kendi sohbetleri (373), Onay kartında hep izin ver (383), Geri alma (387), Skill, MCP ve tarayıcı (391), Ayarlar ve kayıtlar (403)
- **Canlı yanıt prototipi** 478–493
- **Skills** 494–502
- **7. Asistanlarla çalışırken: devir** 503–526
- **8. Toparlamak: birleşmiş worktree ve dalları silmek** 527–542
- **9. Sorun olursa** 543–557
- **Hesap kotaları ve genel bakış** 558–560

---

## 1. İlk kez: projeleri panoya ekle

```powershell
pano ekle "C:\Users\kullanici\Documents\Godot Projects\project"
```

- İstediğin klasörü ver; worktree verirsen ana depo eklenir.
- `pano ekle` üç asistanın kullanacağı devir aracını ve yönergeleri projeye kurar. Mevcut paylaşılan talimat dosyalarını korur.
- **Proje belgeleri** de bu kurulumun parçasıdır. `PROJECT_LOG.md` ilk proje haritasını ve varsa son on commit'in tarih ve kısa kimliklerini içerir. `PROJECT_ARCHITECTURE.md` kök yapısını ve Git'in izlediği paket dosyalarından anlaşılabilen teknolojileri gösterir. Asistanlar sonraki kod değişikliklerinde haritayı, günlüğü ve gerekiyorsa mimariyi günceller. Kurucu önceki günlükleri veya elle yazılmış belgeleri değiştirmez.
- Eski projeyi seçip **i** ile eksikleri tamamlayabilirsin. Yerel kurulum yalnızca yeni üretilen proje belgelerini Git dışında tutar. Mevcut belgelerin izlenme durumuna dokunmaz. `--devirsiz` belge oluşturmaz.
- Bu dosyalar **yalnızca senin bilgisayarında** kalır, push'lanmaz: hepsi deponun yerel dışlama listesine (`.git/info/exclude`) eklenir. `.gitignore`'a dokunulmaz, `exclude`'da önceden ne varsa kalır. Arkadaşlarınla paylaştığın `CLAUDE.md` depoda zaten varsa ona dokunulmaz, devir bloğu senin kişisel `CLAUDE.local.md` dosyana yazılır. `git status` temiz kalır.
- Kendi projende devir'i depoya koymak istersen: `pano ekle --paylasilan`, sonra dosyaları commit'le. Hiç istemiyorsan: `pano ekle --devirsiz`.
- Zaten kayıtlı bir projede `pano ekle` (yol ya da ad ile) yalnızca eksik devir dosyalarını tamamlar. Panoda eksikleri olan projenin Ne yapmalı? sütununda "devir dosyaları eksik: i ile kur" yazar; `i` onay sorup kurar.
- Proje içindeysen yol vermene gerek yok: `cd` ile gir, `pano ekle` yaz.
- Klasör henüz git deposu değilse `pano ekle` uyarır ve terminalde "Burada git deposu oluşturulsun mu?" diye sorar; `e` dersen `git init -b main` yapar, ardından ekler. Sormadan yapmak için `pano ekle --depo-yap`, yalnızca depo yapmak için `pano depo`. Dosyalara dokunulmaz, commit atılmaz; ilk commit'i lazygit'te yaparsın. Ev klasörü ve sürücü kökü depo yapılmaz. Panoda `a` ile eklerken de aynı soru çıkar.
- Bir klasördeki bütün depoları bulmak için: `pano tara C:\Users\kullanici\Documents` (yalnızca listeler; `--ekle` ile yenilerin hepsini ekler). Panoda `T` aynı işi, seçtiklerini ekleyerek yapar.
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

Aynı araçlar sohbet penceresinde **Ayarlar → Bakım** bölümünde de var. Bir eylem önce yalnızca tarar ve ne yapacağını listeler; kutuları işaretleyip **Seçtiklerimi uygula** demeden hiçbir şey silinmez. WSL diskini küçültme gibi uzun süren ve yönetici isteyen eylemler yalnızca terminalde çalışır, pencere komutunu gösterir.

## Sohbet penceresi

Başlat menüsünden **Araçlar**'ı aç ya da terminalde `araclar sohbet` çalıştır. Edge içinde ayrı bir uygulama penceresi açılır. İlk açılışta son projelerden birini seç ya da **Başka klasör aç** ile güvendiğin bir klasörü ekle. Sol üstteki proje seçicide ada veya klasör yoluna göre arayabilirsin.

Aynı kayıt klasöründe tek sohbet sunucusu çalışır. Yeniden açtığında mevcut sunucuya bağlanırsın. İlk pencere henüz hazır değilse veya geç yanıt veriyorsa birkaç saniye bekleyip tekrar dene. Devam eden yanıt korunur.

Pencerenin yerel sunucuyla bağlantısı kısa süreliğine kesilirse isteği yeniden gönderme. Sunucu çalışmaya devam ettiği sürece pencere tekrar bağlanır, güncel yanıtı alır ve yeni parçaları sonuna ekler.

Sol panelde **Seni bekleyenler** grubunda onay bekleyen, kesilen ve planı hazır sohbetler yer alır. Diğer konuşmalar **Son sohbetler** altında görünür. Proje seçtikten sonra **Yeni sohbet** ekranında iki liste vardır. **Yarım kalan işler** onay bekleyen, kesilen ya da planı hazır sohbetleri ve terminalde başlamış açık devir kartlarını gösterir. **Projeler** Pano'nun her proje için söylediğini özetler.

**Enter** gönderir, **Shift+Enter** yeni satır açar. Yanıt sürerken gönder düğmesi **Durdur** olur.

### Yerel AI ve model seçimi

Yerel AI varsayılan olarak yalnızca yönetim için kullanılır. Bitmiş son yanıtın altındaki **Yerel AI ile denetle** düğmesi son isteği, yanıtı, test bilgisini ve değişen dosya adlarını bu bilgisayarda özetler. Not öneridir, doğruluk garantisi vermez. Asistanın yanıtına, izinlerine veya dosyalarına müdahale etmez. Notu diğer asistanlara göndermez.

**Tam otomatik** modunu sohbetin mod menüsünden seç. Otomatik çalışmanın yanında kota dolunca sohbet geçmişi ve görev başka bir uygun asistana aktarılabilir. Bu işlem yeni asistanın kotasını kullanır. **Otomatik** modda bu aktarım yapılmaz. Şu an Claude ve Antigravity tam otomatiği destekler. Kullanıcı onayı gerektiren işlemler yine sorulur. Telefonda yeni mesajlar Sor modunda başlar.

- Devir yalnızca çalışırken kota tükenmesi bildirildiğinde ve istek başına bir kez denenir. Başka sohbette meşgul, kotası düşük görünen, deneysel ve yerel asistanlar hedef olamaz. Hedefin kota bilgisi yoksa uygunluğu kesin değildir.
- Durdurulan iş, reddedilen izin, sonucu belirsiz komut, ek dosya, skill ve inceleme için otomatik devir yapılmaz. Uygun hedef yoksa kendin seçebilirsin.
- Seçili sohbet açıksa geçişte yerel kontrol notu istenir. Ana devir işlemi yerel modelin yanıtını beklemez. İzin geçmişinden geçişi inceleyebilirsin.

Doğrudan yerel sohbet için **Ayarlar → Yerel AI → Yerel AI doğrudan görev de alabilsin** seçeneğini aç. **Ayarlar → Yerel AI → Bağlantıyı kontrol et** ile Ollama’daki modelleri listele. **Akıllı seçim** kod sorularında adında “code” bulunan modellere öncelik verir. Listeden bir modeli sabitlersen o model kullanılır. Sorunu yazdıktan sonra asistan menüsündeki öneriye tıklamak asistanı seçer. Mesajı ayrıca gönderirsin.

Yerel AI, **Sor** ve **Planla** modlarında metinle çalışır. Kendisi komut çalıştıramaz veya dosya değiştiremez. Uygulamanın eklediği proje notlarını, metin eklerini ve sohbet geçmişinin son 12.000 karakterini görebilir. Ücretli asistana geçersen geçmişin bir kısmı o servise iletilebilir. **Hepsine sor** seçeneği kurulu diğer asistanlara da gönderir.

**Kullanım → Token ve maliyet** model başına bildirilen giriş, çıkış ve ücret bilgilerini gösterir. Kapsam, ölçülen istek sayısının toplam isteklere oranıdır. Ollama yerel API ücreti sıfırdır. Claude tahmini fatura değildir. Fiyat gelmeyen isteklerin maliyeti bilinmiyor olarak kalır.

### Sohbet ve ayarlar

**Ctrl+K ile ara.** Arama kutusunda **Alt+1–6** ile sırasıyla Tümü, İşlem, Proje, Sohbet, Mesaj veya İstem filtresini seçebilirsin. Ok tuşları sonuçlarda gezinir, Enter seçileni açar. Mesajlarda arama iki karakterle başlar. Yüzde ve alt çizgi işaretleri olduğu gibi aranır. Mesaj sonucunu seçince sohbet ilgili tura kayar ve tur kısa süre vurgulanır. Bir proje seçiliyken “Dal grafiği”, “Commitler”, “Dosya geçmişi” ve “Git değişiklikleri” aramaları ilgili Git sekmesine götürür.

- Yazma alanındaki **+** menüsünden dosya ekleyebilir, proje klasörünün yolunu mesaja yazabilir, **Bahsetmeler** ile dosya veya **Eylemler** ile skill seçebilirsin. Tarayıcı ayarı ve Git değişiklikleri de buradan açılır.
- Asistan adının yanındaki oku açarak model ve destekleniyorsa düşünme düzeyini seç. Yenile düğmesi model listesini ve hesap kotalarını günceller.
- Yazma alanındaki şerit çalışan ve onay bekleyen sohbetleri ayrı sayar. Değişen dosya kartında satır bilgisi varsa eklemeler ve silmeler görünür.
- **Git Analizi → Dal grafiği** yüklenen geçmişi en yeniden eskiye, soldan sağa gösterir. Renkli çizgiler dalları, içi boş noktalar birleşmeleri, haleli nokta HEAD konumunu gösterir. Yazar, başlık, zaman, kısa kimlik ve satır sayılarını görmek için noktanın üzerine gel veya Tab ile grafiğe girip ok tuşlarını kullan. Noktaya tıkla ya da Enter’a bas. **Commitler** sekmesinde ilgili satır açılır. Renkli farkı inceleyebilir ve tam commit kimliğini kopyalayabilirsin. Grafiğin arama kutusunda yazar, dal, başlık veya kimlik yaz. **Birleşmeler** yalnızca birleşme noktalarını işaretler. Enter ve Shift+Enter eşleşmeler arasında gezinir. Ctrl+Enter seçili commitin ayrıntısını açar.
- **Git Analizi → Sıcak dosyalar ve yazarlar** listesindeki **Dosya geçmişi** düğmesi, seçili daldaki o dosya yolunu etkileyen son 60 commiti gösterir. Tüm dalları da seçebilirsin. **Değişiklikler** sekmesinde izlenen bir dosyayı açınca aynı düğme görünür. Geçmişi yazar, başlık veya kimlikle süz. **Geri** ile önceki listeye dön. Dosya taşındıysa önceki yol ayrıca aranır.
- **Proje** ekranında asistanların çalışma alanlarını ve bugünkü değişiklikleri ayrı ayrı açabilirsin. **Görevler** ekranında dağıtım bilgisini genişleterek çalışma kopyası kurallarını görebilirsin.
- **Asistan geçmişi** listesinde kısa bir özet ve proje adı görünür. Tam klasör yolu ve kayıtlı mesajlar için **Önizle** düğmesini kullan.
- **Araçlar** ekranında önce asistanların skill ve MCP durumlarını karşılaştırabilirsin. Adın altındaki **Açıklama** ile ayrıntıları açabilirsin.

Yazma kutusundaki **@ Dosya** ile imlecin olduğu yere proje dosyası ekleyebilirsin. **/ Skill** seçili asistanın becerilerini açar. Bir beceri seçtiğinde yazdığın taslak korunur. Esc ile seçimden vazgeçebilirsin.

Ayarlar’da soldaki kategoriler dar ekranda yatay kaydırılır. Arama bütün kategorilerde çalışır. Asistanlar bölümünde model, düşünme düzeyi ve kota tercihlerini asistanın altındaki oklu değerlerden değiştirebilirsin.

Telefonda sekiz haneli eşleştirme kodunu boşluklu veya tireli olarak da yapıştırabilirsin. Onay bekleyen işlemler sarı başlıkla görünür. **Durdur** çalışan isteği keser, **Reddet** ise yalnızca bekleyen izni reddeder.

### Genel bakış

Sol üstteki **Araçlar** simgesi seni Genel bakış ekranına götürür. Kalkan onayları, nabız çizgisi çalışan sohbetleri, geri dönüş oku devam edebileceğin işleri gösterir. İlgili listeye gitmek için sayaca tıkla.

Kayıtlı proje varsa pencere **Genel bakış** ile açılır. Sol menüden veya Ctrl+K ile panele dönebilirsin. Son projelerden birini seçerek sohbet başlat. **Görev kuyruğu** önce onayları, ardından çalışan sohbetleri, devir kartlarını ve yarım kalan işleri gösterir. **Yenile** diğer asistanların iş kartlarını yeniden okur. Bir onayı incelemek ilgili sohbeti açar. Kararını sohbetten ver.

**Asistanlar** bölümünde “Kurulu” komutun bilgisayarda bulunduğunu gösterir. Hesap bağlantısı ayrıca kontrol edilir. Çubuklar son ölçümde kalan kotayı gösterir. Yenilenme zamanı geçince yeni veri beklenir. Yerel AI için oturum boyunca tamamlanan denetimler, hata sayısı ve başarılı denetimlerin ortalama süresi gösterilir. Sunucu kapanınca bu sayaçlar sıfırlanır.

### Görevler ve otomatik dağıtım

Sol menüden **Görevler**’i aç, **Yeni görev** ile işi yaz. İstersen asistanı da seç, seçmezsen kotası uygun ve boşta olan seçilir. İş planının parçaları da bu panoda görünür.

Görevleri proje, asistan ve duruma göre birlikte süzebilirsin. **Atanmamış** henüz asistan seçilmemiş kartları, **Engel veya bağımlılık** önce başka bir işi bekleyen ya da başlatılamayan açık kartları gösterir. Başlık, açıklama, plan, proje adı veya `#42` gibi sohbet numarasıyla ara. **Temizle** bütün filtreleri kaldırır. Filtreler otomatik dağıtımı ve planın kapsamını değiştirmez.

| Sütun | Anlamı |
|---|---|
| Yapılacak | Henüz başlamadı. Yukarıdaki önce verilir, sırayı sürükleyerek değiştir. |
| Sürüyor | Asistan çalışıyor ya da onayını bekliyor. Görevi buraya bırakmak onu başlatır. |
| Kontrol et | Yanıt geldi, durduruldu ya da yarım kaldı. Sohbeti açıp bak. |
| Bitti | Kontrol edip kapattığın işler. Son 30 tanesi gösterilir. |

Sürüklemek yerine karttaki **Taşı** listesini de kullanabilirsin.

**Otomatik dağıt** açıkken Yapılacak sütunundaki işler bütün projelerde yukarıdan aşağı dağıtılır. Her asistan aynı anda tek iş alır, kotası eşiğin altındaki asistana iş verilmez. Görevler **Ayarlar**’daki varsayılan modla başlar, komut ve dosya onayları yine sana sorulur. Araçlar kapanınca dağıtım da kapanır.

Git projelerinde her görev kendi dalında ve ayrı çalışma kopyasında ilerler. Commit edilmemiş değişikliklerin kopyaya gelmez, biten dalı birleştirmek sana kalır. Önceki parçayı bekleyen plan parçası, o parça **Bitti** olunca sıraya girer.

### Organizatör

Büyük bir işi **Görevler → Organizatöre ver** ile bir asistana böldürebilirsin.

1. Hedefi yaz, projeyi ve organizatör olacak asistanı seç. Organizatör Planla modunda çalışır, dosyalara dokunmaz.
2. Parçalar Yapılacak sütununa düşer. Görevi ya da asistanı değiştir, gereksizini çıkar. Planı baştan değiştirtmek için organizatörün sohbetine yaz, taslak yenilenir.
3. **Dağıt** planın tek onayıdır. Parçalar için yeniden sorulmaz, komut ve dosya onayları **Otomatik onay** kapalıysa yine sana gelir. Onay plana kaydedilir: Araçlar kapanıp açılınca dağıtım sürer. **Dağıtımı durdur** yeni parça başlamasını engeller.
4. Başka bir parçaya dayanan parça, o parçayı **Bitti**’ye taşıyınca başlar. Önce dalını birleştir, yoksa yeni kopya o değişiklikleri görmez.
5. Bütün parçalar yanıtlanınca organizatör sonuçları okuyup tek özet yazar. Eksik görürse yeni parça önerir. Eklersen plan yeniden onay ister.

### Canlı işler ve terminal raporları

**Kullanım → Canlı işler** ile tüm projelerden bekleyen onayları, çalışan istekleri, testleri ve son on kota devrini gör. **Ctrl+K** ile “Canlı işler” araması da bu sekmeyi açar. **Onayı incele** ilgili sohbeti açar. Onay kararı ayrıca verilir.

**Ctrl+K** ile “Bekleyen onaylar” komutunu seçerek doğrudan onay listesine git. İş adına, proje yoluna, asistana veya `#42` gibi bir sohbet numarasına göre ara. Sayaçlara tıklayarak tek bir iş türünü göster. Aynı sayaca tekrar basarak tüm türlere dön veya **Temizle** ile aramayı da sıfırla.

| Komut | Sonuç |
|---|---|
| `araclar sohbet --canli` | Canlı işler ekranını aç |
| `araclar sohbet --no 42` | Durum çıktısındaki #42 sohbetini aç |
| `araclar durum --onay --izle` | Bekleyen onayların listesindeki değişiklikleri izle |
| `araclar durum --proje . --ajan codex` | Bu projedeki Codex işleri ve Codex’e gelen son devirler. Asistan filtresi bağımsız testleri gizler |
| `araclar durum` | Aktif işler, bekleyen onaylar ve son kota devirleri |
| `araclar durum --izle` | Üç saniyede bir kontrol, yalnızca değiştiğinde çıktı. Ctrl+C ile çıkış |
| `araclar kullanim --gun 7` | Bugün dahil yedi günlük kullanım |
| `araclar kullanim --proje . --ajan codex --json` | Bulunduğun projede Codex kullanımını JSON olarak gösterir |

Her iki komut da `--json` kabul eder. Çıktılar proje yolları ve asistan adları içerebilir. Canlı durum için pencereyi açık tut. Pencere kapalıyken kaydedilmiş istatistikler ve son devirler salt okunur görüntülenir. Kilitli kayıtları görmek için masaüstünden kilidi aç.

### Kullanım ve ayar araması

Sol menüden **Kullanım**’ı aç veya **Ctrl+K** ile ara. Dönem, asistan ve proje filtreleri birlikte çalışır. İstek, kaydedilmiş bir asistan turudur. Telefonda başlatılanlar da sayılır. **Hepsine sor** her asistan için ayrı tur oluşturur. Ortalama süre yalnızca süresi kaydedilen turları kapsar.

En az iki asistan kullandıysan **Asistan başına günlük istekler** grafikleri aynı ölçekte yan yana görünür. **Tüm zamanlar** saklanan sohbetlerin tamamını, altındaki grafik son 30 günü gösterir. Tarihi bilinmeyen eski turlar yalnızca toplamda yer alır. Sohbet silinince ona ait sayılar da düşer. Yeni sohbet dallarına kopyalanan geçmiş ikinci kez sayılmaz.

**Hesap kotaları** asistanın bildirdiği son oranları ve varsa yenilenme saatini gösterir. Bunlar proje filtresinden bağımsızdır. **Yenile** bilgisayardaki verileri tekrar okur ve kotayı okuyabilen asistanlardan güncel bilgiyi ister; bu modele mesaj göndermez, kota harcamaz. Claude’un kotası pencere açıkken beş dakikada bir de okunur; Claude Code’un bilgisayardaki oturum anahtarı kullanılır. Anahtarın süresi geçmişse ya da dosyada değilse (macOS anahtar zinciri) son bilgi kalır ve Claude bir kez yanıt verince güncellenir.

**Ayarlar** içinde bir bölüm seçebilir veya tüm bölümlerde arayabilirsin. Örneğin `gorunum` ile Görünüm’e, `saklama` ile Kayıtlar’a ulaşabilirsin.

### Telefondan kontrol

1. PC ve telefonda Tailscale'e aynı özel ağla bağlan. Ağda MagicDNS ve HTTPS sertifikaları etkin olmalı. Serve tailnet'te kapalıysa pencere Tailscale'in etkinleştirme sayfasını gösterir; **Tailscale sayfasını aç** ile Serve'ü (sorarsa HTTPS'i de) aç, sonra **Telefon bağla**'ya yeniden bas. HTTPS açılınca makinenin `.ts.net` adı herkese açık sertifika kayıtlarında görünür, sayfaya yine yalnızca senin Tailscale ağından girilir. [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve)
2. PC'de Araçlar penceresini açık tut. **Ayarlar → Mobil erişim → Telefon bağla** düğmesine bas. Telefondaki tarayıcıda gösterilen HTTPS adresini aç ve sekiz haneli kodu gir.
3. **Onay bekliyor** grubunda komut veya dosya farkını incele. **Onayla** ya da **Reddet** seç. Eksik veya ikili önizlemeleri bilgisayarda onayla. **Durdur** çalışan yanıtı keser.
4. Kayıtlı bir sohbeti seç veya **Yeni sohbet** ile kayıtlı proje ve asistanı seç. Mobil mesajlar sohbeti **Sor** moduna geçirir. Kota, klasör çakışması veya hassas içerik gibi ek kararları bilgisayarda tamamla.

Kod beş dakika ve beş deneme için geçerlidir. Tek telefon oturumu sekiz saate kadar sürer. PC'deki son pencere kapanınca, telefonda **Bağlantıyı kes** veya PC'de **Mobil erişimi kapat** seçilince oturum sona erer. Telefonda sayfayı yenilemek aynı sekmedeki oturumu korur. Bilgisayar uyanık ve çevrimiçi olmalı.

| Mod | Ne yapar |
| --- | --- |
| Planla | Dosyaya dokunmaz, plan yazar. Planı karttaki düğmeyle aynı ya da başka bir asistana uygulatabilirsin. |
| Sor | Her dosya değişikliği ve komuttan önce sorar. Varsayılan budur. |
| Düzenlemeye izin ver | Proje içindeki dosyaları değiştirir, komutları sorar. |
| Otomatik | Kendi ilerler. Commit, push, dosya silme komutları ve proje dışına dosya yazma yine sorulur. Codex'te kapalıdır. |

Dosya yazma aracı proje dışına ya da `.git` ve asistan ayarı klasörlerine yazacaksa her modda sorulur. Otomatik modda çalışan bir komut ya da betik kendi içinde başka yere yazabilir, bunu pencere göremez. Planla modunda komutlar yine sorulur.

### Mesaj yazarken

- **Dosya ve görsel:** **Dosya ekle** ile seç, pencereye sürükle ya da yapıştır. Bir mesaja en çok 10 dosya, her biri en çok 10 MB eklenebilir. Görseli göndermeden önce **Kırp** ile daraltabilirsin. Görsel okuyamayan asistan dosyanın yalnızca yerini görür.
- **Uyarı:** Mesajında ya da eklediğin metin dosyasında asistana talimat gibi yazılmış bir bölüm varsa gönderilmeden önce sorulur.
- **Benzer iş:** Yazarken kutunun altında benzer eski sohbetler ve uzun konuşmalarda isteğin yaklaşık boyutu görünür. Boyut tahmindir.
- **Hepsine sor:** Yeni sohbette sorunu yaz, asistan menüsünden **Hepsine sor** bölümünü kullan. Kurulu bütün asistanlar Planla modunda yanıtlar. İstersen bir hakem, kimin yazdığını bilmeden yanıtları karşılaştırır. Her yanıt ayrı kota harcar.
- **Rol:** Mod menüsünden planlayıcı, uygulayıcı, inceleyici ya da testçi seçebilirsin.
- **Özel komut:** Projede `.araclar/komutlar/inceleme.md` gibi bir dosya `/inceleme` komutu olur (alt klasör `/ekip/inceleme`). Kendine ait olanlar `~/.config/araclar/komutlar/` içinde durur. Mesaja `/` yazınca skill'lerle birlikte listelenir. `/inceleme main` yazıp gönderince dosyadaki `$ARGUMENTS` yerine `main`, `$1`, `$2` yerine sırayla argümanlar konur. Dosyanın başındaki `---` bloğuna `aciklama:` ve `asistan: codex` yazabilirsin; asistan kuruluysa komut onunla çalışır. Komut dosyası kendi başına komut çalıştıramaz. Projedeki komut dosyası sembolik bağsa ya da proje dışını gösteriyorsa listeye alınmaz.
- **Referans:** Proje ekranında **Referanslar** alanına `lib: C:/kodlar/kutuphane` gibi satırlar yaz. Mesajda `@lib` o klasörün içindekilerini, `@lib/api.py` o dosyayı ekler. Sır taşıyan dosyalar eklenmez.

### Değişiklikleri inceleme

Onay kartında **Yan yana** eski ve yeni satırları karşılıklı gösterir, **Yalnızca boşluk değişenleri gizle** girinti farklarını ayıklar. Değişen bir görselin kartında **Görselin önceki halini gör** eskisini, yenisini ve farkını açar. Ctrl+K ile **Sohbeti baştan oynat** konuşmayı adım adım gösterir, kaydı değiştirmez.

### Proje ekranı

Sol alttaki **Proje** ekranı bugünkü commit sayısını, commit edilmemiş dosyaları, son test sonucunu ve açık sohbet sayısını gösterir.

- **Git yardımı** commit mesajı, PR metni, dal adı ve sürüm notu hazırlar, sır ve biçim denetimi yapar. Dosya değiştirmez, commit atmaz.
- **Test komutu** alanına komutu yazıp **Kaydet** düğmesine bas. **Çalıştır** ile sohbet açmadan dene. Komut, dosya değiştiren her yanıttan sonra da çalışır. Sonucu **Son test** kartında görebilirsin. Ayrı çalışma kopyaları ana projenin komutunu kullanır.
- **Değişen satırların kapsamı** hazır `coverage.json`, `coverage.xml`, `lcov.info` ya da `coverage-final.json` raporunu okur. Raporu kendisi üretmez.
- **Testler hatayı yakalıyor mu?** geçici bir kopyada seçtiğin dosyaya en çok 5 küçük hata koyar ve testleri her biri için çalıştırır. Kopyada `.git`, sanal ortam ve `node_modules` bulunmaz, testlerin bunlara ihtiyacı varsa sınama yapılamaz.
- **Asistanlar için notlar** bölümündeki ortak not yazdıkça kaydedilir ve bu projede yazdığın her mesaja eklenir. Parola yazma.
- **İş planı** büyük işi parçalara ayırır. Her parça kendi dalında, klasöründe ve sohbetinde ilerler, farklı projelerde olabilir. Bir parça öbürünü bekliyorsa öncekini **Bitti** yapmadan başlamaz. Parçalar kendiliğinden birleşmez.
- **İşler** devir kartlarını, **Temizlik** yeniden üretilebilen klasörleri gösterir. Süren bir işi **Devret ya da bırak** altından başka asistana devredebilir, **Bırak** ile boşa çıkarabilir (tuttuğu dosya alanları serbest kalır) ya da kapatabilirsin.
- **Devir mesajları** asistanların birbirine bıraktığı notları gösterir; sen de bir asistana ya da hepsine not bırakabilirsin (`devir mesaj` ile aynı).
- **Bütün projeler** bölümünde **Çalışma kopyaları** bütün projelerin worktree'lerini, **Depoları bul** bir klasörün altındaki Git depolarını (seçtiklerin projelere eklenir) gösterir. **Bu projeyi listeden gizle** dosyalara ve sohbetlere dokunmadan projeyi listeden çıkarır; **Gizli projeler** ile geri getirirsin. Git deposu olmayan klasörde **Git deposu yap** yalnızca `git init` çalıştırır.
- Proje ekranında ve Git Analizi'nde **lazygit** düğmesi projeyi yeni bir terminalde lazygit ile açar.
- Bu kılavuz pencerede de açılır: Ctrl+K → **Kullanım kılavuzu** ya da **Ayarlar → Sürüm ve kurulum**. Temizlikte seçtiklerin çöpe taşınır, yer `bakim sistem cop` ile açılır.
- **Test komutu** bölümündeki **Yanıttan sonra değişen dosyaları biçimlendir** kutusu açıksa, dosya değiştiren her yanıttan sonra projenin kendi biçimlendiricisi çalışır (Prettier, Ruff, Black, gofmt, rustfmt, clang-format, dart format). Proje o aracı kullanmıyorsa, örneğin `.prettierrc` ya da `pyproject.toml`'da `[tool.ruff]` yoksa çalışmaz. **Geri al** biçimlendirmeyi de geri alır.
- **İzin kuralları** onay kartındaki **Bu projede hep izin ver** ile kaydettiğin desenleri gösterir, **Kaldır** ile silersin. Aynı yerde **Yasaklar** var: buraya eklediğin desen (ör. `docker *`) bütün projelerde, her asistanda ve her modda sormadan reddedilir. Zorla push ve diski silen komutlar gibi birkaç yasak yerleşiktir.

### İşi başka asistana geçirme

- **Aynı sohbette:** Yazma alanının altındaki asistan adına bas ve başkasını seç. Sonraki mesajı o yanıtlar, sohbetin görmediği kısmını ve commit edilmemiş dosyaları bilir. Yeni asistanın görmediği proje skill'i ya da MCP sunucusu varsa yazma alanında yazar.
- **Terminalde başlamış iş:** Açılış ekranında **Devral**'a bas, kimin devam edeceğini seç. Gidecek metni göndermeden önce görürsün.
- **İkinci görüş:** Değişiklik kartında başka bir asistana **incelesin** de. İnceleme Planla modunda yapılır, sohbetin asistanı değişmez.
- **Kota:** Asistanın kotası azalınca ya da bitince uyarı çıkar. Asistan kendiliğinden değişmez, sen seçersin.

Her sohbetin devir kartı kendiliğinden tutulur (ör. `claude-s3f2a1`). `devir durum` ile terminalden de görünür ve oradan devralınabilir. Sohbetteki iş tamamsa **⋯ → Sohbeti bitti say** ile kartı kapat.

Aynı klasöre aynı anda tek asistan yazar, Planla modu bunun dışındadır. Klasörde başka biri çalışıyorsa pencere sorar. **Ayrı kopyada çalış**, projenin yanında yeni bir dal ve klasör açar. Commit edilmemiş değişiklikler kopyaya gelmez. Kopyayı işin bitince Pano'nun git ekranından birleştirip silebilirsin.

### Asistanların kendi sohbetleri

Sol menüden **Asistan geçmişi**'ni aç. Claude Code, Codex ve Antigravity'nin bu bilgisayarda sakladığı sohbetler en yeniden eskiye listelenir. Arama kutusu başlıkta, klasörde ve mesajların içinde arar; büyük-küçük harf ve i/ı farkı gözetmez. Asistan düğmeleriyle, proje seçiciyle ya da tarih seçiciyle daralt. Proje seçici her projede kaç sohbet bulunduğunu gösterir; ayrı çalışma kopyalarındaki sohbetler ana projeyle birlikte sayılır. Tarih seçicide **Bugün**, **Son 7 gün**, **Son 30 gün**, **Son 3 ay**, **3 aydan eski** ve **Tarih aralığı** var; aralığın iki günü de dahildir. Liste gün başlıklarıyla bölünür. **Süzgeçleri temizle** hepsini sıfırlar. Süzgeçler Araçlar açık kaldıkça korunur. **Önizle** son 40 turu gösterir.

**Araçlar'a al** sohbeti mesajlarıyla birlikte Araçlar'a ekler ve klasörünü proje listesine koyar. Sohbet aynı asistan oturumuyla sürer, geçmiş yeniden gönderilmez. Alınan turlar kullanım sayımına girmez. Daha önce alınmış ya da Araçlar'da başlamış sohbette düğme **Araçlar'da aç** olur.

Ters yönde de çalışır. Araçlar'da başlattığın sohbet asistanın kendi listesinde sohbetin başlığıyla görünür: Claude Code'da `claude --resume` listesinde, Codex'te `codex resume` ve Codex uygulamasında. Antigravity'de sohbet her yanıttan sonra `agy`'nin kendi kaydına (`~/.gemini/antigravity-cli`) kopyalanır. Sohbeti Antigravity'de sürdürürsen Araçlar sonraki mesajda o hali alır; Antigravity'deki daha yeni kaydın üstüne yazmaz. Antigravity IDE'nin ayrı kaydı kapsanmaz.

**Ayarlar → Sohbetler** Araçlar'daki bütün sohbetleri tek listede toplar: başlıkta ara, projeye göre süz, aç, yeniden adlandır, tek tek ya da seçerek toplu sil. **Asistanlardaki sohbetleri tara ve ekle** Asistan geçmişi ekranını açar. Çalışan sohbetler seçilemez ve silinemez.

### Onay kartında hep izin ver

Komut, dosya ya da araç onayında **Bu projede hep izin ver** düğmesi çıkarsa, altında kaydedeceği desen yazar (ör. `npm test *`). Bastığında bu istek çalışır ve aynı desene uyan sonraki istekler bu projede sorulmadan geçer. Kartta **Kuralla izin verildi** görünür. `a && b` gibi birleşik komutta her parça bir kurala uymalı; `$(...)`, ters tırnak ve `>` içeren komutlar her zaman sorulur. Silme, proje dışı, push ve sır dosyaları kurala rağmen sorulur, Planla modunda kural uygulanmaz. Yasaklanmış bir istek kart **Yasak, reddedildi** diye kapanır.

### Geri alma

**Geri al** son yanıtın dosya değişikliklerini geri çevirir. Yazma kutusu boşsa son isteğin oraya geri konur; düzeltip yeniden gönderebilirsin. Fikrini değiştirirsen kartta **Yinele** değişiklikleri yeniden uygular; dosyalar bu arada elle değiştiyse dokunmaz. Daha eski bir yanıtta **Bu yanıttan öncesine dön** sonraki değişiklikleri de geri alır, konuşma kalır. Git deposu ister. Dosyalardan biri sonradan elle değiştiyse ya da commit atıldıysa hiçbirine dokunmaz ve elle değişen satırları gösterir. Son yanıtta **Dosya seçerek geri al** ile yalnızca seçtiklerini geri alabilirsin. `.env`, anahtar dosyaları ve 5 MB'tan büyük dosyalar geri alma için saklanmaz. Git'in yok saydığı dosyalar ve komutların proje dışındaki etkileri geri alınmaz.

### Skill, MCP ve tarayıcı

- Mesaja `@` ve dosya adının bir bölümünü yazınca projedeki dosyalar açılır. Seçtiğin dosyanın ilk 4000 karakteri mesajla birlikte gider. `.env`, anahtar dosyaları ve `.araclarignore` içindeki dosyalar önerilmez ve gönderilmez.
- Yanıtın altındaki **Düzenle** mesajını değiştirip yeni bir sohbette yeniden gönderir, **Buradan dal aç** o yanıta kadarki konuşmayla yeni sohbet açar. Eski sohbet kalır. İkisi de dosyaları geri almaz.
- Mesaja `/` yazınca asistanın gördüğü skill'ler açılır. Birini seç, istersen not ekle ve gönder.
- **Skills** ekranı (sol alttaki menü, proje seçmeden de açılır) bütün skill'leri asistan sütunlarıyla gösterir: her hücrede skill'in o asistanda kullanıcı klasöründe mi, projede mi, eklentiyle mi geldiği yazar. Bir skill'e tıklayınca her kopyası için **Aç ve düzenle** (SKILL.md'yi yerinde değiştirir), **Kopyala** (ek dosyalarıyla başka asistana, kullanıcı klasörüne ya da projeye, istersen yeni adla), **Kütüphaneye al** ve **Sil** çıkar. **Yeni skill** doğrudan seçtiğin asistanların klasörüne yazar. Silinen ya da üzerine yazılan skill `~/.config/pano/skill-cop/` altına taşınır, oradan geri alınır. Eklentiyle gelen skill yalnızca okunur. Kütüphane, paketler ve karşılaştırma aynı ekranın altında.
- **Araçlar** ekranında skill kütüphanendeki skill'leri bu projede asistan asistan açıp kapatırsın. Kapatmak kütüphaneden silmez. Elle değiştirilmiş ya da projeye ait dosyaya dokunulmaz. Codex ve Antigravity aynı klasörü okuyabildiği için birinde açılan skill öbüründe de açılabilir.
- **Bütün asistanlarda MCP** bölümüne eklenen adres yalnız bu pencereden açılan sohbetlere bağlanır. Asistanların kendi ayarları değişmez. Anahtar ya da giriş isteyen sunucuyu asistanın kendi ayarından ekle.
- **Tarayıcı** mod menüsünden açılır. Asistan siteyi kişisel oturumlarının olmadığı ayrı bir profilde açar, ekran görüntüleri sohbete düşer. Node.js gerekir, ilk kullanımda Playwright indirilir. Adımlar her modda sorulur. Codex ekran görüntüsü gibi yalnız okuyan adımları sormadan yapabilir.

- **Panel eklentileri:** `~/.config/araclar/eklentiler/<ad>/` içine `eklenti.json` (`id`, `baslik`, `aciklama`, `izinler`) ve `panel.js` koy, sonra Araçlar ekranından aç. İzinler `okuma`, `sohbet_ozeti` ve `proje_bilgi` olabilir. Veri eklentiye `message` olayıyla `{tur: "veri", veri}` biçiminde gelir. Eklenti internete bağlanamaz ve mesajlarını okuyamaz.

### Ayarlar ve kayıtlar

**Ayarlar** ekranında asistanların sürümü, modeli, düşünme düzeyi ve yeni sohbetin modu var. "İzinler … sürümünde denendi" yazısı, kurulu sürümün onay davranışının henüz denenmediğini söyler.

**Denetim → Kurulum sağlığı** `araclar doktor` ile aynı denetimi yapar: Python, Git, asistan komutları ve WSL. **Sürüm ve kurulum → Güncellemeleri denetle** ile GitHub’daki son kararlı sürüme bak. **İndir ve güncelle** ile kurduktan sonra Araçlar’ı yeniden aç. Aynı bölüm kurulu sürümü, kurulum klasörünü, başlatıcıları ve lazygit'i gösterir; bir güncelleme sorun çıkardıysa **Önceki sürüme dön** (`kur.py gerial`) yedekteki sürümü geri getirir.

**Dil.** Görünüm bölümünden arayüzü İngilizce yapabilirsin. Mesajlar, yanıtlar, dosyalar ve bazı ayrıntılı hata iletileri çevrilmez.

**Parola koruması.** **Sohbetleri parolayla koru** mesajları, yanıtları, başlıkları ve taslakları şifreler. Araçlar her açılışta parola sorar. Parolayı unutursan sohbetler geri getirilemez. Ekler, ekran görüntüleri, projedeki devir kartları, proje notları, daha önce alınmış yedekler ve asistanların kendi kayıtları şifrelenmez.

**Başka bilgisayara taşıma.** **Yedek al** sohbetleri, ayarları, proje listesini ve devir kartlarını İndirilenler klasörüne tek zip olarak yazar. Öbür bilgisayarda **Yedeği yükle** ile seç, Araçlar'ı kapatıp açınca yüklenir. Yükleme oradaki sohbetlerin yerine geçer, önce yedekleri alınır.

**Simge olarak çalışma (Windows).** Açarsan pencereyi kapatınca Araçlar saatin yanındaki simgede kalır. Sola tıklama pencereyi, sağa tıklama menüyü açar; **Kapat** seçildiğinde açık pencere, sunucu ve Araçlar’ın açılışta başlattığı arka plan servisleri birlikte kapanır. Pencereyi ilk kapattığında “Araçlar arkada çalışıyor” bildirimi çıkar. Ayar kapalıyken de süren bir iş varsa simge görünür, iş bitince (en geç bir saatte) Araçlar kendiliğinden kapanır.

**Arka plan servisleri.** Araçlar açılırken isteğe bağlı arka plan servislerini (ör. kuruluysa Ollama) konsol penceresi açmadan başlatır. Ollama zaten açıksa mevcut servisi kullanır. Kapalıysa yerel bağlantıyı hazırlar ve ilk model isteğini 45 saniyeye kadar bekletir. Yavaş açılan servisi durdurmaz. **Ayarlar → Yerel AI → Bağlantıyı kontrol et** ile yeniden deneyebilirsin. Araçlar kapanırken yalnızca kendi başlattığı servisi durdurur. Windows'ta Araçlar çökse ya da zorla kapatılsa da bu servis kapanır. Başlatılamayan zorunlu olmayan servisler açılışı engellemez; üstte kapatılabilir bir uyarı bildirimi görünür.

**Otomatik onay.** Ayarlar'da açarsan proje içindeki dosya değişiklikleri ve sıradan komutlar sormadan geçer. Aynı kural bütün sohbetlerde ve asistanlarda geçerlidir, telefondan da açıp kapatabilirsin. Şunlar yine onayını bekler ve kartta nedeni yazar:

- silme komutları ve dosya silme
- `git push`, yayın ve dışarıya veri gönderen komutlar
- proje dışındaki dosya ya da klasör
- `.env` gibi sır taşıyabilen dosyalar ve `.git` içi
- başka bir işin üstünde çalıştığı dosya
- adında silme ya da gönderme geçen MCP araçları

Planla modunda işlemez. Kendiliğinden verilen izinler **İzin geçmişi**'nde "otomatik" diye görünür. Pencere yalnızca komut satırını görür: bir betik kendi içinde dosya silebilir, tarayıcıdaki bir tıklama form gönderebilir. Güvenmediğin projede açma.

**Kota ve izin geçmişi.** Denetim bölümündedir. Kota yenilenince bildirim isteyebilir, verdiğin izinleri tek düğmeyle iptal edebilirsin.

**Gemini CLI ve OpenCode.** Bilgisayarda kuruluysa listede çıkar. İkisi de deneyseldir. OpenCode 2.6.6 ile açılış, mod, model ve izin ayarı denendi, gerçek bir yanıt turu denenmedi. OpenCode 2 bütün pencereleri tek bir arka plan hizmetine bağlar. Bu hizmet Araçlar'dan önce açıldıysa sohbet açılmaz, çünkü dosya yazma ve komutlar sorulmadan yapılırdı. OpenCode pencerelerini kapatıp `opencode service stop` çalıştır ya da `~/.config/opencode/opencode.jsonc` dosyana `"permissions": [{"action": "edit", "resource": "*", "effect": "ask"}, {"action": "shell", "resource": "*", "effect": "ask"}]` ekle.

**Asistan değişiminde uzun geçmiş.** Yeni asistana giden geçmiş 12 000 karakteri aşarsa son 6000 karakter olduğu gibi gider, öncesinin yerine özet geçer. Özeti, bilgisayarda yerel model varsa geçmiş dolmaya yaklaşınca arka planda o yazar; yoksa önceki isteklerin listesi gönderilir. Bulut asistanının kotası harcanmaz.

Parola koruması kapalıyken sohbetler, her durumda ekler ve ekran görüntüleri `~/.config/araclar` içinde şifrelenmeden saklanır. Çöp kutusu düğmesi bir sohbeti, Ayarlar'daki düğme hepsini kalıcı olarak siler. Pencereyi kapatırsan süren yanıt bitene kadar Araçlar arka planda açık kalır, en çok bir saat bekler. Onay bekleyen iş için pencereyi yeniden aç.

**Hızlı arama.** Ctrl+K veya büyüteçle işlem, proje yolu ya da tüm projelerdeki sohbet başlıklarını ara. Örneğin `proje ikinci` veya `kayit islem` yaz. Ok tuşlarıyla seç, Enter ile aç, Esc ile taslağına dön. Mesaj içeriğinde de arar.

**Günlük kullanım.** Proje menüsünde son sohbetin başlığı görünür. Aynı adlı projeleri klasör yolundan ayırt edebilirsin. Dar pencerede sol üstteki menüden sohbet listesine ulaş. **Devret** ile aynı sohbette devam edecek asistanı seç. **⋯** menüsünden sohbet içinde ara, yan yana görünümü aç, Markdown indir, tema değiştir veya sohbeti sil. Geniş ekranda **⋯ → Odak** yan listeyi gizler. **Ayarlar** ekranındaki bölüm düğmeleri ilgili karta götürür. Pano özetinde **Devral** kartın önizlemesini açar.

- İlk sohbet için örnek isteğe tıklayıp düzenle. Yanıttan metin seçip **Seçimi alıntıla** ile yazdıklarının sonuna ekle. Yukarı kaydırdığında yanıt akışı okuduğun konumu korur.
- En az 800 karakterlik son yanıtın altındaki **Kısaca** aynı asistana üç satırlık özet için yeni bir istek gönderir ve kota kullanır.
- **İndir** konuşmayı kod blokları ve görüntülenen farklarla Markdown olarak kaydeder. Ekran görüntüleri dosyaya eklenmez. Paylaşmadan önce içeriği gözden geçir.
- **Ayarlar** içinde **Modelleri göster** ile listeyi al. Model adının bir bölümünü yazabilir ve **Modelleri yenile** ile listeyi tekrar sorgulayabilirsin.
- Asistan menüsü oturumdaki son kota ölçümünü, yerel yenilenme saatini ve kalan süreyi gösterir. Güncel veri alınamazsa son bilgi tarihine bak. Sohbet başlığının altında varsa dal, değişen dosya sayısı, son test ve kalan kota görünür. Uzun satırın tamamını görmek için imleci üzerine getir.
- Komut kartında asistan çalışma klasörünü bildirmediyse proje klasörü gösterilir. Dosya değişikliklerinde ikinci görüş isterken hata riski, test kapsamı, performans veya erişilebilirlik seçebilirsin.

**Saklama süresi.** Ayarlar'da süre seçersen o süreden uzun zamandır yazılmayan sohbetler hemen ve her açılışta kalıcı olarak silinir. Önce kaç sohbetin silineceği sorulur.

**Terminalden iş bırakma.** `araclar baslat "giriş hatasını düzelt" --ajan codex --proje .` projede bekleyen bir iş kartı açar. Asistanı çalıştırmaz, işi sohbet penceresinin ilk ekranından devralırsın.

**Kurulum denetimi.** Terminalde `araclar doktor` Python, Git ve asistanların komut yollarını ve sürümlerini kontrol eder. Windows’ta ayrıca WSL durumunu sorgular. Asistanlara mesaj göndermez. Eksik bileşen varsa sonuç kodu 1 olur.

**Asistan görünmüyorsa** Ayarlar → Denetim → Kurulum sağlığı bölümünde hangi dosyanın bulunduğuna ve sürüm sorgusuna bak. Yeni kurulumdan sonra Ayarlar’ı tekrar aç veya Asistan ve Model menüsündeki yenile düğmesini kullan. Araçlar terminaldeki takma adları çalıştırmaz. Masaüstü uygulamasının kullanılabilmesi için uyumlu bir CLI gerekir.

Araçlar önce uygulamanın PATH listesini, Windows’ta ayrıca sistem ve kullanıcı PATH kayıtlarını ve yaygın kurulum klasörlerini tarar. Örneğin Codex için kullanıcı klasöründeki OpenAI kurulumu, npm ve Microsoft Store paketinin içindeki CLI kontrol edilir. WSL’de Linux komutları aranır. Windows ve WSL kurulumları ayrı değerlendirilir.

Özel kurulum kullanıyorsan uygulamayı başlatmadan önce ilgili ortam değişkenine çalıştırılabilir dosyanın **tam yolunu** yaz. Örneğin PowerShell’de `$env:ARACLAR_CODEX_YOLU = 'D:\Araçlar\codex.cmd'` komutundan sonra aynı terminalde `araclar doktor` çalıştır. Diğer değişkenler `ARACLAR_CLAUDE_YOLU`, `ARACLAR_AGY_YOLU`, `ARACLAR_GEMINI_YOLU`, `ARACLAR_OPENCODE_YOLU` ve `ARACLAR_OLLAMA_YOLU`. Bu ayar önceliklidir. Yol geçersizse otomatik aramaya dönmek için değişkeni kaldır.

**Kesintiden devam etme.** Mesaj kutusundaki metin sohbet veya yeni sohbetin proje klasörü için yerel olarak saklanır. Yazarken son değişiklik diske ulaşmadan kapanırsa o değişiklik kaybolabilir. Aynı gönderim yeniden denendiğinde sunucu istek kimliğini kontrol eder. Disk yazımı başarısız olursa **Kaydedilemeyen yanıtı kopyala** ile metni pencereyi kapatmadan al. Ayarlar’daki toplu silme onayı, çalışanlar hariç kaç proje ve sohbetin etkileneceğini gösterir.

Kota dolarsa yanıtın altından başka bir kurulu asistan seç. Bilinen kotası dolu olanlar önerilmez. Seçimden sonra mesajı gözden geçirip gönder. Ekran görüntüleri kendiliğinden taşınmaz. **Devir geçmişi** sohbet içindeki geçişleri istek sırasıyla gösterir.

**Devir özeti.** Asistanın bildirdiği başarılı, başarısız ve sonucu alınamayan komutlar ayrı görünür. Test komutunun yanındaki kısa Git kimliği çalışma dalının o sıradaki commit’idir. Kaydedilmemiş farklar bu kimliğe dahil değildir. Eski terminal kartları için değişiklikler Git bilgisi ve dosya zamanından tahmin edilir. **Klasörde devral** ilgili çalışma kopyasındaki kartı açar. **Özetten dosya yolu çıkar** gösterilen yolları ilk mesajda maskeler. Bu seçim proje erişimini kısıtlamaz.

**Kayıt yedeği ve kurtarma.** Kayıt yapısı değişirken önce aynı klasöre doğrulanmış `sohbet-yedek-*.sqlite3` dosyası yazılır. Yedek metinleri ve taslakları içerebilir. Yedekler şifrelenmez ve sohbetleri sildiğinde ayrıca kalır. Proje dosyalarını veya ekran görüntülerini içermez. Aşağıdaki komutları kaynak klasöründe gerçek dosya yollarıyla çalıştır. WSL’de `python3` kullan.

```text
python -m pencere.kayit "yedek.sqlite3"
python -m pencere.kayit "sohbetler.sqlite3" --kurtar "kurtarilan.jsonl"
```

İlk komut geçici klasöre geri yükleyip bütünlüğü sınar. İkincisi okunabilen konuşma metinlerini yeni dosyaya çıkarır. İkisi de asıl kaydı değiştirmez. Tablo dizini veya dosya başlığı okunamıyorsa kurtarma mümkün olmayabilir.

Pencere yalnızca bu bilgisayardan ve her açılışta değişen bir anahtarla erişilebilen yerel bir adres kullanır. Edge bulunamazsa başka tarayıcı açılır. `araclar sohbet --adres` pencere açmadan adresi yazar. Bu adresi paylaşma.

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
devir durum                  # açık kartların özeti ve çakışma uyarıları
devir durum --tam            # bütün kartlar, kısaltılmadan
devir durum --mesaj 12       # 12 numaralı mesajın tamamı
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
| Araçları güncellemek | araclar klasöründe `python araclar.py guncelle` veya terminalde `araclar guncelle` (yalnızca denetlemek için `--kontrol`) |

## Hesap kotaları ve genel bakış

Proje menüsünde **Proje seçimini kaldır** genel bakışa döner. Asistanlar bölümünde veya Kullanım ekranında **Yenile** ile Codex, Antigravity ve Claude hesaplarını sorgulayabilirsin. Claude, Claude Code’un oturum anahtarıyla okunur; okunamazsa son ölçümünü sohbet sırasında bildirir. Başarısız sorgu eski ölçümün saatini değiştirmez.
