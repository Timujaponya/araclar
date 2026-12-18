"""Skills sekmesi."""

from rich.text import Text
from textual import on, work
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, TextArea, Label, SelectionList, Select, DataTable, Checkbox, Static
import cekirdek as c
import skill as s


class Pencere(ModalScreen):
    BINDINGS = [("escape", "kapat", "Kapat")]
    DEFAULT_CSS = """
    Pencere { align: center middle; }
    Pencere VerticalScroll { width: 94%; height: 96%; background: $surface; border: thick $primary; padding: 0 2; }
    Pencere Horizontal { height: 3; }
    Pencere Input { width: 1fr; }
    Pencere TextArea { height: 9; }
    Pencere SelectionList { height: 7; }
    Pencere #ajanlar { height: 5; }
    Pencere #preset-alani { height: 6; }
    Pencere #preset-alani Input { width: 100%; }
    """
    def action_kapat(self):
        self.dismiss(False)

    @on(Button.Pressed, "#vazgec")
    def vazgec(self):
        self.action_kapat()


class SkillBilgisi(Pencere):
    def __init__(self, satir):
        super().__init__()
        self.satir = satir

    def compose(self):
        r = self.satir
        with VerticalScroll():
            yield Label(Text(f"{r.ad}  ·  {s.etiket(r.ajanlar)}", style="bold"))
            yield Static(Text(str(r.dosya)))
            try:
                with r.dosya.open(encoding="utf-8", errors="replace") as akis:
                    icerik = akis.read(64001)
                yield TextArea(icerik[:64000], read_only=True)
                if len(icerik) > 64000:
                    yield Label("İlk 64.000 karakter gösteriliyor.")
            except OSError:
                yield Label("Dosya okunamadı. Listeyi yenileyip tekrar dene.")
            yield Button("Kapat · Esc", id="vazgec")


class Duzenle(Pencere):
    def __init__(self, ad="", bilgi=None):
        super().__init__()
        self.ad = ad
        self.bilgi = bilgi or {}

    def compose(self):
        b = self.bilgi
        with VerticalScroll():
            yield Label("Skill düzenle" if self.ad else "Yeni skill · Talimat metni veya SKILL.md yapıştır")
            with Horizontal():
                yield Input(self.ad, placeholder="kisa-ad", id="isim", disabled=bool(self.ad))
                yield Input(b.get("kategori", ""), placeholder="Kategori", id="kategori")
            yield Input(b.get("aciklama", ""), placeholder="Ne zaman kullanılsın?", id="aciklama")
            yield TextArea(b.get("metin", ""), id="metin")
            yield SelectionList(*[(v, k, k in b.get("ajanlar", [])) for k, v in s.AJANLAR.items()], id="ajanlar")
            yield Label("Boşluk ile seç · Codex klasörü Antigravity tarafından da okunabilir.")
            with Horizontal():
                yield Button("Kaydet", id="kaydet", variant="primary")
                yield Button("Vazgeç", id="vazgec")

    @on(Button.Pressed, "#kaydet")
    def kaydet(self):
        try:
            veri = s.oku(self.app.ayar)
            ad, aciklama, metin = s.ayristir(self.query_one(TextArea).text)
            ad = self.query_one("#isim", Input).value.strip() or ad
            if not self.ad and ad in veri["skiller"]:
                raise c.Hata("Bu ad zaten kayıtlı.")
            veri["skiller"][ad] = s.kayit(ad, self.query_one("#aciklama", Input).value.strip() or aciklama,
                self.query_one("#kategori", Input).value, metin, self.query_one(SelectionList).selected)
            s.yaz(veri, self.app.ayar)
            self.dismiss(True)
        except (c.Hata, OSError) as hata:
            self.notify(str(hata), severity="error")


class Kurulum(Pencere):
    def __init__(self, veri, hedef):
        super().__init__()
        self.veri, self.hedef = veri, hedef
        self.plan = None

    def compose(self):
        v = self.veri
        with VerticalScroll():
            yield Label(Text(self.hedef or "Preset kaydedebilirsin. Kurmak için proje seç."))
            yield Select([("Özel seçim", "")] + [(a, a) for a in v["presetler"]],
                         value=v.get("varsayilan", ""), allow_blank=False)
            yield SelectionList(*[(Text(a + " · " + s.etiket(b["ajanlar"])), a, a in s.sec(v))
                                  for a, b in v["skiller"].items()])
            with Vertical(id="preset-alani"):
                yield Input(placeholder="Preset adı", id="preset")
                with Horizontal():
                    yield Checkbox("Proje eklerken kur", id="varsayilan")
                    yield Button("Preset kaydet", id="sakla")
            yield Static("Seçimi önizleyip onayla. Yerel kurulum Git dışında kalır.", id="plan", markup=False)
            with Horizontal():
                yield Button("Önizle", id="uygula", variant="primary", disabled=not self.hedef)
                yield Button("Kapat", id="vazgec")

    @on(Select.Changed)
    def secim(self, olay):
        if not isinstance(olay.value, str):
            return
        liste = self.query_one(SelectionList)
        liste.deselect_all()
        for ad in s.sec(self.veri, preset=olay.value):
            liste.select(ad)
        self.query_one(Input).value = olay.value
        self.query_one(Checkbox).value = bool(olay.value and olay.value == self.veri.get("varsayilan"))

    @on(SelectionList.SelectedChanged)
    def sifirla(self):
        self.plan = None
        self.query_one("#uygula", Button).label = "Önizle"
        self.query_one("#plan", Static).update("Yerel kurulum · Dosya yazmadan önce hedefleri kontrol et.")

    @on(Button.Pressed, "#sakla")
    def sakla(self):
        try:
            ad = self.query_one(Input).value.strip()
            if not ad:
                raise c.Hata("Preset adı gerekli.")
            v = s.oku(self.app.ayar)
            if ad in v["presetler"] and ad != self.query_one(Select).value:
                raise c.Hata("Güncellemek için önce listeden bu preseti seç.")
            v["presetler"][ad] = s.sec(v, adlar=self.query_one(SelectionList).selected)
            if self.query_one(Checkbox).value:
                v["varsayilan"] = ad
            elif v.get("varsayilan") == ad:
                v["varsayilan"] = ""
            s.yaz(v, self.app.ayar)
            self.notify("Preset kaydedildi")
            self.dismiss(True)
        except (OSError, c.Hata) as hata:
            self.notify(str(hata), severity="error")

    @on(Button.Pressed, "#uygula")
    def uygula(self):
        try:
            adlar = self.query_one(SelectionList).selected
            plan = s.kur(self.hedef, self.veri, adlar)
            if self.plan != plan:
                self.plan = plan
                self.query_one("#plan", Static).update("\n".join(plan))
                self.query_one("#uygula", Button).label = "Kur"
                return
            s.kur(self.hedef, self.veri, adlar, uygula=True)
            self.notify("Kurulum tamamlandı")
            self.dismiss(True)
        except c.Hata as hata:
            self.notify(str(hata), severity="error")


class SkillPaneli(Vertical):
    DEFAULT_CSS = """
    SkillPaneli Horizontal { height: 3; }
    SkillPaneli Input { width: 1fr; }
    SkillPaneli Button { min-width: 8; }
    SkillPaneli Select { width: 20; }
    SkillPaneli #filtreler { height: 3; layout: horizontal; }
    SkillPaneli #filtreler > Horizontal { width: 1fr; }
    SkillPaneli.dar #filtreler { height: 6; layout: vertical; }
    SkillPaneli.dar Select { width: 1fr; }
    SkillPaneli #skill-bilgi { height: 1; color: #bbcedd; }
    SkillPaneli #skill-ara { width: 1fr; }
    SkillPaneli DataTable { height: 1fr; }
    """
    hedef = None
    satirlar = ()
    hazir = False

    def compose(self):
        with Vertical(id="filtreler"):
            with Horizontal():
                yield Input(placeholder="Skill veya kategori", id="skill-ara")
                yield Select([("Tüm ajanlar", "")] + [(v, k) for k, v in s.AJANLAR.items()],
                             allow_blank=False, value="", id="ajan-filtre")
                yield Select([("Tüm kaynaklar", ""), ("Kütüphane", "Kütüphane"), ("Proje", "Proje"),
                              ("Kullanıcı", "Kullanıcı"), ("Önbellek", "Eklenti önbelleği")],
                             allow_blank=False, value="", id="kaynak-filtre")
            with Horizontal(id="skill-dugmeler"):
                yield Button("+ Yeni skill", id="yeni", variant="primary")
                yield Button("Preset / Kur", id="kur")
                yield Button("Yenile", id="tara-skill")
        yield DataTable(cursor_type="row", zebra_stripes=True)
        yield Static("Okunuyor…", markup=False, id="skill-bilgi")

    def on_resize(self, olay):
        self.set_class(olay.size.width < 106, "dar")
        self.query_one("#skill-dugmeler").styles.width = "100%" if olay.size.width < 106 else "auto"

    def on_mount(self):
        self.query_one(DataTable).add_columns("Skill", "Kategori", "Kaynak", "Asistanlar")

    def hedef_degistir(self, hedef):
        if not self.hazir or hedef != self.hedef:
            self.hedef = hedef
            self.hazir = True
            self.yenile()

    @work(thread=True, exclusive=True, group="skill-tara")
    def yenile(self):
        hedef = self.hedef
        try:
            kayitlar = s.envanter(s.oku(self.app.ayar), hedef)
            self.app.call_from_thread(self.goster, hedef, kayitlar)
        except (OSError, c.Hata) as hata:
            self.app.call_from_thread(self.notify, str(hata), severity="error")

    def goster(self, hedef, kayitlar):
        if hedef == self.hedef:
            self.satirlar = kayitlar
            self.filtrele()

    @on(Input.Changed)
    @on(Select.Changed)
    def filtrele(self):
        tablo = self.query_one(DataTable)
        tablo.clear()
        ara = self.query_one(Input).value.casefold()
        ajan = self.query_one("#ajan-filtre", Select).value
        kaynak = self.query_one("#kaynak-filtre", Select).value
        for i, r in enumerate(self.satirlar):
            if kaynak and kaynak != r.kaynak:
                continue
            if (not ajan or ajan in r.ajanlar) and ara in (r.ad + " " + r.kategori).casefold():
                tablo.add_row(Text(r.ad), Text(r.kategori), r.kaynak, s.etiket(r.ajanlar), key=str(i))
        if tablo.row_count:
            bilgi = f"{tablo.row_count} kayıt · Enter ile incele veya kütüphanede düzenle"
        elif ara or ajan or kaynak:
            bilgi = "Eşleşme yok · Arama ve filtreleri kontrol et."
        else:
            bilgi = "Kayıt yok · + Yeni skill ile başla."
        self.query_one("#skill-bilgi", Static).update(bilgi)

    @on(DataTable.RowSelected)
    def detay(self, olay):
        r = self.satirlar[int(olay.row_key.value)]
        if r.dosya:
            self.app.push_screen(SkillBilgisi(r))
        else:
            try:
                self.app.push_screen(Duzenle(r.ad, s.oku(self.app.ayar)["skiller"][r.ad]), self.sonuc)
            except (c.Hata, KeyError) as hata:
                self.notify(str(hata), severity="error")

    def sonuc(self, degisti):
        if degisti:
            self.yenile()

    @on(Button.Pressed)
    def islem(self, olay):
        if olay.button.id == "yeni":
            self.app.push_screen(Duzenle(), self.sonuc)
        elif olay.button.id == "kur":
            try:
                veri = s.oku(self.app.ayar)
                if not veri["skiller"]:
                    raise c.Hata("Önce + Yeni skill ile bir talimat kaydet.")
                self.app.push_screen(Kurulum(veri, self.hedef), self.sonuc)
            except c.Hata as hata:
                self.notify(str(hata), severity="warning")
        else:
            self.yenile()
