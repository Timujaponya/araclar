"""pano'nun Textual arayüzü. Yalnızca okur; yazan git işleri lazygit'te (g / Enter)."""
from __future__ import annotations

import subprocess

from rich.syntax import Syntax
from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (Button, DataTable, Footer, Header, Input, Label, MarkdownViewer, Static, TabbedContent,
                             Tabs, TabPane)

import cekirdek as c


def _og(d: c.Durum | None) -> str:
    if d is None or d.onde is None:
        return "-"
    return f"↑{d.onde} ↓{d.geride}"


def _kisa_tarih(iso: str) -> str:
    return iso[:16].replace("T", " ")


class EkleEkrani(ModalScreen[str | None]):
    BINDINGS = [Binding("escape", "iptal", "Vazgeç")]

    def compose(self) -> ComposeResult:
        with Vertical(id="kutu"):
            yield Label("Proje ekle: depo yolu (Windows 'C:/..' veya WSL '/mnt/c/..'; worktree verilirse ana depo eklenir)")
            yield Input(placeholder="C:/Users/.../proje", id="yol")
            with Horizontal(classes="dugmeler"):
                yield Button("Ekle", variant="primary", id="tamam")
                yield Button("Vazgeç", id="iptal")

    @on(Input.Submitted)
    @on(Button.Pressed, "#tamam")
    def tamam(self) -> None:
        self.dismiss(self.query_one("#yol", Input).value.strip() or None)

    @on(Button.Pressed, "#iptal")
    def action_iptal(self) -> None:
        self.dismiss(None)


class OnayEkrani(ModalScreen[bool]):
    BINDINGS = [Binding("escape", "hayir", "Vazgeç"), Binding("e", "evet", "Evet")]

    def __init__(self, soru: str) -> None:
        super().__init__()
        self.soru = soru

    def compose(self) -> ComposeResult:
        with Vertical(id="kutu"):
            yield Label(self.soru)
            with Horizontal(classes="dugmeler"):
                yield Button("Evet (e)", variant="error", id="evet")
                yield Button("Vazgeç (Esc)", id="hayir")

    @on(Button.Pressed, "#evet")
    def action_evet(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#hayir")
    def action_hayir(self) -> None:
        self.dismiss(False)


class RehberEkrani(ModalScreen[None]):
    BINDINGS = [Binding("escape", "kapat", "Kapat"), Binding("q", "kapat", "Kapat"),
                Binding("question_mark", "kapat", "Kapat", show=False)]

    def compose(self) -> ComposeResult:
        try:
            metin = c.rehber_metni()
        except c.Hata as e:
            metin = "# Rehber yok\n\n" + str(e)
        with Vertical(id="rehber-kutu"):
            yield MarkdownViewer(metin, show_table_of_contents=True, id="rehber")
            yield Label("Esc / q: kapat · ↑↓ PgUp PgDn: kaydır · Tab: içindekiler", id="rehber-alt")

    def on_mount(self) -> None:
        self.query_one("#rehber").focus()

    def action_kapat(self) -> None:
        self.dismiss(None)


class PanoUygulamasi(App):
    TITLE = "pano"
    SUB_TITLE = "projeler · dallar · worktree'ler · devir"
    CSS = """
    #projeler { height: 1fr; min-height: 5; }
    #ayrinti { height: 2fr; }
    #dosyalar { width: 2fr; }
    #fark-kaydir { width: 3fr; border-left: solid $primary-background; }
    #durum { height: 1; padding: 0 1; color: $text-muted; }
    EkleEkrani, OnayEkrani, RehberEkrani { align: center middle; }
    #rehber-kutu { width: 95%; height: 95%; border: thick $primary; background: $surface; }
    #rehber-alt { height: 1; padding: 0 1; color: $text-muted; }
    #kutu { width: 80%; max-width: 100; height: auto; padding: 1 2; border: thick $primary; background: $surface; }
    .dugmeler { height: auto; margin-top: 1; }
    .dugmeler Button { margin-right: 2; }
    """
    BINDINGS = [
        Binding("q", "quit", "Çık"),
        Binding("r", "yenile", "Yenile"),
        Binding("g", "lazygit", "lazygit"),
        Binding("a", "ekle", "Proje ekle"),
        Binding("x", "cikar", "Çıkar"),
        Binding("question_mark", "rehber", "Rehber (?)", key_display="?"),
        Binding("f1", "rehber", "Rehber", show=False),
        Binding("1", "sekme('sekme-wt')", "Worktree", show=False),
        Binding("2", "sekme('sekme-dal')", "Dallar", show=False),
        Binding("3", "sekme('sekme-deg')", "Değişenler", show=False),
        Binding("4", "sekme('sekme-devir')", "Devir", show=False),
    ]

    def __init__(self, ayar=None, lazygit_calistir=None) -> None:
        super().__init__()
        self.ayar = ayar  # testlerde geçici ayar dosyası
        self.projeler: list[c.Proje] = []
        self.ozetler: dict[str, c.ProjeOzeti] = {}
        self.secili: str | None = None
        self.secili_wt: str | None = None
        self.dallari_yuklenen: str | None = None
        self.lazygit_calistir = lazygit_calistir or self._lazygit_calistir

    # --- düzen ---------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header()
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
        yield Static(id="durum")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#projeler", DataTable).add_columns(
            "Proje", "Dal", "Değişen", "Upstream", "Worktree", "Devir", "Okunmamış", "Son commit")
        self.query_one("#worktreeler", DataTable).add_columns("Klasör", "Dal", "Değişen", "Upstream", "Not")
        self.query_one("#dallar", DataTable).add_columns("Dal", "Son commit", "Ana dala göre", "Birleşmiş", "Upstream", "Konu")
        self.query_one("#dosyalar", DataTable).add_columns("Kod", "Dosya")
        self.query_one(TabbedContent).query_one(Tabs).can_focus = False  # Tab: projeler <-> sekmedeki tablo
        self.action_yenile()

    def durum_yaz(self, metin: str) -> None:
        self.query_one("#durum", Static).update(Text(metin))

    # --- yükleme -------------------------------------------------------------

    def action_yenile(self) -> None:
        try:
            self.projeler = c.projeleri_oku(self.ayar)
        except c.Hata as e:
            self.notify(str(e), severity="error")
            self.projeler = []
        adlar = {p.ad for p in self.projeler}
        self.ozetler = {a: o for a, o in self.ozetler.items() if a in adlar}
        self.dallari_yuklenen = None
        if not self.projeler:
            self.durum_yaz(f"Kayıtlı proje yok · 'a' ile ekle · ayar: {c.ayar_dosyasi() if self.ayar is None else self.ayar}")
        else:
            self.durum_yaz(f"{len(self.projeler)} proje okunuyor…")
        self.projeleri_ciz()
        for p in self.projeler:
            self.ozet_yukle(p)

    @work(thread=True)
    def ozet_yukle(self, proje: c.Proje) -> None:
        oz = c.proje_ozeti(proje)
        self.call_from_thread(self.ozet_geldi, oz)

    def ozet_geldi(self, oz: c.ProjeOzeti) -> None:
        if not any(p.ad == oz.proje.ad for p in self.projeler):
            return
        self.ozetler[oz.proje.ad] = oz
        self.projeleri_ciz()
        if oz.proje.ad == self.secili:
            self.ayrinti_ciz()
        self.hedefi_yaz()

    # --- proje tablosu -------------------------------------------------------

    def projeleri_ciz(self) -> None:
        tablo = self.query_one("#projeler", DataTable)
        tablo.clear()
        for p in self.projeler:
            oz = self.ozetler.get(p.ad)
            if oz is None:
                tablo.add_row(p.ad, "…", "", "", "", "", "", "", key=p.ad)
            elif oz.hata:
                tablo.add_row(p.ad, Text("! " + oz.hata, style="red"), "", "", "", "", "", "", key=p.ad)
            else:
                d = oz.durum
                kartlar = oz.devir.kartlar
                aktif = sum(1 for k in kartlar.values() if k.get("durum") in ("aktif", "beklemede"))
                devir = f"{aktif}/{len(kartlar)}" if kartlar else "-"
                if oz.devir.uyarilar:
                    devir = Text(devir + " ÇAKIŞMA", style="bold red")
                okunmamis = ", ".join(f"{a} {n}" for a, n in oz.devir.okunmamis.items() if n) or "-"
                degisen = Text(str(d.degisen), style="yellow" if d.degisen else "green")
                tablo.add_row(p.ad, d.dal or "(ayrık)", degisen, _og(d), str(len(oz.worktreeler)), devir, okunmamis,
                              f"{oz.son.oid} {oz.son.konu}" if oz.son else "-", key=p.ad)
        if self.projeler:
            adlar = [p.ad for p in self.projeler]
            if self.secili not in adlar:
                self.secili = adlar[0]
            tablo.move_cursor(row=adlar.index(self.secili))
        else:
            self.secili = None
            self.ayrinti_ciz()

    @on(DataTable.RowHighlighted, "#projeler")
    def proje_secildi(self, olay: DataTable.RowHighlighted) -> None:
        ad = olay.row_key.value if olay.row_key else None
        if ad and ad != self.secili:
            self.secili = ad
            self.secili_wt = None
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
        wt_tablo = self.query_one("#worktreeler", DataTable)
        wt_tablo.clear()
        if oz is None or oz.hata:
            self.query_one("#dallar", DataTable).clear()
            self.query_one("#dosyalar", DataTable).clear()
            self.query_one("#fark", Static).update("")
            self.query_one("#devir", Static).update(Text(oz.hata if oz else ""))
            return
        kok = oz.proje.yerel or ""
        for w in oz.worktreeler:
            gorunen = "(ana) " + w.yol if c.ayni_yol(w.yol, kok) else w.yol.removeprefix(kok).lstrip("/\\") or w.yol
            not_ = w.hata or ("kilitli" if w.kilitli else "")
            if w.durum and w.durum.cakisma:
                not_ = f"{w.durum.cakisma} çakışma"
            degisen = str(w.durum.degisen) if w.durum else "?"
            wt_tablo.add_row(gorunen, w.dal or f"(ayrık {w.head[:8]})", degisen, _og(w.durum), not_, key=w.yol)
        yollar = [w.yol for w in oz.worktreeler]
        if self.secili_wt not in yollar:
            self.secili_wt = next((y for y in yollar if c.ayni_yol(y, kok)), yollar[0] if yollar else None)
        if self.secili_wt in yollar:
            wt_tablo.move_cursor(row=yollar.index(self.secili_wt))
        self.hedefi_yaz()
        self.dosyalari_ciz()
        self.devri_ciz(oz)
        if self.dallari_yuklenen != oz.proje.ad:
            self.dallari_yuklenen = oz.proje.ad
            self.query_one("#dallar", DataTable).clear()
            self.dallar_yukle(oz.proje.ad, kok)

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

    def hedefi_yaz(self) -> None:
        if len(self.ozetler) < len(self.projeler):
            return
        oz = self.secili_ozet()
        hedef = self.secili_wt or ""
        if oz and oz.proje.yerel:
            hedef = "ana klasör" if c.ayni_yol(hedef, oz.proje.yerel) else hedef.removeprefix(oz.proje.yerel).lstrip("/\\")
        self.durum_yaz(f"g → lazygit: {oz.proje.ad if oz else '-'} / {hedef or '-'} · Enter: satırdaki yer · "
                       "a: ekle · x: çıkar · r: yenile · 1-4: sekmeler · Tab: tablolar · ?: rehber")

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
        if not w or not w.durum:
            return
        for kod, yol in w.durum.dosyalar:
            renk = "red" if "U" in kod else "green" if kod == "??" else "yellow"
            tablo.add_row(Text(kod, style=renk), yol, key=f"{kod}\0{yol}")
        sekmeler = self.query_one(TabbedContent)
        sekmeler.get_tab("sekme-deg").label = f"3 Değişenler ({len(w.durum.dosyalar)})"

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
        except c.Hata as e:
            metin = f"(fark alınamadı: {e})"
        self.call_from_thread(self.query_one("#fark", Static).update,
                              Syntax(metin, "diff", theme="ansi_dark", word_wrap=False))

    @work(thread=True, exclusive=True, group="dallar")
    def dallar_yukle(self, ad: str, kok: str) -> None:
        try:
            ana = c.ana_dal(kok)
            liste = c.dallar(kok, ana)
        except c.Hata as e:
            self.call_from_thread(self.notify, f"dallar okunamadı: {e}", severity="error")
            return
        self.call_from_thread(self.dallari_ciz, ad, ana, liste)

    def dallari_ciz(self, ad: str, ana: str, liste: list[c.Dal]) -> None:
        if ad != self.secili:
            return
        tablo = self.query_one("#dallar", DataTable)
        tablo.clear()
        for d in liste:
            if d.ad == ana:
                iliski, birlesti = "(ana dal)", ""
            else:
                iliski = "?" if d.onde is None else f"↑{d.onde} ↓{d.geride}"
                birlesti = Text("evet", style="green") if d.birlesti else Text("hayır", style="yellow")
            ad_metni = Text(("* " if d.gecerli else "  ") + d.ad, style="bold" if d.ad == ana else "")
            tablo.add_row(ad_metni, _kisa_tarih(d.tarih), iliski, birlesti, d.upstream or "-", d.konu, key=d.ad)

    def devri_ciz(self, oz: c.ProjeOzeti) -> None:
        dv = oz.devir
        if not dv.kartlar and not dv.okunmamis:
            self.query_one("#devir", Static).update(Text("Bu depoda devir kaydı yok (.git/devir/). Kurmak için: devir kur"))
            return
        t = Text()
        for ad, k in dv.kartlar.items():
            t.append(f"{ad}", style="bold")
            t.append(f" · {k.get('durum', '?')} · {c.devir.yas(k.get('zaman'))}\n")
            for satir in c.devir.kart_metni(ad, k, kisa=False)[1:]:
                t.append(satir + "\n")
            t.append("\n")
        if dv.okunmamis:
            t.append("Okunmamış mesaj: " + ", ".join(f"{a} {n}" for a, n in dv.okunmamis.items()) + "\n")
            t.append("(okumak için ilgili asistanın oturumunda: devir durum --ajan <ad>)\n", style="dim")
        for u in dv.uyarilar:
            t.append(u + "\n", style="bold red")
        self.query_one("#devir", Static).update(t)

    # --- eylemler ------------------------------------------------------------

    def action_rehber(self) -> None:
        self.push_screen(RehberEkrani())

    def action_sekme(self, kimlik: str) -> None:
        self.query_one(TabbedContent).active = kimlik

    def action_lazygit(self) -> None:
        hedef = self.secili_wt or (self.secili_ozet().proje.yerel if self.secili_ozet() else None)
        if hedef:
            self.lazygit_ac(hedef)

    def _lazygit_calistir(self, argv: list[str], kok: str, ortam: dict[str, str]) -> None:
        with self.suspend():
            subprocess.run(argv, cwd=kok, env=ortam)

    def lazygit_ac(self, kok: str) -> None:
        try:
            argv, ortam = c.lazygit_komutu(kok)
        except c.Hata as e:
            self.notify(str(e), severity="error", timeout=15)
            return
        self.lazygit_calistir(argv, kok, ortam)
        self.action_yenile()

    def action_ekle(self) -> None:
        def sonuc(yol: str | None) -> None:
            if not yol:
                return
            try:
                p = c.proje_ekle(yol, dosya=self.ayar)
            except c.Hata as e:
                self.notify(str(e), severity="error", timeout=10)
                return
            self.secili = p.ad
            self.notify(f"eklendi: {p.ad}")
            self.action_yenile()

        self.push_screen(EkleEkrani(), sonuc)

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
            except c.Hata as e:
                self.notify(str(e), severity="error")
                return
            self.secili = None
            self.notify(f"listeden çıkarıldı: {ad} (dosyalara dokunulmadı)")
            self.action_yenile()

        yol = oz.proje.yol if oz else ad
        self.push_screen(OnayEkrani(f"'{ad}' ({yol}) listeden çıkarılsın mı? Depo ve dosyalar silinmez."), sonuc)
