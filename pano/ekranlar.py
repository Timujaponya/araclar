"""pano'nun açılır pencereleri: proje ekleme, onay, metin girişi, rehber, depo tarama, temizlik."""
from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Label, MarkdownViewer, OptionList, SelectionList, Static

import cekirdek as c
import eylemler as e

CSS = """
EkleEkrani, OnayEkrani, GirdiEkrani, RehberEkrani, TaramaEkrani, TemizlikEkrani { align: center middle; }
#rehber-kutu { width: 95%; height: 95%; border: thick $primary; background: $surface; }
.alt-not { height: auto; padding: 0 1; color: $text-muted; }
.kutu { width: 85%; max-width: 120; height: auto; max-height: 90%; padding: 1 2; border: thick $primary;
        background: $surface; }
.kutu Label, .kutu Static { width: 100%; }
.kutu SelectionList { height: auto; max-height: 20; margin-top: 1; }
.kutu .liste-bos { color: $text-muted; margin-top: 1; }
.dugmeler { height: auto; margin-top: 1; }
.dugmeler Button { margin-right: 2; }
"""


DEVIR_KUTUSU = "Devir, proje günlüğü ve mimariyi kur (mevcut belgeler korunur)"
YEREL_KUTUSU = ("  yalnızca bu bilgisayarda: git dışı bırak, push'lanmasın (.git/info/exclude; "
                "paylaşılan CLAUDE.md/AGENTS.md'ye dokunmaz)")


def devir_kutulari() -> ComposeResult:
    yield Checkbox(DEVIR_KUTUSU, value=True, id="devir")
    yield Checkbox(YEREL_KUTUSU, value=True, id="yerel")


def devir_kipi(ekran: ModalScreen) -> str:
    """'' (kurma), 'yerel' (yalnızca bu bilgisayar) ya da 'paylasilan' (commit'lenecek)."""
    if not ekran.query_one("#devir", Checkbox).value:
        return ""
    return "yerel" if ekran.query_one("#yerel", Checkbox).value else "paylasilan"


class IslemEkrani(ModalScreen):
    """Pano komutlarını etiket ve kısayolla bul."""
    DEFAULT_CSS = """
    IslemEkrani { align: center middle; }
    IslemEkrani Vertical { width: 64; max-width: 96%; height: 22; max-height: 95%;
                          padding: 1 2; background: #152332; }
    IslemEkrani OptionList { height: 1fr; }
    """
    BINDINGS = [("escape", "kapat", "Vazgeç")]

    def __init__(self, hedef, islemler):
        super().__init__()
        self.hedef = hedef
        self.islemler = self.gorunen = islemler

    def compose(self):
        with Vertical():
            yield Static(Text(self.hedef, style="bold"))
            yield Input(placeholder="İşlem ara", id="islem-ara")
            yield OptionList()
            yield Static("↑ ↓ Seç   Enter Uygula   Esc Vazgeç")

    def on_mount(self):
        self.filtrele()
        self.query_one(Input).focus()

    @on(Input.Changed)
    def filtrele(self):
        sorgu = self.query_one(Input).value.lower().replace("i̇", "i").strip()
        self.gorunen = [i for i in self.islemler if sorgu in i[0].lower().replace("i̇", "i")]
        liste = self.query_one(OptionList)
        liste.clear_options()
        liste.add_options([f"{tus:5} {ad}" for ad, tus, _ in self.gorunen])
        if self.gorunen:
            liste.highlighted = 0

    def on_key(self, olay):
        if self.query_one(Input).has_focus and olay.key in ("up", "down"):
            liste = self.query_one(OptionList)
            if self.gorunen:
                liste.highlighted = ((liste.highlighted or 0) + (1 if olay.key == "down" else -1)) % len(self.gorunen)
            olay.stop()

    @on(Input.Submitted)
    @on(OptionList.OptionSelected)
    def uygula(self):
        i = self.query_one(OptionList).highlighted
        if i is not None and self.gorunen:
            self.dismiss(self.gorunen[i][2])
        else:
            self.notify("Eşleşen işlem yok.")

    def action_kapat(self):
        self.dismiss(None)


class EkleEkrani(ModalScreen[tuple[str, str] | None]):
    """(yol, devir kipi) döndürür."""
    BINDINGS = [Binding("escape", "iptal", "Vazgeç")]

    def compose(self) -> ComposeResult:
        with Vertical(classes="kutu"):
            yield Label("Proje ekle: depo yolu (Windows 'C:/..' veya WSL '/mnt/c/..'; worktree verilirse ana depo eklenir)")
            yield Input(placeholder="C:/Users/.../proje", id="yol")
            yield from devir_kutulari()
            yield Label("Bir klasördeki bütün depoları bulmak için: T (tara)", classes="alt-not")
            with Horizontal(classes="dugmeler"):
                yield Button("Ekle", variant="primary", id="tamam")
                yield Button("Vazgeç", id="iptal")

    @on(Input.Submitted)
    @on(Button.Pressed, "#tamam")
    def tamam(self) -> None:
        yol = self.query_one("#yol", Input).value.strip()
        self.dismiss((yol, devir_kipi(self)) if yol else None)

    @on(Button.Pressed, "#iptal")
    def action_iptal(self) -> None:
        self.dismiss(None)


class OnayEkrani(ModalScreen[bool]):
    BINDINGS = [Binding("escape", "hayir", "Vazgeç"), Binding("e", "evet", "Evet")]

    def __init__(self, soru: str, evet: str = "Evet (e)") -> None:
        super().__init__()
        self.soru = soru
        self.evet = evet

    def compose(self) -> ComposeResult:
        with Vertical(classes="kutu"):
            yield Label(self.soru)
            with Horizontal(classes="dugmeler"):
                yield Button(self.evet, variant="error", id="evet")
                yield Button("Vazgeç (Esc)", id="hayir")

    @on(Button.Pressed, "#evet")
    def action_evet(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#hayir")
    def action_hayir(self) -> None:
        self.dismiss(False)


class GirdiEkrani(ModalScreen[str | None]):
    """Tek satırlık metin sorar (dal adı, stash mesajı...). Enter: tamam, Esc: vazgeç."""
    BINDINGS = [Binding("escape", "iptal", "Vazgeç")]

    def __init__(self, soru: str, varsayilan: str = "", ipucu: str = "", bos_olabilir: bool = False,
                 tamam: str = "Tamam (Enter)") -> None:
        super().__init__()
        self.soru, self.varsayilan, self.ipucu = soru, varsayilan, ipucu
        self.bos_olabilir, self.tamam_metni = bos_olabilir, tamam

    def compose(self) -> ComposeResult:
        with Vertical(classes="kutu"):
            yield Label(self.soru)
            yield Input(value=self.varsayilan, placeholder=self.ipucu, id="girdi")
            with Horizontal(classes="dugmeler"):
                yield Button(self.tamam_metni, variant="primary", id="tamam")
                yield Button("Vazgeç (Esc)", id="iptal")

    def on_mount(self) -> None:
        self.query_one("#girdi", Input).focus()

    @on(Input.Submitted)
    @on(Button.Pressed, "#tamam")
    def tamam(self) -> None:
        deger = self.query_one("#girdi", Input).value.strip()
        if not deger and not self.bos_olabilir:
            self.app.notify("Boş olamaz.", severity="warning")
            return
        self.dismiss(deger)

    @on(Button.Pressed, "#iptal")
    def action_iptal(self) -> None:
        self.dismiss(None)


class RehberEkrani(ModalScreen[None]):
    BINDINGS = [Binding("escape", "kapat", "Kapat"), Binding("q", "kapat", "Kapat"),
                Binding("question_mark", "kapat", "Kapat", show=False)]

    def compose(self) -> ComposeResult:
        try:
            metin = c.rehber_metni()
        except c.Hata as hata:
            metin = "# Rehber yok\n\n" + str(hata)
        with Vertical(id="rehber-kutu"):
            yield MarkdownViewer(metin, show_table_of_contents=True, id="rehber")
            yield Label("Esc / q: kapat · ↑↓ PgUp PgDn: kaydır · Tab: içindekiler", classes="alt-not")

    def on_mount(self) -> None:
        self.query_one("#rehber").focus()

    def action_kapat(self) -> None:
        self.dismiss(None)


def varsayilan_tarama_klasoru() -> str:
    belgeler = Path.home() / "Documents"
    if c.WSL:  # Windows'taki Belgeler
        aday = sorted(Path("/mnt/c/Users").glob("*/Documents"))
        aday = [a for a in aday if a.parent.name not in ("Public", "Default", "All Users")]
        if aday:
            belgeler = aday[0]
    return str(belgeler if belgeler.is_dir() else Path.home())


class TaramaEkrani(ModalScreen[tuple[list[str], str] | None]):
    """Bir klasör altındaki git depolarını bulur; (seçilenler, devir kipi) döndürür."""
    BINDINGS = [Binding("escape", "iptal", "Vazgeç")]

    def __init__(self, kayitli: list[str]) -> None:
        super().__init__()
        self.kayitli = kayitli

    def compose(self) -> ComposeResult:
        with Vertical(classes="kutu"):
            yield Label("Depo tara: klasör altında (3 seviye) git depolarını bul, seçtiklerini ekle")
            yield Input(value=varsayilan_tarama_klasoru(), id="klasor")
            yield Input(placeholder="Girilmeyecek klasör adları, virgülle (isteğe bağlı): arsiv, yedek", id="atla")
            yield Static("Enter: tara", id="tarama-durum", classes="alt-not")
            yield SelectionList[str](id="bulunan")
            yield from devir_kutulari()
            with Horizontal(classes="dugmeler"):
                yield Button("Seçilenleri ekle", variant="primary", id="ekle", disabled=True)
                yield Button("Vazgeç", id="iptal")

    @on(Input.Submitted, "#klasor")
    @on(Input.Submitted, "#atla")
    def tara(self) -> None:
        self.query_one("#tarama-durum", Static).update("taranıyor…")
        self.tarama_isi(self.query_one("#klasor", Input).value.strip(), self.query_one("#atla", Input).value.split(","))

    @work(thread=True, exclusive=True)
    def tarama_isi(self, klasor: str, atla: list[str]) -> None:
        try:
            bulunan = e.depolari_tara(c.yerel_yol(klasor) or klasor, atla=atla)
        except c.Hata as hata:
            self.app.call_from_thread(self.query_one("#tarama-durum", Static).update, Text(str(hata), style="red"))
            return
        self.app.call_from_thread(self.sonuc_goster, bulunan)

    def sonuc_goster(self, bulunan: list[str]) -> None:
        liste = self.query_one("#bulunan", SelectionList)
        liste.clear_options()
        yeni = [b for b in bulunan if not any(c.ayni_yol(b, k) for k in self.kayitli)]
        for b in yeni:
            liste.add_option((b, b, True))
        eski = len(bulunan) - len(yeni)
        self.query_one("#tarama-durum", Static).update(
            f"{len(bulunan)} depo bulundu, {eski} tanesi zaten kayıtlı · boşluk: seç/bırak · Enter: tara")
        self.query_one("#ekle", Button).disabled = not yeni
        if yeni:
            liste.focus()

    @on(Button.Pressed, "#ekle")
    def ekle(self) -> None:
        self.dismiss((list(self.query_one("#bulunan", SelectionList).selected), devir_kipi(self)))

    @on(Button.Pressed, "#iptal")
    def action_iptal(self) -> None:
        self.dismiss(None)


class TemizlikEkrani(ModalScreen[list[e.Aday] | None]):
    """Ana dala girmiş worktree ve dallardan seçilenleri döndürür (silme, onaydan sonra çağıranda)."""
    BINDINGS = [Binding("escape", "iptal", "Vazgeç")]

    def __init__(self, proje: str, ana: str, adaylar: list[e.Aday]) -> None:
        super().__init__()
        self.proje, self.ana, self.adaylar = proje, ana, adaylar

    def compose(self) -> ComposeResult:
        uygun = [a for a in self.adaylar if a.uygun]
        uygunsuz = [a for a in self.adaylar if not a.uygun]
        with Vertical(classes="kutu"):
            yield Label(f"{self.proje}: '{self.ana}' dalına tamamen girmiş worktree ve dallar")
            yield Label("Silinen worktree klasörü ve dal geri gelmez; commit'leri ana dalda durur. "
                        "Değişikliği olan worktree ve birleşmemiş dal git tarafından da reddedilir.", classes="alt-not")
            if uygun:
                yield SelectionList[int](*[(a.etiket, i, False) for i, a in enumerate(self.adaylar) if a.uygun],
                                         id="adaylar")
            else:
                yield Label("Silinebilecek bir şey yok.", classes="liste-bos")
            if uygunsuz:
                with VerticalScroll(classes="alt-not"):
                    t = Text("Atlananlar:\n", style="bold")
                    for a in uygunsuz:
                        t.append(f"  {a.etiket}: {a.neden}\n")
                    yield Static(t)
            with Horizontal(classes="dugmeler"):
                yield Button("Seçilenleri sil…", variant="error", id="sil", disabled=not uygun)
                yield Button("Vazgeç", id="iptal")

    @on(Button.Pressed, "#sil")
    def sil(self) -> None:
        secili = list(self.query_one("#adaylar", SelectionList).selected)
        if not secili:
            self.app.notify("Önce boşlukla seç.", severity="warning")
            return
        self.dismiss([self.adaylar[i] for i in secili])

    @on(Button.Pressed, "#iptal")
    def action_iptal(self) -> None:
        self.dismiss(None)
