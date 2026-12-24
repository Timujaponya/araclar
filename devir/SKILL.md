---
name: devir
description: Aynı depoda çalışan asistanlar (Claude Code, Codex, Antigravity, ...) arasında iş devri - durumu oku, kendi kartını kaydet, alan üstlen, işi devret, diğerine mesaj bırak. Oturum başında, iş üstlenirken, anlamlı bir adım bitince ve devrederken kullan. "/devir" veya "$devir" isteklerinde de.
argument-hint: "[durum | kaydet | devret | devral | mesaj] [not]"
---

# Devir

Proje geçmişi için `PROJECT_LOG.md`, yapı ve veri akışı için `PROJECT_ARCHITECTURE.md` dosyasını oku. Her kod değişikliğinden sonra Project Map'in ilgili satırlarını güncelle ve Activity Log'a tarihli Change, Logic, Debt kaydı ekle. Yapı değiştiyse mimariyi de güncelle. Önceki kayıtları koru. Ayrıntılar `tools/devir/yonerge.md` içinde.

Ortak kayıt deponun git klasöründedir (`.git/devir/`); bu deponun bütün çalışma klasörleri aynı kaydı görür, başka depolar görmez. Kayda yalnızca araçla yaz, dosyaları elle düzenleme:

```
python tools/devir/devir.py <komut> ...
```

Komutları çalıştığın worktree'nin kökünde çalıştır. WSL'de `python3` kullan. `<ad>` yerine Claude Code için `claude`, Codex için `codex`, Antigravity için `antigravity` yaz. Aynı asistanın ikinci oturumunda ayırt edici bir ad kullan (ör. `claude-git`).

## durum (argüman yoksa bu)

`python tools/devir/devir.py durum --ajan <ad>`

Açık kartların özetini, çakışma uyarılarını ve sana gelen en yeni okunmamış mesajları gösterir (gösterdiklerini okundu sayar). Uzun metinler `…` ile kesilir, kapalı kartlar yalnızca sayılır. İşini etkileyen bir mesaj kesildiyse `durum --mesaj <no>` ile tamamını oku. Gösterilmeyen eski mesaj varsa hiçbir mesaj okundu sayılmaz; `--tam` hepsini, bütün kartları ve daha önce okuduklarını kısaltmadan verir. Başka bir asistanın kutusuna bakman gerekirse `--ajan <onun-adı> --isaretleme` kullan; yoksa mesajları onun yerine okundu sayarsın. Kullanıcıya kısa özetle: kim neyi, hangi dalda/klasörde yapıyor; sana gelen mesajlar; çakışma.

## kaydet

İşe başlarken, anlamlı bir adımı bitirince ve devrederken:

```
python tools/devir/devir.py kaydet --ajan <ad> --gorev "<görev>" --durum aktif \
  --alan "<dokunacağın dosya desenleri>" --test "<son test sonucu>" \
  --sonraki "<sıradaki somut adım>" [--karar "<kullanıcıdan beklenen karar>"] [--not "<ek not>"]
```

- Dal, commit, çalışma klasörü ve commit edilmemiş dosyalar kendiliğinden yazılır.
- Verilmeyen alan önceki değerini korur. İş bitince `--durum bitti`; yarıda bırakıyorsan `beklemede`.
- Devretmeden önce (oturum kapanacaksa, kota bitecekse, kullanıcı başka asistana geçecekse) kartı güncelle: `--sonraki` başka bir asistanın hiçbir şey sormadan sürdürebileceği kadar somut olsun (dosya, komut, kalan iş).
- `ÇAKIŞMA` uyarısı çıkarsa o dosyalara dokunmadan önce kullanıcıya sor; aynı dosyalarda sırayla çalışılır.
- Kullanıcının verdiği notu `--not` ile ekle.

## devret

Kullanıcı işi başka asistana bırakmanı istediğinde ya da kotan bitmek üzereyken:

```
python tools/devir/devir.py devret --ajan <ad> --kime <diğer-ad> --sonraki "<ilk somut adım>" [--test "..."] [--karar "..."] [--not "..."]
```

Kartın `beklemede` olur, alan kartta kalır ve alıcıya `DEVİR:` mesajı gider. Bundan sonra dosya yazma. Kullanıcıya diğer asistanı hangi klasörde açıp “devral” diyeceğini söyle.

## devral

1. Kullanıcının “devral” demesi kesilen işi sürdürme yetkisidir. Önceden mesaj, `devret`, kota açıklaması veya ikinci onay gerekmez. Önce `durum --ajan <ad>` çıktısını oku; `devral` kartın tamamını kısaltmadan yazar. Yeni görev kartı açmadan devral.
2. Tek açık iş varsa onu seç. Kullanıcı kaynağı belirttiyse `--kimden claude` gibi bir seçim ekle. Birden fazla olası kaynak varsa yalnızca hangisini istediğini sor. Kendi açık işini sürdürüyorsan mevcut kartını kullan. Başka bir açık kartını korumak için gerekirse ayrı ajan adı seç.
3. Kaynak kartın çalışma klasörüne geç. `git status --short --branch`, `git diff`, `git diff --cached` ve ilgili yeni dosyaları incele. Son kayıttan sonra yapılmış değişiklikleri koru. Kaynak ajan hâlâ dosya yazıyorsa eşzamanlı düzenleme yapma.
4. O klasörde `python tools/devir/devir.py devral --ajan <ad>` çalıştır. Kaynak kartın `aktif` kalması tek başına engel değildir. Üçüncü ajanla çakışma veya dal uyuşmazlığı varsa çözmeden yazma. Devralınmış eski bir oturum yeniden açılırsa çalışmayı durdur.
5. Karttaki test ve sonraki adım eski olabilir. Dosyalarla karşılaştır, gerekli testi yeniden çalıştır ve ilk eksik adımdan devam et. Kart yoksa Git durumundan yararlan, yalnızca eksik hedefi sor. Açık karar varsa ilgili değişikliği ertele.

## mesaj

Diğer asistanın bilmesi gereken bir şey olduğunda (iş bitti, dosya değişti, karar alındı):

`python tools/devir/devir.py mesaj --ajan <ad> --kime <diğer-ad|hepsi> "<kısa ve somut metin>"`

## Sınırlar

Bu komutlar commit, stash, merge veya push yetkisi vermez. Diğer asistanın kartını değiştirme; ona mesaj bırak.
