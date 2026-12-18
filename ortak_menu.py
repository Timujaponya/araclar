"""Araçlar için ortak terminal görünümü ve gezinme."""
from pathlib import Path

from textual import on, work
from textual.screen import ModalScreen
from textual.worker import get_current_worker
from textual.app import App
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Footer, Header, MarkdownViewer, OptionList, Static
from textual.widgets import SelectionList


def menu_ayari():
    from pano import cekirdek as c
    return c.ayar_dosyasi().parent / "araclar-gizli.txt"


class MenuDuzeni(ModalScreen):
    DEFAULT_CSS = """
    MenuDuzeni { align: center middle; background: #000000 45%; }
    MenuDuzeni Vertical { width: 46; max-width: 100%; height: 15; max-height: 100%;
                          background: #152332; padding: 1 2; }
    MenuDuzeni Button { width: 100%; }
    """
    BINDINGS = [("escape", "iptal", "Vazgeç"), ("ctrl+s", "kaydet", "Kaydet")]

    def compose(self):
        with Vertical():
            yield Static("Görünür araçlar · Boşluk ile seç")
            yield SelectionList(*[(v[0], v[2], k in self.app.tuslar)
                                  for k, v in self.app.secenekler.items()])
            yield Button("Kaydet  Ctrl+S", variant="primary")

    def action_iptal(self):
        self.dismiss(None)

    @on(Button.Pressed)
    def action_kaydet(self):
        from pano import cekirdek as c
        secili = self.query_one(SelectionList).selected
        if not secili:
            self.notify("En az bir araç seç.", severity="warning")
            return
        gizli = [v[2] for v in self.app.secenekler.values() if v[2] not in secili]
        try:
            c.devir.yaz_atomik(menu_ayari(), "\n".join(gizli))
        except OSError as hata:
            self.notify(str(hata), severity="error")
            return
        self.dismiss(gizli)


class AracSecimi(ModalScreen):
    DEFAULT_CSS = """
    AracSecimi { align: left middle; background: #000000 45%; }
    AracSecimi OptionList { width: 32; max-width: 100%; height: auto; padding: 1; }
    """
    BINDINGS = [("escape", "iptal", "Vazgeç")]

    def compose(self):
        yield OptionList(*(f"{k}   {v[0]}" for k, v in self.app.araclar.items()))

    def on_mount(self):
        self.query_one(OptionList).highlighted = list(self.app.araclar).index(str(self.app.bolum_no))

    def action_iptal(self):
        self.dismiss(None)

    def on_key(self, olay):
        if olay.key in self.app.araclar:
            olay.stop()
            self.dismiss(int(olay.key))

    @on(OptionList.OptionSelected)
    def sec(self, olay):
        self.dismiss(int(list(self.app.araclar)[olay.option_index]))


class AracApp(App):
    araclar = None
    bolum_no = 0
    TITLE = "ARAÇLAR"
    CSS = """
    Screen { background: #101923; color: #e0eaf2; }
    Header, Footer { background: #203449; color: #e0eaf2; }
    HeaderTitle { color: #72e4cc; text-style: bold; }
    FooterKey .footer-key--key { color: #72e4cc; }
    OptionList, DataTable, RichLog, MarkdownViewer { background: #152332; }
    OptionList:focus, Input:focus, TextArea:focus { border: round #59d4bd; }
    OptionList:focus > .option-list--option-highlighted,
    DataTable:focus > .datatable--cursor { background: #235867; color: white; text-style: bold; }
    Tab.-active { color: #72e4cc; text-style: bold; }
    Button.-primary { background: #196456; color: white; }
    #durum { background: #192b3a; color: #bbcedd; }
    """
    BINDINGS = [Binding("f9", "arac_sec", "Araçlar", priority=True),
                Binding("f10", "ana_menu", "Ana menü", priority=True)]

    def check_action(self, action, parameters):
        if action in ("ana_menu", "arac_sec"):
            return bool(self.araclar) and not self.screen.is_modal
        return super().check_action(action, parameters)

    def action_arac_sec(self):
        if getattr(self, "calisiyor", False):
            self.notify("İşlem sürüyor. Bitmesini bekle.", severity="warning")
            return
        def gec(no):
            if no and no != self.bolum_no:
                self.exit(no)
        self.push_screen(AracSecimi(), gec)

    def action_ana_menu(self):
        if getattr(self, "calisiyor", False):
            self.notify("İşlem sürüyor. Bitmesini bekle.", severity="warning")
            return
        self.exit()


class Rehber(AracApp):
    SUB_TITLE = "Rehber"
    BINDINGS = [("q", "quit", "Geri"), ("escape", "quit", "Geri")]

    def compose(self):
        yield Header()
        yield MarkdownViewer(Path(__file__).with_name("REHBER.md").read_text("utf-8"))
        yield Footer()


def genel_bakis(iptal=lambda: False):
    from pano import cekirdek as c
    try:
        projeler = c.projeleri_oku()
    except c.Hata as hata:
        return str(hata)
    if not projeler:
        return "Henüz proje yok. Pano’yu açıp a ile ilk projeni ekle."
    aktif = bekleyen = 0
    dikkat, temiz = [], []
    for proje in projeler:
        if iptal():
            return ""
        try:
            if not proje.yerel:
                raise c.Hata("Erişilemiyor")
            devir = c.devir_oku(proje.yerel)
            durumlar = [k.get("durum") for k in devir.kartlar.values()]
            aktif += durumlar.count("aktif")
            bekleyen += durumlar.count("beklemede")
            neden = []
            if devir.uyarilar:
                neden.append("Alan çakışması")
            if "beklemede" in durumlar:
                neden.append("Devir bekliyor")
            if sayi := c.durum_oku(proje.yerel).degisen:
                neden.append(f"{sayi} değişiklik")
            if neden:
                dikkat.append(proje.ad + "  ·  " + ", ".join(neden))
            else:
                temiz.append(proje.ad)
        except (OSError, ValueError, c.Hata):
            dikkat.append(proje.ad + "  ·  Okunamadı")
    satirlar = dikkat or temiz
    baslik = "Dikkat gerekenler" if dikkat else "Kayıtlı projeler"
    return (f"{len(projeler)} proje   ·   {aktif} aktif kart   ·   {bekleyen} bekleyen\n\n"
            + baslik + "\n" + "\n".join(satirlar[:3])
            + (f"\n+{len(satirlar)-3} diğer" if len(satirlar) > 3 else ""))


class AnaMenu(AracApp):
    SUB_TITLE = "Ana menü"
    CSS = """
    AnaMenu Screen { align: center middle; }
    #merkez { height: auto; max-height: 100%; width: 96%; max-width: 100; }
    #bolumler { height: 22; max-height: 100%; }
    #liste { width: 2fr; height: 100%; border: round #426580; padding: 1; }
    #liste > .option-list--option { padding: 0 1 1 1; }
    #liste.dar { padding: 0; }
    #liste.dar > .option-list--option { padding: 0 1; }
    #bilgi { width: 3fr; background: #152332; margin-left: 1; padding: 1 2; }
    #genel { height: 9; color: #bbcedd; }
    #genel-baslik { height: 2; text-style: bold; color: #72e4cc; }
    #ad { text-style: bold; color: #72e4cc; height: 2; }
    #ozet { height: 1fr; }
    #baslat { width: 100%; }
    #ipucu { color: #a6bdcf; height: auto; padding: 0 1; }
    """
    BINDINGS = [
        Binding("f2", "duzenle", "Menüyü düzenle"),
        Binding("r", "yenile", "Yenile"),
        Binding("q", "quit", "Çık"), Binding("escape", "quit", "Çık", show=False),
        Binding("0", "quit", "Çık", show=False)]

    def __init__(self, secenekler, son=1):
        super().__init__()
        self.secenekler = secenekler
        self.son = son
        try:
            gizli = menu_ayari().read_text("utf-8").splitlines()
        except (OSError, UnicodeError):
            gizli = []
        self.tuslar = self.gorunen(gizli)

    def gorunen(self, gizli):
        return [k for k, v in self.secenekler.items() if v[2] not in gizli] or list(self.secenekler)

    def action_duzenle(self):
        def uygula(gizli):
            if gizli is None:
                return
            liste = self.query_one(OptionList)
            self.tuslar = self.gorunen(gizli)
            liste.clear_options()
            liste.add_options([f"{k}   {self.secenekler[k][0]}" for k in self.tuslar])
            liste.highlighted = 0
            self.goster(0)
        self.push_screen(MenuDuzeni(), uygula)

    def compose(self):
        yield Header()
        with Vertical(id="merkez"):
            with Horizontal(id="bolumler"):
                yield OptionList(*(f"{k}   {self.secenekler[k][0]}" for k in self.tuslar), id="liste")
                with Vertical(id="bilgi"):
                    yield Static("Genel bakış", id="genel-baslik")
                    yield Static("Projeler okunuyor…", id="genel", markup=False)
                    yield Static(id="ad")
                    yield Static(id="ozet")
                    yield Button("Aç", variant="primary", id="baslat")
            yield Static("↑ ↓  Seç    Enter  Aç    F9  Araç değiştir    F10  Ana menü", id="ipucu")
        yield Footer()

    def on_mount(self):
        liste = self.query_one(OptionList)
        liste.border_title = "Araçlar"
        liste.highlighted = self.tuslar.index(str(self.son)) if str(self.son) in self.tuslar else 0
        liste.focus()
        self.goster(liste.highlighted)
        self.action_yenile()

    def on_key(self, olay):
        if self.screen is self.default_screen and olay.key in self.tuslar:
            self.action_sec(int(olay.key))

    @work(thread=True, exclusive=True)
    def action_yenile(self):
        isci = get_current_worker()
        metin = genel_bakis(lambda: isci.is_cancelled)
        if not isci.is_cancelled:
            self.call_from_thread(self.ozeti_goster, metin)

    def ozeti_goster(self, metin):
        if self.query("#genel"):
            self.query_one("#genel", Static).update(metin)

    def on_resize(self, olay):
        self.query_one("#bilgi").display = olay.size.width >= 65 and olay.size.height >= 16
        for kimlik in ("#genel", "#genel-baslik"):
            self.query_one(kimlik).display = olay.size.height >= 24
        self.query_one("#liste").set_class(not self.query_one("#bilgi").display, "dar")

    def goster(self, i):
        ad, bilgi, _ = self.secenekler[self.tuslar[i]]
        self.query_one("#ad", Static).update(ad)
        self.query_one("#ozet", Static).update(bilgi)
        self.query_one(Button).label = ad + "  →"

    @on(OptionList.OptionHighlighted)
    def vurgula(self, olay):
        self.goster(olay.option_index)

    @on(OptionList.OptionSelected)
    @on(Button.Pressed, "#baslat")
    def baslat(self):
        self.action_sec(int(self.tuslar[self.query_one(OptionList).highlighted]))

    def action_sec(self, i):
        self.exit(i)
