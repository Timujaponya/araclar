---
name: devir
description: Aynı depoda çalışan asistanlar (Claude Code, Codex, Antigravity, ...) arasında iş devri - durumu oku, kendi kartını kaydet, alan üstlen, diğerine mesaj bırak. Oturum başında, iş üstlenirken, anlamlı bir adım bitince ve devrederken kullan. "/devir" veya "$devir" isteklerinde de.
argument-hint: "[durum | kaydet | devral | mesaj] [not]"
---

# Devir

Ortak kayıt deponun git klasöründedir (`.git/devir/`); bu deponun bütün çalışma klasörleri aynı kaydı görür, başka depolar görmez. Kayda yalnızca araçla yaz, dosyaları elle düzenleme:

```
python tools/devir/devir.py <komut> ...
```

Komutları deponun içindeki herhangi bir klasörden çalıştır (ana klasör veya worktree fark etmez). `<ad>` senin ajan adın: Claude Code için `claude`, Codex için `codex`, Antigravity için `antigravity`. Aynı asistanın aynı anda ikinci bir oturumu varsa ayırt edici bir ad kullan (ör. `claude-git`).

## durum (argüman yoksa bu)

`python tools/devir/devir.py durum --ajan <ad>`

Herkesin kartını, çakışma uyarılarını ve sana gelen okunmamış mesajları gösterir (gösterdiklerini okundu sayar). Başka bir asistanın kutusuna bakman gerekirse `--ajan <onun-adı> --isaretleme` kullan; yoksa mesajları onun yerine okundu sayarsın. Kullanıcıya kısa özetle: kim neyi, hangi dalda/klasörde yapıyor; sana gelen mesajlar; çakışma.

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

## devral

1. `durum --ajan <ad>` ile devredenin kartını ve mesajları oku.
2. Kartta yazan klasörde `git status --short --branch` ve ilgili farklarla durumu doğrula. Devredenin düzenlemeyi bıraktığını (kart `beklemede`/`bitti` ya da kullanıcı söyledi) teyit et.
3. Kendi kartını `kaydet` ile aynı görev ve alanla aç; devredene `mesaj` ile haber ver.
4. Açık karar varsa çözülmeden ilgili dosyaları değiştirme.

## mesaj

Diğer asistanın bilmesi gereken bir şey olduğunda (iş bitti, dosya değişti, karar alındı):

`python tools/devir/devir.py mesaj --ajan <ad> --kime <diğer-ad|hepsi> "<kısa ve somut metin>"`

## Sınırlar

Bu komutlar commit, stash, merge veya push yetkisi vermez. Diğer asistanın kartını değiştirme; ona mesaj bırak.
