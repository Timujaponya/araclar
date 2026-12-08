# Kullanım rehberi

Günlük işler için adım adım anlatım. Bütün komutlar ve ayrıntılar için [README.md](README.md) dosyasına bak.

Kısaca: **pano** hangi projede, hangi worktree'de ne olduğunu ve ne yapılması gerektiğini gösterir. Kendiliğinden hiçbir şeyi değiştirmez. Commit, birleştirme, push gibi işler **lazygit**'te yapılır; pano onu doğru klasörde açar. **devir** asistanlar (Claude, Codex) arasında kimin ne yaptığını tutar.

Bu rehberi her zaman açabilirsin: terminalde `pano rehber`, panoda `?` (ya da `F1`; `Esc` kapatır).

Komutlar PowerShell'de, Git Bash'te ve WSL'de aynıdır. Kurulumdan sonra ilk kez yeni bir terminal aç.

---

## 1. İlk kez: projeleri panoya ekle

```powershell
pano ekle "C:\Users\Timucin\Documents\Godot Projects\project"
```

- İstediğin klasörü ver; worktree verirsen ana depo eklenir.
- `pano ekle` projeye devir dosyalarını da yazar: `tools/devir/`, `.claude/skills/devir/`, `.agents/skills/devir/` ve `CLAUDE.md`/`AGENTS.md` devir bloğu. Böylece Claude ve Codex o projede devir'i kendiliğinden kullanır.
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

### Gezinme ve bulma

- `Tab`: proje tablosu ile alttaki sekmenin tablosu arasında geçer. `1`–`5`: sekme değiştirir.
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

## 7. Asistanlarla çalışırken: devir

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
