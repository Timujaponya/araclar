"""
bakim'in Textual arayüzü: solda araçlar, sağda seçili aracın eylemleri, altta çıktı.

Eklentiler değişmez: eylemler yine `print`, `b.sec`, `b.onay`, `b.sor` kullanır. Eylem ayrı bir iş parçacığında
çalışır; çıktısı alttaki panele akar, seçim/onay/girdi istekleri açılır pencereye dönüşür ve eylem kullanıcı
cevap verene kadar bekler.
"""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ortak_menu import AracApp

import contextlib
import threading

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Footer, Header, Input, Label, OptionList, RichLog, SelectionList, Static
from textual.widgets.option_list import Option

import merkez as m


# --- açılır pencereler ---------------------------------------------------------------

class SecimEkrani(ModalScreen[list[int]]):
    BINDINGS = [Binding("escape", "vazgec", "Vazgeç"), Binding("a", "hepsi", "Hepsi"),
                Binding("enter", "tamam", "Uygula", priority=True)]
    DEFAULT_CSS = """
    SecimEkrani { align: center middle; }
    #kutu { width: 90%; max-width: 140; height: auto; max-height: 90%; border: thick $accent; padding: 1 2;
            background: $surface; }
    #secim { height: auto; max-height: 30; }
    #dugmeler { height: auto; margin-top: 1; }
    #dugmeler Button { margin-right: 2; }
    """

    def __init__(self, soru: str, ogeler: list[str]):
        super().__init__()
        self.soru, self.ogeler = soru, ogeler

    def compose(self) -> ComposeResult:
        with Vertical(id="kutu"):
            yield Label(Text(self.soru, style="bold"))
            yield Label(Text("boşluk: işaretle · a: hepsi · Enter: uygula · Esc: vazgeç", style="dim"))
            yield SelectionList[int](*[(Text(o), i) for i, o in enumerate(self.ogeler)], id="secim")
            with Horizontal(id="dugmeler"):
                yield Button("Uygula", variant="primary", id="tamam")
                yield Button("Hepsini seç", id="hepsi")
                yield Button("Vazgeç", id="vazgec")

    def on_mount(self) -> None:
        self.query_one(SelectionList).focus()

    def action_hepsi(self) -> None:
        self.query_one(SelectionList).select_all()

    def action_tamam(self) -> None:
        self.dismiss(sorted(self.query_one(SelectionList).selected))

    def action_vazgec(self) -> None:
        self.dismiss([])

    @on(Button.Pressed)
    def _dugme(self, olay: Button.Pressed) -> None:
        {"tamam": self.action_tamam, "hepsi": self.action_hepsi, "vazgec": self.action_vazgec}[olay.button.id]()


class OnayEkrani(ModalScreen[bool]):
    BINDINGS = [Binding("e", "evet", "Evet"), Binding("y", "evet", show=False),
                Binding("h", "hayir", "Hayır"), Binding("escape", "hayir", show=False)]
    DEFAULT_CSS = """
    OnayEkrani { align: center middle; }
    #kutu { width: 80; height: auto; border: thick $warning; padding: 1 2; background: $surface; }
    #dugmeler { height: auto; margin-top: 1; }
    #dugmeler Button { margin-right: 2; }
    """

    def __init__(self, soru: str):
        super().__init__()
        self.soru = soru

    def compose(self) -> ComposeResult:
        with Vertical(id="kutu"):
            yield Label(Text(self.soru))
            with Horizontal(id="dugmeler"):
                yield Button("Evet (e)", variant="warning", id="evet")
                yield Button("Hayır (h)", variant="primary", id="hayir")

    def on_mount(self) -> None:
        self.query_one("#hayir", Button).focus()

    def action_evet(self) -> None:
        self.dismiss(True)

    def action_hayir(self) -> None:
        self.dismiss(False)

    @on(Button.Pressed)
    def _dugme(self, olay: Button.Pressed) -> None:
        self.dismiss(olay.button.id == "evet")


class GirdiEkrani(ModalScreen[str]):
    BINDINGS = [Binding("escape", "vazgec", "Vazgeç")]
    DEFAULT_CSS = """
    GirdiEkrani { align: center middle; }
    #kutu { width: 80; height: auto; border: thick $accent; padding: 1 2; background: $surface; }
    """

    def __init__(self, soru: str):
        super().__init__()
        self.soru = soru

    def compose(self) -> ComposeResult:
        with Vertical(id="kutu"):
            yield Label(Text(self.soru))
            yield Input(placeholder="Enter: tamam · Esc: boş bırak")

    def on_mount(self) -> None:
        self.query_one(Input).focus()

    @on(Input.Submitted)
    def _gir(self, olay: Input.Submitted) -> None:
        self.dismiss(olay.value)

    def action_vazgec(self) -> None:
        self.dismiss("")


# --- eylemlerle köprü ------------------------------------------------------------------

class ArayuzBaglami(m.Baglam):
    """Eylemin iş parçacığından çağrılır; açılır pencereyi ana döngüde açar, cevabı bekler."""

    def __init__(self, app: "BakimApp", evet: bool = False):
        super().__init__(evet=evet, args=[], etkilesimli=True)
        self.app = app

    def _pencere(self, ekran):
        olay = threading.Event()
        kutu: dict = {}

        def geri(sonuc):
            kutu["sonuc"] = sonuc
            olay.set()

        self.app.call_from_thread(self.app.push_screen, ekran, geri)
        olay.wait()
        return kutu.get("sonuc")

    def baslik(self, metin: str) -> None:
        self.app.call_from_thread(self.app.yaz, Text(f"\n── {metin} ──", style="bold cyan"))

    def sor(self, soru: str) -> str:
        return self._pencere(GirdiEkrani(soru.strip())) or ""

    def onay(self, soru: str) -> bool:
        if self.evet:
            return True
        return bool(self._pencere(OnayEkrani(soru)))

    def sec(self, ogeler: list[str], soru: str = "Hangileri?") -> list[int]:
        if not ogeler:
            return []
        for o in ogeler:  # çıktıda da görünsün
            print(f"  · {o}")
        if self.evet:
            return list(range(len(ogeler)))
        secilen = self._pencere(SecimEkrani(soru, ogeler)) or []
        print(f"  seçilen: {len(secilen)} / {len(ogeler)}")
        return secilen


class _PaneleYaz:
    """print() çıktısını satır satır çıktı paneline aktarır."""

    def __init__(self, app: "BakimApp"):
        self.app, self.tampon = app, ""

    def write(self, s: str) -> int:
        self.tampon += s
        while "\n" in self.tampon:
            satir, self.tampon = self.tampon.split("\n", 1)
            self.app.call_from_thread(self.app.yaz, Text(satir))
        return len(s)

    def flush(self) -> None:
        if self.tampon:
            self.app.call_from_thread(self.app.yaz, Text(self.tampon))
            self.tampon = ""


# --- uygulama ---------------------------------------------------------------------------

class BakimApp(AracApp):

    SUB_TITLE = "Bakım ve temizlik"
    CSS = """
    #ust { height: 3fr; }
    #araclar { width: 32%; height: 100%; border: round #426580; }
    #eylemler { height: 1fr; }
    #sag { border: round #426580; }
    #aciklama { height: auto; max-height: 4; padding: 0 1; }
    #ust.dar #araclar { width: 24%; }
    #ust.dar #aciklama { max-height: 2; }

    #cikti { height: 2fr; border: round $secondary; }
    #durum { height: 1; background: $boost; padding: 0 1; }
    """
    BINDINGS = [
        Binding("q", "cik", "Çık"),
        Binding("d", "hepsi('durum')", "Tüm raporlar"),
        Binding("t", "hepsi('temizle')", "Tümünü temizle"),
        Binding("c", "temizle_cikti", "Çıktıyı sil", show=False),
        Binding("y", "yenile", "Yenile", show=False),
        Binding("escape", "geri", "Geri"),
        Binding("tab", "focus_next", "Odak", show=False),
    ]

    def __init__(self, kesif: m.Kesif | None = None):
        super().__init__()
        self.kesif = kesif or m.kesfet()
        self.calisiyor = False
        self.secili: m.Arac | None = None

    # düzen
    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="ust"):
            yield OptionList(id="araclar")
            with Vertical(id="sag"):
                yield Static(id="aciklama")
                yield OptionList(id="eylemler")
        yield RichLog(id="cikti", wrap=True, highlight=False, markup=False)
        yield Static(id="durum")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#araclar", OptionList).border_title = "Araçlar"
        self.query_one("#sag").border_title = "Eylemler"
        self.query_one("#cikti", RichLog).border_title = "Çıktı"
        self.araclari_doldur()
        self.durum_yaz("Araç seç · Enter ile işlemlere geç")
        for h in self.kesif.hatalar:
            self.yaz(Text(f"! eklenti yüklenemedi: {h}", style="red"))

    def on_resize(self, olay):
        self.query_one("#ust").set_class(olay.size.width < 95, "dar")

    def action_cik(self):
        self.action_ana_menu()

    def action_geri(self):
        if self.focused is self.query_one("#araclar"):
            self.action_cik()
        else:
            self.query_one("#araclar").focus()
            if not self.calisiyor:
                self.durum_yaz("Araç seç · Enter ile işlemlere geç")

    def araclari_doldur(self) -> None:
        liste = self.query_one("#araclar", OptionList)
        liste.clear_options()
        for a in self.kesif.acik():
            engel = a.engel()
            etiket = Text(a.baslik, style="bold" if not engel else "dim")
            if engel:
                etiket.append(" · Kapalı")
            liste.add_option(Option(etiket, id=a.ad))
        if liste.option_count:
            liste.highlighted = 0
            self.arac_goster(self.kesif.acik()[0])
        liste.focus()

    def arac_goster(self, arac: m.Arac) -> None:
        self.secili = arac
        self.query_one("#sag").border_title = arac.baslik
        aciklama = Text(arac.aciklama or "")
        if engel := arac.engel():
            aciklama = Text(f"Kullanılamıyor · {engel}", style="red")
        self.query_one("#aciklama", Static).update(aciklama)
        eylemler = self.query_one("#eylemler", OptionList)
        eylemler.clear_options()
        genislik = max((len(e.ad) for e in arac.eylemler), default=8) + 2
        for e in arac.eylemler:
            etki = "Terminal" if e.yalniz_komut else "Değiştirir" if e.yazar else "Salt okuma"
            satir = Text(f"{etki:12}", style="yellow" if e.yazar else "green")
            satir.append(f"{e.ad:<{genislik}}", style="bold")
            satir.append(e.aciklama)
            if e.yalniz_komut:
                satir.append(f"  (komut satırından: bakim {arac.ad} {e.ad})", style="dim")
            eylemler.add_option(Option(satir, id=e.ad))
        if eylemler.option_count:
            eylemler.highlighted = 0

    # olaylar
    @on(OptionList.OptionHighlighted, "#araclar")
    def _arac_degisti(self, olay: OptionList.OptionHighlighted) -> None:
        if olay.option.id in self.kesif.araclar:
            self.arac_goster(self.kesif.araclar[olay.option.id])

    @on(OptionList.OptionSelected, "#araclar")
    def _arac_secildi(self, olay: OptionList.OptionSelected) -> None:
        self.query_one("#eylemler", OptionList).focus()
        if not self.calisiyor:
            self.durum_yaz("Enter ile çalıştır · Esc ile araçlara dön")

    @on(OptionList.OptionSelected, "#eylemler")
    def _eylem_secildi(self, olay: OptionList.OptionSelected) -> None:
        arac = self.secili
        if arac and (e := arac.eylem(olay.option.id)):
            self.calistir(f"{arac.ad} {e.ad}", lambda b: m.eylem_calistir(arac, e, b), e)

    # çalıştırma
    def calistir(self, ad: str, is_: "callable", eylem: m.Eylem | None = None) -> None:
        if self.calisiyor:
            self.notify("Bir eylem zaten çalışıyor; bitmesini bekle.", severity="warning")
            return
        if eylem is not None and eylem.yalniz_komut:
            self.yaz(Text(f"{ad}: bu eylem arayüzden çalışmaz; terminalde: bakim {ad}", style="yellow"))
            return
        self.calisiyor = True
        self.durum_yaz(f"çalışıyor: {ad} …")
        self.yaz(Text(f"\n▶ {ad}", style="bold"))

        def is_parcacigi() -> None:
            b = ArayuzBaglami(self)
            yazici = _PaneleYaz(self)
            kod = 1
            try:
                with contextlib.redirect_stdout(yazici), contextlib.redirect_stderr(yazici):
                    kod = is_(b)
            except Exception as e:  # noqa: BLE001
                self.call_from_thread(self.yaz, Text(f"hata: {e}", style="red"))
            finally:
                yazici.flush()
                self.call_from_thread(self.bitti, ad, kod)

        self.run_worker(is_parcacigi, thread=True, exclusive=True, name=ad)

    def bitti(self, ad: str, kod: int | None) -> None:
        self.calisiyor = False
        tamam = not kod
        self.yaz(Text(f"■ {ad}: {'bitti' if tamam else f'hata kodu {kod}'}", style="green" if tamam else "red"))
        self.durum_yaz(f"son: {ad} · {'tamam' if tamam else 'hata'}")

    def action_hepsi(self, eylem_adi: str) -> None:
        self.calistir(f"{eylem_adi} (bütün araçlar)", lambda b: m.hepsinde_calistir(self.kesif, eylem_adi, b))

    def action_temizle_cikti(self) -> None:
        self.query_one("#cikti", RichLog).clear()

    def action_yenile(self) -> None:
        if self.calisiyor:
            self.notify("Eylem bitince yenile.", severity="warning")
            return
        self.kesif = m.kesfet()
        self.araclari_doldur()
        self.notify(f"{len(self.kesif.acik())} araç yüklendi")

    # yardımcılar
    def yaz(self, metin: Text) -> None:
        self.query_one("#cikti", RichLog).write(metin)

    def durum_yaz(self, metin: str) -> None:
        self.query_one("#durum", Static).update(Text(metin))


def calistir() -> int:
    BakimApp().run()
    return 0
