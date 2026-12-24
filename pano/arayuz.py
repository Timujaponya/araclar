"""pano'nun Textual arayüzü. Kendisi yalnızca okur; yazan git işleri lazygit'te (g / Enter) ya da
pano'nun kendi git ekranında (G; PANO_GIT=pano iken g / Enter da), bir de onaylı temizlikte (k)."""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ortak_menu import AracApp

import subprocess
from datetime import datetime

from rich.syntax import Syntax
from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import DataTable, Footer, Header, Input, Static, TabbedContent, Tabs, TabPane

import cekirdek as c
import skill
import eylemler as e
import gecmis as gm
import gitislem as gi
from bicim import RENK, grafik_metni, refler_metni  # noqa: F401  (eski içe aktarmalar için)
from bicim import kisa_tarih as _kisa_tarih
from ekranlar import CSS as EKRAN_CSS
from ekranlar import IslemEkrani
from ekranlar import EkleEkrani, OnayEkrani, RehberEkrani, TaramaEkrani, TemizlikEkrani
from gitekran import GitEkrani
from skill_ekrani import SkillPaneli

SIRALAR = [("ad", "ada göre"), ("is", "iş bekleyen önce"), ("zaman", "son commit'e göre")]


def _oneri_metni(oneriler: list[c.Oneri], en_fazla: int = 1) -> Text:
    ilk = oneriler[0]
    t = Text(" · ".join(o.metin for o in oneriler[:en_fazla]), style=RENK[ilk.seviye])
    if len(oneriler) > en_fazla:
        t.append(f"  +{len(oneriler) - en_fazla}", style="dim")
    return t


def _nokta(seviye: int) -> Text:
    return Text("●", style=RENK[seviye])


class PanoUygulamasi(AracApp):

    SUB_TITLE = "Pano"
    CSS = EKRAN_CSS + """
    #filtre { display: none; height: 3; }
    #filtre.acik { display: block; }
    #projeler { height: 1fr; min-height: 5; }
    #ayrinti { height: 2fr; }
    #dosyalar { width: 2fr; }
    #fark-kaydir { width: 3fr; border-left: solid $primary-background; }
    #gecmis { width: 3fr; }
    #commit-kaydir { width: 2fr; border-left: solid $primary-background; padding: 0 1; }
    #durum { height: 1; padding: 0 1; color: $text-muted; }
    """
    BINDINGS = [
        Binding("q", "quit", "Çık"),
        Binding("f3", "islemler", "İşlemler"),
        Binding("f4", "sutunlar", "Ayrıntı"),
        Binding("g", "lazygit", "Git"),
        Binding("G", "git_ekrani", "Git (pano)", show=False),
        Binding("o", "ac('gezgin')", "Klasör", show=False),
        Binding("c", "ac('vscode')", "VS Code", show=False),
        Binding("t", "ac('terminal')", "Terminal", show=False),
        Binding("e", "ac('godot')", "Godot", show=False),
        Binding("k", "temizle", "Temizle", show=False),
        Binding("f", "fetch", "Fetch", show=False),
        Binding("i", "devir_kur", "devir kur", show=False),
        Binding("slash", "ara", "Ara", key_display="/"),
        Binding("question_mark", "rehber", "Rehber", key_display="?"),
        Binding("r", "yenile", "Yenile", show=False),
        Binding("a", "ekle", "Proje ekle"),
        Binding("T", "tara", "Depo tara", show=False),
        Binding("x", "cikar", "Listeden çıkar", show=False),
        Binding("z", "arsivle", "Arşivle", show=False),
        Binding("b", "is_bekleyenler", "Yalnız iş bekleyenler", show=False),
        Binding("s", "sirala", "Sırala", show=False),
        Binding("f1", "rehber", "Rehber", show=False),
        Binding("1", "sekme('sekme-wt')", "Worktree", show=False),
        Binding("2", "sekme('sekme-dal')", "Dallar", show=False),
        Binding("3", "sekme('sekme-deg')", "Değişenler", show=False),
        Binding("4", "sekme('sekme-devir')", "Devir", show=False),
        Binding("5", "sekme('sekme-gecmis')", "Geçmiş", show=False),
        Binding("6", "sekme('sekme-skills')", "Skills", show=False),
        Binding("left_square_bracket", "sekme_kaydir(-1)", "Önceki sekme", show=False),
        Binding("right_square_bracket", "sekme_kaydir(1)", "Sonraki sekme", show=False),
    ]
    SEKMELER = ["sekme-wt", "sekme-dal", "sekme-deg", "sekme-devir", "sekme-gecmis", "sekme-skills"]

    def __init__(self, ayar=None, lazygit_calistir=None, baslat=None, aralik: int = 30,
                 git_arayuzu: str | None = None) -> None:
        super().__init__()
        self.ayar = ayar  # testlerde geçici ayar dosyası
        self.projeler: list[c.Proje] = []
        self.ozetler: dict[str, c.ProjeOzeti] = {}
        self.secili: str | None = None
        self.secili_wt: str | None = None
        self.ayrinti_imzasi: tuple | None = None  # dallar/geçmiş hangi duruma göre yüklendi
        self.bekleyen = 0  # süren özet okumaları
        self.son_yenileme = ""
        self.filtre = ""
        self.sadece_is = False
        self.sira = 0
        self.tum_sutunlar = False
        self.aralik = aralik
        self.lazygit_calistir = lazygit_calistir or self._lazygit_calistir
        self.baslat = baslat or e.baslat
        # Enter/g hangi git arayüzünü açsın: "lazygit" (varsayılan) ya da "pano" (PANO_GIT / --git)
        self.git_arayuzu = git_arayuzu or gi.tercih_edilen_arayuz()

    # --- düzen ---------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header()
        yield Input(placeholder="proje ara (ad ya da yol) · Enter: tamam · Esc: temizle", id="filtre")
        yield DataTable(id="projeler", cursor_type="row", zebra_stripes=True)
        with TabbedContent(id="ayrinti", initial="sekme-wt"):
            with TabPane("1 Worktree'ler", id="sekme-wt"):
                yield DataTable(id="worktreeler", cursor_type="row")
            with TabPane("2 Dallar", id="sekme-dal"):
                yield DataTable(id="dallar", cursor_type="row")
            with TabPane("3 Değişenler", id="sekme-deg"):
                with Horizontal():
                    yield DataTable(id="dosyalar", cursor_type="row")
                    with VerticalScroll(id="fark-kaydir"):
                        yield Static(id="fark")
            with TabPane("4 Devir", id="sekme-devir"):
                with VerticalScroll():
                    yield Static(id="devir")
            with TabPane("5 Geçmiş", id="sekme-gecmis"):
                with Horizontal():
                    yield DataTable(id="gecmis", cursor_type="row", show_header=False)
                    with VerticalScroll(id="commit-kaydir"):
                        yield Static(id="commit")
            with TabPane("6 Skills", id="sekme-skills"):
                yield SkillPaneli()
        yield Static(id="durum")
        yield Footer()

    def on_mount(self) -> None:
        self.sutunlari_kur()
        self.query_one("#worktreeler", DataTable).add_columns(
            "", "Worktree", "Dal", "Ne yapmalı?", "Değişen", "Uzak", "Ana dala göre", "Son değişiklik")
        self.query_one("#dallar", DataTable).add_columns(
            "Dal", "Son commit", "Ana dala göre", "Birleşmiş", "Uzak", "Konu")
        self.query_one("#dosyalar", DataTable).add_columns("Kod", "Dosya")
        self.query_one("#gecmis", DataTable).add_columns("Grafik", "Commit", "Yazar", "Ne zaman")
        self.query_one(TabbedContent).query_one(Tabs).can_focus = False  # Tab: projeler <-> sekmedeki tablo
        self.query_one("#filtre", Input).can_focus = False  # yalnızca / ile açılınca
        self.query_one("#projeler", DataTable).focus()
        self.action_yenile()
        if self.aralik > 0:
            self.set_interval(self.aralik, self.otomatik_yenile)

    def durum_yaz(self, metin: str) -> None:
        self.query_one("#durum", Static).update(Text(metin))

    # --- yükleme -------------------------------------------------------------

    def action_yenile(self) -> None:
        self.ayrinti_imzasi = None  # dallar ve geçmiş de yeniden okunsun
        self.yenile()

    def otomatik_yenile(self) -> None:
        if self.screen is not self.default_screen or self.bekleyen:  # açılır pencere ya da git ekranı
            return
        self.yenile()

    def yenile(self) -> None:
        try:
            self.projeler = c.projeleri_oku(self.ayar)
        except c.Hata as hata:
            self.notify(str(hata), severity="error")
            self.projeler = []
        adlar = {p.ad for p in self.projeler}
        self.ozetler = {a: o for a, o in self.ozetler.items() if a in adlar}
        if not self.projeler:
            yer = c.ayar_dosyasi() if self.ayar is None else self.ayar
            self.durum_yaz(f"Kayıtlı proje yok · a: ekle · T: klasörde depo tara · ?: rehber · ayar: {yer}")
        self.projeleri_ciz()
        self.bekleyen = len(self.projeler)
        for p in self.projeler:
            self.ozet_yukle(p)

    @work(thread=True)
    def ozet_yukle(self, proje: c.Proje) -> None:
        oz = c.proje_ozeti(proje)
        self.call_from_thread(self.ozet_geldi, oz)

    def ozet_geldi(self, oz: c.ProjeOzeti) -> None:
        self.bekleyen = max(0, self.bekleyen - 1)
        if not self.bekleyen:
            self.son_yenileme = datetime.now().strftime("%H:%M:%S")
        if not any(p.ad == oz.proje.ad for p in self.projeler):
            return
        self.ozetler[oz.proje.ad] = oz
        self.projeleri_ciz()
        if oz.proje.ad == self.secili:
            self.ayrinti_ciz()
        self.hedefi_yaz()

    # --- proje tablosu -------------------------------------------------------

    def gorunen_projeler(self) -> list[c.Proje]:
        liste = list(self.projeler)
        if self.filtre:
            f = self.filtre.lower()
            liste = [p for p in liste if f in p.ad.lower() or f in p.yol.lower()]
        if self.sadece_is:
            liste = [p for p in liste if (oz := self.ozetler.get(p.ad)) is None
                     or c.proje_onerileri(oz)[0].seviye >= c.IS]
        anahtar = SIRALAR[self.sira][0]
        if anahtar == "is":
            liste.sort(key=lambda p: -c.proje_onerileri(self.ozetler[p.ad])[0].seviye if p.ad in self.ozetler else 0)
        elif anahtar == "zaman":
            liste.sort(key=lambda p: (self.ozetler.get(p.ad) and self.ozetler[p.ad].son
                                      and self.ozetler[p.ad].son.tarih) or "", reverse=True)
        return liste

    def sutunlari_kur(self):
        tablo = self.query_one("#projeler", DataTable)
        tablo.clear(columns=True)
        tablo.add_columns("", "Proje", "Ne yapmalı?", "Dal", "Değişen")
        if self.tum_sutunlar:
            tablo.add_columns("Uzak", "Worktree", "Devir", "Son commit")

    def action_sutunlar(self):
        self.tum_sutunlar = not self.tum_sutunlar
        self.sutunlari_kur()
        self.projeleri_ciz()
        oz = self.secili_ozet()
        if oz and not oz.hata:
            self.devri_ciz(oz)
        self.hedefi_yaz()

    def action_islemler(self):
        oz = self.secili_ozet()
        islemler = []
        if oz and not oz.hata:
            islemler.extend([
                ("Git ekranını aç", "G", "git_ekrani"),
                ("Klasörde göster", "o", "ac('gezgin')"),
                ("Terminal aç", "t", "ac('terminal')"),
                ("VS Code ile aç", "c", "ac('vscode')"),
                ("Godot ile aç", "e", "ac('godot')"),
                ("Uzak bilgileri yenile", "f", "fetch"),
                ("Devir kur", "i", "devir_kur"),
                ("Birleşmiş dalları temizle", "k", "temizle"),
            ])
        islemler.extend([
            ("Proje ekle", "a", "ekle"), ("Depo tara", "T", "tara"),
            ("Tüm projeleri göster" if self.sadece_is else "Yalnız iş bekleyenler", "b", "is_bekleyenler"),
            ("Sıralamayı değiştir", "s", "sirala"),
            ("Sade görünüm" if self.tum_sutunlar else "Tüm sütunları göster", "F4", "sutunlar"),
            ("Yenile", "r", "yenile"), ("Rehber", "?", "rehber"),
        ])
        if self.secili:
            islemler.append(("Projeyi arşivle (a ile geri eklenir)", "z", "arsivle"))
            islemler.append(("Projeyi listeden çıkar", "x", "cikar"))
        def sec(eylem):
            if eylem:
                self.call_later(self.run_action, eylem)
        self.push_screen(IslemEkrani(self.secili or "Projeler", islemler), sec)

    def projeleri_ciz(self) -> None:
        tablo = self.query_one("#projeler", DataTable)
        tablo.clear()
        gorunen = self.gorunen_projeler()
        for p in gorunen:
            oz = self.ozetler.get(p.ad)
            if oz is None:
                tablo.add_row(Text("○", style="dim"), Text(p.ad), Text("okunuyor…", style="dim"), key=p.ad)
                continue
            oneriler = c.proje_onerileri(oz)
            if oz.hata:
                tablo.add_row(_nokta(c.SORUN), Text(p.ad), _oneri_metni(oneriler), key=p.ad)
                continue
            d = oz.durum
            kartlar = oz.devir.kartlar
            aktif = sum(1 for k in kartlar.values() if k.get("durum") in ("aktif", "beklemede"))
            devir = Text(f"{aktif}/{len(kartlar)}" if kartlar else "-")
            if oz.devir.toplam_okunmamis:
                devir.append(f" ✉{oz.devir.toplam_okunmamis}", style="cyan")
            if oz.devir.uyarilar:
                devir.append(" ÇAKIŞMA", style="bold red")
            degisen = Text(str(d.degisen), style="yellow" if d.degisen else "green")
            son = Text(f"{oz.son.konu} ", overflow="ellipsis") if oz.son else Text("-")
            if oz.son:
                son.append(c.devir.yas(oz.son.tarih), style="dim")
            ayrinti = [c.uzak_metni(d), str(len(oz.worktreeler)), devir, son] if self.tum_sutunlar else []
            tablo.add_row(_nokta(oneriler[0].seviye), Text(p.ad, style="bold"), _oneri_metni(oneriler),
                          d.dal or "(ayrık)", degisen, *ayrinti, key=p.ad)
        adlar = [p.ad for p in gorunen]
        if adlar:
            if self.secili not in adlar:
                self.secili = adlar[0]
                self.secili_wt = None
            tablo.move_cursor(row=adlar.index(self.secili))
        else:
            self.secili = None
            self.secili_wt = None
            self.ayrinti_ciz()

    @on(DataTable.RowHighlighted, "#projeler")
    def proje_secildi(self, olay: DataTable.RowHighlighted) -> None:
        ad = olay.row_key.value if olay.row_key else None
        if ad and ad != self.secili:
            self.secili = ad
            self.secili_wt = None
            self.ayrinti_imzasi = None
        self.ayrinti_ciz()

    @on(DataTable.RowSelected, "#projeler")
    def proje_enter(self, olay: DataTable.RowSelected) -> None:
        oz = self.ozetler.get(olay.row_key.value)
        if oz and oz.proje.yerel and not oz.hata:
            self.lazygit_ac(oz.proje.yerel)

    # --- ayrıntı -------------------------------------------------------------

    def secili_ozet(self) -> c.ProjeOzeti | None:
        return self.ozetler.get(self.secili) if self.secili else None

    def ayrinti_ciz(self) -> None:
        oz = self.secili_ozet()
        if self.query_one(TabbedContent).active == "sekme-skills":
            self.call_after_refresh(self.skill_hedefi)
        wt_tablo = self.query_one("#worktreeler", DataTable)
        wt_tablo.clear()
        if oz is None or oz.hata:
            for kimlik in ("#dallar", "#dosyalar", "#gecmis"):
                self.query_one(kimlik, DataTable).clear()
            self.query_one("#fark", Static).update("")
            self.query_one("#commit", Static).update("")
            self.query_one("#devir", Static).update(Text(oz.hata if oz else ""))
            return
        kok = oz.proje.yerel or ""
        unutulan = {k["yol"] for g in c.worktree_grupla([oz]) for k in g["kopyalar"] if k["uyari"]}
        sahipsiz = Text("kaydedilmemiş iş var, kimse çalışmıyor", style="yellow")
        for w in oz.worktreeler:
            ana_mi = c.ayni_yol(w.yol, kok)
            oneriler = c.worktree_onerileri(w, oz.ana, ana_mi)
            if ana_mi or not w.dal or w.dal == oz.ana:
                ana_ile = Text("(ana dal)" if w.dal == oz.ana else "-", style="dim")
            elif w.ana_birlesti:
                ana_ile = Text("girmiş", style="green")
            else:
                ana_ile = Text("?" if w.ana_onde is None else f"↑{w.ana_onde} ↓{w.ana_geride}")
            degisen = Text(str(w.durum.degisen), style="yellow" if w.durum.degisen else "green") if w.durum else "?"
            wt_tablo.add_row(_nokta(oneriler[0].seviye), Text(c.kisa_ad(w.yol, kok), style="bold" if ana_mi else ""),
                             w.dal or f"(ayrık {w.head[:8]})", sahipsiz if w.yol in unutulan else _oneri_metni(oneriler, 2), degisen, c.uzak_metni(w.durum),
                             ana_ile, c.devir.yas(w.son_zaman) if w.son_zaman else "-", key=w.yol)
        yollar = [w.yol for w in oz.worktreeler]
        if self.secili_wt not in yollar:
            self.secili_wt = next((y for y in yollar if c.ayni_yol(y, kok)), yollar[0] if yollar else None)
        if self.secili_wt in yollar:
            wt_tablo.move_cursor(row=yollar.index(self.secili_wt))
        self.hedefi_yaz()
        self.dosyalari_ciz()
        self.devri_ciz(oz)
        imza = (oz.proje.ad, tuple((w.yol, w.head) for w in oz.worktreeler))
        if imza != self.ayrinti_imzasi:  # yeni proje ya da yeni commit: dalları ve grafiği yeniden oku
            self.ayrinti_imzasi = imza
            self.dallar_yukle(oz.proje.ad, kok)
            self.gecmis_yukle(oz.proje.ad, kok)

    @on(DataTable.RowHighlighted, "#worktreeler")
    def wt_secildi(self, olay: DataTable.RowHighlighted) -> None:
        yol = olay.row_key.value if olay.row_key else None
        if yol and yol != self.secili_wt:
            self.secili_wt = yol
            self.hedefi_yaz()
            self.dosyalari_ciz()

    @on(DataTable.RowSelected, "#worktreeler")
    def wt_enter(self, olay: DataTable.RowSelected) -> None:
        self.lazygit_ac(olay.row_key.value)

    def hedef_yol(self) -> str | None:
        oz = self.secili_ozet()
        return self.secili_wt or (oz.proje.yerel if oz else None)

    def hedefi_yaz(self) -> None:
        if self.bekleyen:
            self.durum_yaz(f"⟳ {len(self.projeler) - self.bekleyen}/{len(self.projeler)} proje okundu…")
            return
        oz = self.secili_ozet()
        if not self.secili:
            self.durum_yaz("Proje yok · a Ekle · T Tara" if not self.projeler else
                           "Eşleşen proje yok" + (" · Esc Aramayı temizle" if self.filtre else "")
                           + (" · b Tümünü göster" if self.sadece_is else ""))
            return
        hedef = c.kisa_ad(self.secili_wt, oz.proje.yerel) if oz and oz.proje.yerel and self.secili_wt else "-"
        parcalar = [f"hedef: {oz.proje.ad if oz else '-'} / {hedef}"]
        if self.filtre:
            parcalar.append(f"arama: '{self.filtre}'")
        if self.sadece_is:
            parcalar.append("yalnız iş bekleyenler (b)")
        if self.sira:
            parcalar.append(SIRALAR[self.sira][1])
        if self.size.width >= 95:
            parcalar.append("Enter/g: " + ("pano git" if self.git_arayuzu == "pano" else "lazygit") + " · G: pano git")
        self.durum_yaz(" · ".join(parcalar))

    def secili_worktree(self) -> c.Worktree | None:
        oz = self.secili_ozet()
        if not oz:
            return None
        return next((w for w in oz.worktreeler if w.yol == self.secili_wt), None)

    def dosyalari_ciz(self) -> None:
        tablo = self.query_one("#dosyalar", DataTable)
        tablo.clear()
        self.query_one("#fark", Static).update("")
        w = self.secili_worktree()
        sekme = self.query_one(TabbedContent).get_tab("sekme-deg")
        if not w or not w.durum:
            sekme.label = "3 Değişenler"
            return
        for kod, yol in w.durum.dosyalar:
            renk = "red" if "U" in kod else "green" if kod == "??" else "yellow"
            tablo.add_row(Text(kod, style=renk), yol, key=f"{kod}\0{yol}")
        sekme.label = f"3 Değişenler ({len(w.durum.dosyalar)})"

    @on(DataTable.RowHighlighted, "#dosyalar")
    def dosya_secildi(self, olay: DataTable.RowHighlighted) -> None:
        w = self.secili_worktree()
        if not w or not olay.row_key or not olay.row_key.value:
            return
        kod, yol = olay.row_key.value.split("\0", 1)
        self.fark_yukle(w.yol, yol, kod)

    @work(thread=True, exclusive=True, group="fark")
    def fark_yukle(self, kok: str, yol: str, kod: str) -> None:
        try:
            metin = c.fark(kok, yol, kod)
        except c.Hata as hata:
            metin = f"(fark alınamadı: {hata})"
        self.call_from_thread(self.metni_yaz, "#fark", Syntax(metin, "diff", theme="ansi_dark", word_wrap=False))

    def metni_yaz(self, secici: str, icerik) -> None:
        for kutu in self.query(secici).results(Static):  # pano kapanırken kutu kalkmış olabilir
            kutu.update(icerik)

    # --- dallar --------------------------------------------------------------

    @work(thread=True, exclusive=True, group="dallar")
    def dallar_yukle(self, ad: str, kok: str) -> None:
        try:
            ana = c.ana_dal(kok)
            liste = c.dallar(kok, ana)
        except c.Hata as hata:
            self.call_from_thread(self.notify, f"dallar okunamadı: {hata}", severity="error")
            return
        self.call_from_thread(self.dallari_ciz, ad, ana, liste)

    def dallari_ciz(self, ad: str, ana: str, liste: list[c.Dal]) -> None:
        if ad != self.secili or not self.query("#dallar"):
            return
        tablo = self.query_one("#dallar", DataTable)
        imlec = tablo.cursor_row
        tablo.clear()
        for d in liste:
            if d.ad == ana:
                iliski, birlesti = Text("(ana dal)", style="dim"), ""
            else:
                iliski = "?" if d.onde is None else f"↑{d.onde} ↓{d.geride}"
                birlesti = Text("evet: silinebilir", style="green") if d.birlesti else Text("hayır", style="yellow")
            ad_metni = Text(("* " if d.gecerli else "  ") + d.ad, style="bold" if d.ad == ana else "")
            tarih = Text(_kisa_tarih(d.tarih) + "  ")
            tarih.append(c.devir.yas(d.tarih), style="dim")
            tablo.add_row(ad_metni, tarih, iliski, birlesti, d.upstream or Text("uzak yok", style="dim"), d.konu,
                          key=d.ad)
        if liste:
            tablo.move_cursor(row=min(imlec, len(liste) - 1))

    @on(DataTable.RowSelected, "#dallar")
    def dal_enter(self, olay: DataTable.RowSelected) -> None:
        oz = self.secili_ozet()
        if oz and oz.proje.yerel:
            self.lazygit_ac(oz.proje.yerel, panel="branch")

    # --- geçmiş (commit grafiği) ---------------------------------------------

    @work(thread=True, exclusive=True, group="gecmis")
    def gecmis_yukle(self, ad: str, kok: str) -> None:
        try:
            satirlar = gm.gecmis(kok)
        except c.Hata as hata:
            self.call_from_thread(self.notify, f"geçmiş okunamadı: {hata}", severity="error")
            return
        self.call_from_thread(self.gecmisi_ciz, ad, satirlar)

    def gecmisi_ciz(self, ad: str, satirlar: list[gm.GrafikSatiri]) -> None:
        if ad != self.secili or not self.query("#gecmis"):
            return
        tablo = self.query_one("#gecmis", DataTable)
        tablo.clear()
        self.query_one("#commit", Static).update(Text("Bir commit seç: ayrıntısı burada görünür.", style="dim"))
        for i, s in enumerate(satirlar):
            if s.commit_mi:
                konu = refler_metni(s.refler)
                konu.append(s.konu)
                tablo.add_row(grafik_metni(s), konu, Text(s.yazar, style="dim"),
                              Text(c.devir.yas(s.tarih), style="dim"), key=f"{s.oid}\0{i}")
            else:
                tablo.add_row(grafik_metni(s), "", "", "", key=f"\0{i}")
        commitler = sum(1 for s in satirlar if s.commit_mi)
        self.query_one(TabbedContent).get_tab("sekme-gecmis").label = f"5 Geçmiş ({commitler})"

    @on(DataTable.RowHighlighted, "#gecmis")
    def commit_secildi(self, olay: DataTable.RowHighlighted) -> None:
        oz = self.secili_ozet()
        oid = (olay.row_key.value or "").split("\0", 1)[0] if olay.row_key else ""
        if oz and oz.proje.yerel and oid:
            self.commit_yukle(oz.proje.yerel, oid)

    @work(thread=True, exclusive=True, group="commit")
    def commit_yukle(self, kok: str, oid: str) -> None:
        metin = gm.commit_ayrinti(kok, oid)
        self.call_from_thread(self.metni_yaz, "#commit", Text(metin))

    @on(DataTable.RowSelected, "#gecmis")
    def gecmis_enter(self, olay: DataTable.RowSelected) -> None:
        oz = self.secili_ozet()
        if oz and oz.proje.yerel:
            self.lazygit_ac(oz.proje.yerel, panel="log")

    # --- devir ---------------------------------------------------------------

    def devri_ciz(self, oz: c.ProjeOzeti) -> None:
        dv = oz.devir
        if not dv.kartlar and not dv.mesajlar:
            self.query_one("#devir", Static).update(Text("Bu depoda devir kaydı yok (.git/devir/). Asistanlar ilk 'devir kaydet' ile oluşturur."
                     + (" Önce devir dosyalarını kur: i" if oz.devir_eksik else "")))
            return
        t = Text()
        for u in dv.uyarilar:
            t.append(u + "\n", style="bold red")
        if dv.uyarilar:
            t.append("\n")
        sira = {"beklemede": 0, "aktif": 1}
        kartlar = sorted(dv.kartlar.items(), key=lambda item: sira.get(item[1].get("durum"), 2))
        for ad, k in kartlar:
            durum = k.get("durum", "?")
            t.append(f"● {ad}", style="bold " + {"aktif": "yellow", "beklemede": "cyan", "bitti": "green"}.get(durum, "dim"))
            t.append(f" · {durum} · {c.devir.yas(k.get('zaman'))}\n")
            if self.tum_sutunlar:
                for satir in c.devir.kart_metni(ad, k, kisa=False)[1:]:
                    t.append(satir + "\n")
            else:
                t.append("  " + (k.get("gorev") or "Görev belirtilmedi") + "\n")
                if durum in sira:
                    for alan, etiket in (("karar", "Karar"), ("sonraki", "Sıradaki adım")):
                        if k.get(alan):
                            t.append(f"  {etiket} · {k[alan]}\n")
                if k.get("devralan"):
                    t.append(f"  Devralan · {k['devralan']}\n")
            t.append("\n")
        if dv.mesajlar:
            t.append("Mesajlar (yeniden eskiye; okundu sayılmaz)\n", style="bold")
            mesajlar = dv.mesajlar if self.tum_sutunlar else dv.mesajlar[-5:]
            for m in reversed(mesajlar):
                t.append(f"  {c.devir.yas(m.get('zaman')):>12}  {m.get('kimden')} → {m.get('kime')}", style="dim")
                if m.get("yeni"):
                    t.append(f"  ✉ yeni: {', '.join(m['yeni'])}", style="cyan")
                t.append(f"\n    {m.get('metin', '')}\n")
            if len(mesajlar) < len(dv.mesajlar):
                t.append("\nF4 · Eski mesajları ve kart ayrıntılarını göster", style="dim")
        self.query_one("#devir", Static).update(t)

    # --- eylemler ------------------------------------------------------------

    def action_rehber(self) -> None:
        self.push_screen(RehberEkrani())

    def action_sekme(self, kimlik: str) -> None:
        self.query_one(TabbedContent).active = kimlik

    @on(TabbedContent.TabActivated, "#ayrinti")
    def skill_hedefi(self) -> None:
        etkin = self.query_one(TabbedContent).active
        self.sub_title = {"sekme-skills": "Skills", "sekme-devir": "Devir"}.get(etkin, "Pano")
        if self.query_one(TabbedContent).active == "sekme-skills":
            oz = self.secili_ozet()
            hedef = self.hedef_yol() if oz and not oz.hata else None
            self.query_one(SkillPaneli).hedef_degistir(hedef)

    def action_sekme_kaydir(self, yon: int) -> None:
        etkin = self.query_one(TabbedContent).active
        self.action_sekme(self.SEKMELER[(self.SEKMELER.index(etkin) + yon) % len(self.SEKMELER)])

    def action_lazygit(self) -> None:
        if hedef := self.hedef_yol():
            self.lazygit_ac(hedef)

    def _lazygit_calistir(self, argv: list[str], kok: str, ortam: dict[str, str]) -> None:
        with self.suspend():
            subprocess.run(argv, cwd=kok, env=ortam)

    def lazygit_ac(self, kok: str, panel: str | None = None) -> None:
        """Enter/g: tercih edilen git arayüzü. lazygit seçiliyken bulunamazsa pano'nun git ekranına düşer."""
        if self.git_arayuzu == "pano":
            self.git_ekrani_ac(kok, panel)
            return
        if not c.lazygit_yolu():
            self.notify("lazygit bulunamadı: pano'nun git ekranı açılıyor. Kurulum için ? → Sorun olursa.",
                        severity="warning", timeout=8)
            self.git_ekrani_ac(kok, panel)
            return
        try:
            argv, ortam = c.lazygit_komutu(kok, panel=panel)
        except c.Hata as hata:
            self.notify(str(hata), severity="error", timeout=15)
            return
        self.lazygit_calistir(argv, kok, ortam)
        self.action_yenile()

    def action_git_ekrani(self) -> None:
        if hedef := self.hedef_yol():
            self.git_ekrani_ac(hedef, self.panel_icin_sekme())

    def panel_icin_sekme(self) -> str | None:
        return {"sekme-dal": "branch", "sekme-gecmis": "log"}.get(self.query_one(TabbedContent).active)

    def git_ekrani_ac(self, kok: str, panel: str | None = None) -> None:
        oz = self.secili_ozet()
        baslik = f"{oz.proje.ad} / {c.kisa_ad(kok, oz.proje.yerel)}" if oz and oz.proje.yerel else kok
        self.push_screen(GitEkrani(kok, baslik, panel, self.baslat), lambda _: self.action_yenile())

    def check_action(self, action: str, parameters: tuple) -> bool | None:
        """Git ekranı açıkken pano'nun kendi tuşları (k, i, T, o...) arkadaki panoya işlemesin."""
        if isinstance(self.screen, GitEkrani) and action in self.PANO_EYLEMLERI:
            return False
        return super().check_action(action, parameters)

    def action_ac(self, nereye: str) -> None:
        hedef = self.hedef_yol()
        if not hedef:
            return
        kurucu = {"gezgin": e.gezgin_komutu, "vscode": e.vscode_komutu, "terminal": e.terminal_komutu,
                  "godot": e.godot_komutu}[nereye]
        try:
            self.baslat(kurucu(hedef))
        except c.Hata as hata:
            self.notify(str(hata), severity="error", timeout=10)
            return
        ad = {"gezgin": "dosya gezgininde", "vscode": "VS Code'da", "terminal": "yeni terminalde", "godot": "Godot'ta"}
        oz = self.secili_ozet()
        self.notify(f"{ad[nereye]} açılıyor: {c.kisa_ad(hedef, oz.proje.yerel) if oz and oz.proje.yerel else hedef}")

    def action_ara(self) -> None:
        kutu = self.query_one("#filtre", Input)
        kutu.add_class("acik")
        kutu.can_focus = True
        kutu.focus()

    @on(Input.Changed, "#filtre")
    def filtre_degisti(self, olay: Input.Changed) -> None:
        self.filtre = olay.value.strip()
        self.projeleri_ciz()
        self.hedefi_yaz()

    @on(Input.Submitted, "#filtre")
    def filtre_tamam(self) -> None:
        kutu = self.query_one("#filtre", Input)
        if not kutu.value.strip():
            kutu.remove_class("acik")
        kutu.can_focus = False
        self.query_one("#projeler", DataTable).focus()

    def on_key(self, olay) -> None:
        kutu = self.query_one("#filtre", Input)
        if olay.key == "escape" and kutu.has_class("acik"):
            kutu.value = ""
            kutu.remove_class("acik")
            kutu.can_focus = False
            self.query_one("#projeler", DataTable).focus()
            olay.stop()

    def action_is_bekleyenler(self) -> None:
        self.sadece_is = not self.sadece_is
        self.projeleri_ciz()
        self.hedefi_yaz()

    def action_sirala(self) -> None:
        self.sira = (self.sira + 1) % len(SIRALAR)
        self.projeleri_ciz()
        self.hedefi_yaz()
        self.notify(f"sıra: {SIRALAR[self.sira][1]}")

    @work(thread=True, exclusive=True, group="fetch")
    def action_fetch(self) -> None:
        oz = self.secili_ozet()
        if not oz or not oz.proje.yerel:
            return
        self.call_from_thread(self.notify, f"{oz.proje.ad}: uzak depolar okunuyor…")
        try:
            sonuc = e.fetch(oz.proje.yerel)
        except c.Hata as hata:
            self.call_from_thread(self.notify, str(hata), severity="error", timeout=15)
            return
        self.call_from_thread(self.notify, f"{oz.proje.ad}: {sonuc}")
        self.call_from_thread(self.action_yenile)

    # temizlik: adayları oku -> seçtir -> onaylat -> sil
    @work(thread=True, exclusive=True, group="temizlik")
    def action_temizle(self) -> None:
        oz = self.secili_ozet()
        if not oz or oz.hata or not oz.proje.yerel:
            return
        try:
            adaylar = e.temizlik_adaylari(oz)
        except c.Hata as hata:
            self.call_from_thread(self.notify, str(hata), severity="error")
            return
        self.call_from_thread(self.temizlik_sor, oz, adaylar)

    def temizlik_sor(self, oz: c.ProjeOzeti, adaylar: list[e.Aday]) -> None:
        def secildi(secilen: list[e.Aday] | None) -> None:
            if not secilen:
                return
            liste = "\n".join(f"  • {a.etiket}" for a in secilen)
            self.push_screen(OnayEkrani(f"Şunlar silinsin mi?\n{liste}\n\nBu işlem geri alınamaz.", "Sil (e)"),
                             lambda evet: evet and self.temizlik_yap(oz.proje.yerel, secilen))

        self.push_screen(TemizlikEkrani(oz.proje.ad, oz.ana, adaylar), secildi)

    @work(thread=True, exclusive=True, group="temizlik")
    def temizlik_yap(self, kok: str, secilen: list[e.Aday]) -> None:
        for a in secilen:
            try:
                self.call_from_thread(self.notify, e.temizle(kok, a))
            except c.Hata as hata:
                self.call_from_thread(self.notify, str(hata), severity="error", timeout=15)
        self.call_from_thread(self.action_yenile)

    def devir_yaz(self, p: c.Proje, kip: str = "yerel") -> None:
        """Projeye devir dosyalarını yazar (eksikse); sonucu bildirir. kip: 'yerel' | 'paylasilan'."""
        kok = p.yerel or p.yol
        yerel = kip != "paylasilan"
        try:
            if c.devir_eksikleri(kok, yerel):
                self.notify(f"{p.ad}: {c.devir_kur(kok, yerel)}", timeout=10)
            if sonuc := skill.varsayilani_kur(kok, self.ayar):
                self.notify(sonuc, timeout=10)
        except c.Hata as hata:
            self.notify(f"{p.ad}: kurulum hatası: {hata}", severity="error", timeout=10)

    def action_ekle(self) -> None:
        def sonuc(cevap: tuple[str, str] | None) -> None:
            if not cevap:
                return
            yol, devir_kur = cevap
            try:
                p = c.proje_ekle(yol, dosya=self.ayar)
            except c.DepoDegil as hata:
                self.depo_yap_sor(hata.yol, devir_kur)
                return
            except c.Hata as hata:
                self.notify(str(hata), severity="error", timeout=10)
                return
            self.eklendi(p, devir_kur)

        self.push_screen(EkleEkrani(), sonuc)

    def depo_yap_sor(self, yol: str, devir_kur: str) -> None:
        def sonuc(evet: bool | None) -> None:
            if not evet:
                return
            try:
                c.depo_yap(yol)
                p = c.proje_ekle(yol, dosya=self.ayar)
            except c.Hata as hata:
                self.notify(str(hata), severity="error", timeout=10)
                return
            self.notify(f"git deposu oluşturuldu: {yol} (dal main, henüz commit yok)")
            self.eklendi(p, devir_kur)

        self.push_screen(OnayEkrani(
            f"{yol} bir git deposu değil.\n\nBurada git deposu oluşturulsun mu? (git init -b main)\n"
            "Dosyalara dokunulmaz, commit atılmaz; ilk commit'i lazygit'te yaparsın.", "Depo yap (e)"), sonuc)

    def eklendi(self, p: c.Proje, devir_kur: str) -> None:
        self.secili = p.ad
        self.notify(f"eklendi: {p.ad}")
        if devir_kur:
            self.devir_yaz(p, devir_kur)
        self.action_yenile()

    def action_tara(self) -> None:
        def sonuc(cevap: tuple[list[str], str] | None) -> None:
            yollar, devir_kur = cevap or ([], "")
            eklenen = []
            for yol in yollar:
                try:
                    p = c.proje_ekle(yol, dosya=self.ayar)
                except c.Hata as hata:
                    self.notify(str(hata), severity="warning", timeout=8)
                    continue
                eklenen.append(p.ad)
                if devir_kur:
                    self.devir_yaz(p, devir_kur)
            if eklenen:
                self.notify("eklendi: " + ", ".join(eklenen))
                self.action_yenile()

        kayitli = [p.yerel or p.yol for p in self.projeler]
        self.push_screen(TaramaEkrani(kayitli), sonuc)

    def action_devir_kur(self) -> None:
        oz = self.secili_ozet()
        if not oz or oz.hata or not oz.proje.yerel:
            return
        eksik = c.devir_eksikleri(oz.proje.yerel)
        if not eksik:
            self.notify(f"{oz.proje.ad}: devir dosyaları zaten kurulu")
            return

        def sonuc(evet: bool | None) -> None:
            if evet:
                self.devir_yaz(oz.proje)
                self.action_yenile()

        self.push_screen(OnayEkrani(
            f"{oz.proje.ad} ana klasörüne devir kurulsun mu?\nEksik: {', '.join(eksik)}\n\n"
            "Eksik PROJECT_LOG.md ve PROJECT_ARCHITECTURE.md oluşturulur. Mevcut belgeler korunur. "
            "Yerel araç, iki skill ve yönergeler "
            ".git/info/exclude ile git dışı bırakılır (push'lanmaz; .gitignore'a dokunulmaz). Depoda paylaşılan "
            "CLAUDE.md'ye dokunulmaz, blok CLAUDE.local.md'ye yazılır. Commit'lenecek kurulum için: "
            "pano ekle --paylasilan", "Kur (e)"), sonuc)

    def action_arsivle(self) -> None:
        oz = self.secili_ozet()
        if not oz:
            return
        try:
            c.proje_arsivle(oz.proje.yol, dosya=self.ayar)
        except c.Hata as hata:
            self.notify(str(hata), severity="error")
            return
        self.secili = None
        self.notify(f"arşivlendi: {oz.proje.ad} · geri getirmek için: pano arsivden \"{oz.proje.ad}\"", timeout=10)
        self.action_yenile()

    def action_cikar(self) -> None:
        oz = self.secili_ozet()
        ad = self.secili
        if not ad:
            return

        def sonuc(evet: bool | None) -> None:
            if not evet:
                return
            try:
                c.proje_cikar(ad, dosya=self.ayar)
            except c.Hata as hata:
                self.notify(str(hata), severity="error")
                return
            self.secili = None
            self.notify(f"listeden çıkarıldı: {ad} (dosyalara dokunulmadı)")
            self.action_yenile()

        yol = oz.proje.yol if oz else ad
        self.push_screen(OnayEkrani(f"'{ad}' ({yol}) listeden çıkarılsın mı? Depo ve dosyalar silinmez."), sonuc)


PanoUygulamasi.PANO_EYLEMLERI = {b.action.split("(")[0] for b in PanoUygulamasi.BINDINGS} - {"quit"}
