"""
pano'nun kendi git ekranı (lazygit'e seçenek). Bir worktree'de: değişiklikleri hazırla/geri al, commit,
dal değiştir/oluştur/sil, birleştir, stash, fetch/pull/push, çakışmalı dosyalar ve fark önizleme.

Yazan işler `gitislem`'de; hepsi zorlamasız (`branch -d`, `pull --ff-only`, zorla push yok) ve geri
alınamayanlar (dal/stash silme, birleştirme, iptal, amend) önce onay ister. Panodan `G` ile (ya da
PANO_GIT=pano iken Enter/g ile) açılır; tek başına `pano git [yol]`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ortak_menu import AracApp

from rich.syntax import Syntax
from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Input, Label, Static, TabbedContent, TabPane, Tabs

import cekirdek as c
import eylemler as e
import gecmis as gm
import gitislem as gi
from bicim import RENK, grafik_metni, kisa_tarih, refler_metni
from ekranlar import CSS as EKRAN_CSS
from ekranlar import GirdiEkrani, OnayEkrani, RehberEkrani

PANELLER = {"status": "git-deg", "files": "git-deg", "branch": "git-dal", "branches": "git-dal",
            "log": "git-gecmis", "stash": "git-stash"}
SUREN_ETIKETI = {"birleştirme": "BİRLEŞTİRME", "rebase": "REBASE", "cherry-pick": "CHERRY-PICK", "revert": "REVERT"}


@dataclass
class GitDurumu:
    """Ekranı çizmek için bir kerede okunan her şey (iş parçacığında)."""
    kok: str
    durum: c.Durum | None = None
    degisiklik: gi.Degisiklikler = field(default_factory=gi.Degisiklikler)
    suren: str = ""
    ana: str = ""
    dallar: list[c.Dal] = field(default_factory=list)
    wt_dallari: dict[str, str] = field(default_factory=dict)  # dal -> worktree kısa adı
    stashler: list[gi.Saklama] = field(default_factory=list)
    gecmis: list[gm.GrafikSatiri] = field(default_factory=list)
    oneriler: list[c.Oneri] = field(default_factory=list)
    kartlar: dict[str, dict] = field(default_factory=dict)  # bu worktree/dal ile ilgili devir kartları
    hata: str = ""


def _devir_kartlari(kok: str, dal: str) -> dict[str, dict]:
    try:
        kartlar = c.devir_oku(kok).kartlar
    except c.Hata:
        return {}
    return {ad: k for ad, k in kartlar.items()
            if (dal and k.get("dal") == dal) or (k.get("klasor") and c.ayni_yol(k["klasor"], kok))}


def git_durumu_oku(kok: str) -> GitDurumu:
    g = GitDurumu(kok=kok)
    try:
        g.durum = c.durum_oku(kok)
        g.degisiklik = gi.degisiklikleri_ayir(g.durum)
        g.suren = gi.suren_islem(kok)
        g.ana = c.ana_dal(kok)
        g.dallar = c.dallar(kok, g.ana)
        ana_klasor = c.ana_klasor(kok)
        wtler = c.worktreeler(kok)
        g.wt_dallari = {w.dal: c.kisa_ad(w.yol, ana_klasor) for w in wtler if w.dal}
        g.stashler = gi.stash_listesi(kok)
        g.gecmis = gm.gecmis(kok, 200)
        # "Ne yapmalı?": panodaki worktree önerileriyle aynı kurallar
        w = next((w for w in wtler if c.ayni_yol(w.yol, kok)), None) or c.Worktree(yol=kok, dal=g.durum.dal)
        w.durum, w.hata = g.durum, ""
        if d := next((d for d in g.dallar if d.ad == w.dal), None):
            w.ana_onde, w.ana_geride, w.ana_birlesti = d.onde, d.geride, d.birlesti
        g.oneriler = c.worktree_onerileri(w, g.ana, c.ayni_yol(ana_klasor, kok))
        g.kartlar = _devir_kartlari(kok, g.durum.dal)
    except c.Hata as hata:
        g.hata = str(hata)
    return g


class GitEkrani(Screen[None]):
    """Bir worktree için git işlemleri. Kapanınca (Esc/q) çağıran yeniler."""

    DEFAULT_CSS = """
    GitEkrani #git-baslik { height: auto; padding: 0 1; background: $boost; }
    GitEkrani #git-sekmeler { height: 1fr; }
    GitEkrani #git-sol { width: 2fr; }
    GitEkrani .bolum-baslik { height: 1; padding: 0 1; text-style: bold; color: $text-muted; }
    GitEkrani #git-calisma { height: 1fr; }
    GitEkrani #git-hazir { height: 1fr; }
    GitEkrani #git-mesaj { margin: 0 0; }
    GitEkrani #git-fark-kaydir, GitEkrani #git-stash-kaydir, GitEkrani #git-commit-kaydir {
        width: 3fr; border-left: solid $primary-background; padding: 0 1; }
    GitEkrani #git-dallar, GitEkrani #git-stashler, GitEkrani #git-gecmis-tablo { width: 2fr; }
    GitEkrani #git-durum { height: auto; max-height: 4; padding: 0 1; }
    """

    BINDINGS = [
        Binding("escape", "geri", "Panoya dön"),
        Binding("q", "geri", "Geri", show=False),
        Binding("space", "bosluk", "Hazırla/Seç", key_display="␣"),
        Binding("a", "hepsini_hazirla", "Hepsini hazırla"),
        Binding("u", "hazirligi_geri_al", "Hazırlığı geri al", show=False),
        Binding("c", "commit_yaz", "Commit"),
        Binding("A", "amend", "Son commit'i düzelt", show=False),
        Binding("n", "yeni_dal", "Yeni dal"),
        Binding("m", "birlestir", "Birleştir"),
        Binding("D", "sil", "Sil", key_display="D"),
        Binding("x", "birlesmeyi_iptal", "Birleştirmeyi iptal", show=False),
        Binding("s", "stash_kaydet", "Stash"),
        Binding("g", "stash_al", "Stash pop", show=False),
        Binding("f", "uzak('fetch')", "Fetch"),
        Binding("p", "uzak('pull')", "Pull"),
        Binding("P", "uzak('push')", "Push", key_display="P"),
        Binding("e", "duzenle", "Düzenle (VS Code)", show=False),
        Binding("r", "yenile", "Yenile", show=False),
        Binding("question_mark", "rehber", "Rehber", key_display="?"),
        Binding("1", "sekme('git-deg')", "Değişiklikler", show=False),
        Binding("2", "sekme('git-dal')", "Dallar", show=False),
        Binding("3", "sekme('git-stash')", "Stash", show=False),
        Binding("4", "sekme('git-gecmis')", "Geçmiş", show=False),
        Binding("left_square_bracket", "sekme_kaydir(-1)", "Önceki sekme", show=False),
        Binding("right_square_bracket", "sekme_kaydir(1)", "Sonraki sekme", show=False),
    ]

    def __init__(self, kok: str, baslik: str = "", panel: str | None = None, baslat=None) -> None:
        super().__init__()
        self.kok = kok
        self.baslik = baslik or Path(kok).name
        self.ilk_sekme = PANELLER.get(panel or "", "git-deg")
        self.baslat = baslat or e.baslat
        self.g: GitDurumu | None = None
        self.mesgul = ""  # süren işin adı
        self.son_sonuc: Text = Text("")
        self.son_fark = ""  # önizlemedeki fark metni

    # --- düzen ---------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Static(id="git-baslik")
        with TabbedContent(id="git-sekmeler", initial=self.ilk_sekme):
            with TabPane("1 Değişiklikler", id="git-deg"):
                with Horizontal():
                    with Vertical(id="git-sol"):
                        yield Label("Hazırlanmamış", id="git-calisma-baslik", classes="bolum-baslik")
                        yield DataTable(id="git-calisma", cursor_type="row")
                        yield Label("Hazırlanan (commit'e girecek)", id="git-hazir-baslik", classes="bolum-baslik")
                        yield DataTable(id="git-hazir", cursor_type="row")
                        yield Input(placeholder="commit mesajı · Enter: commit · Esc: listeye dön", id="git-mesaj")
                    with VerticalScroll(id="git-fark-kaydir"):
                        yield Static(id="git-fark")
            with TabPane("2 Dallar", id="git-dal"):
                yield DataTable(id="git-dallar", cursor_type="row")
            with TabPane("3 Stash", id="git-stash"):
                with Horizontal():
                    yield DataTable(id="git-stashler", cursor_type="row")
                    with VerticalScroll(id="git-stash-kaydir"):
                        yield Static(id="git-stash-fark")
            with TabPane("4 Geçmiş", id="git-gecmis"):
                with Horizontal():
                    yield DataTable(id="git-gecmis-tablo", cursor_type="row", show_header=False)
                    with VerticalScroll(id="git-commit-kaydir"):
                        yield Static(id="git-commit")
        yield Static(id="git-durum")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#git-calisma", DataTable).add_columns("", "Dosya", "Durum")
        self.query_one("#git-hazir", DataTable).add_columns("", "Dosya", "Durum")
        self.query_one("#git-dallar", DataTable).add_columns(
            "Dal", "Son commit", "Ana dala göre", "Birleşmiş", "Uzak", "Worktree", "Konu")
        self.query_one("#git-stashler", DataTable).add_columns("Stash", "Mesaj", "Ne zaman")
        self.query_one("#git-gecmis-tablo", DataTable).add_columns("Grafik", "Commit", "Yazar", "Ne zaman")
        self.query_one("#git-sekmeler", TabbedContent).query_one(Tabs).can_focus = False
        self.durum_yaz(Text("okunuyor…", style="dim"))
        self.sekmeye_odaklan(self.ilk_sekme)
        self.yenile()

    # --- yardımcılar -----------------------------------------------------------

    def tablo(self, kimlik: str) -> DataTable:
        return self.query_one(f"#{kimlik}", DataTable)

    def durum_yaz(self, metin: Text | str) -> None:
        if isinstance(metin, str):
            metin = Text(metin)
        self.son_sonuc = metin
        self.query_one("#git-durum", Static).update(metin)

    def bildir(self, metin: str, hata: bool = False) -> None:
        self.durum_yaz(Text(("✗ " if hata else "✓ ") + metin, style="bold red" if hata else "green"))
        if hata:
            self.app.notify(metin, severity="error", timeout=12)

    def secili_anahtar(self, kimlik: str) -> str | None:
        t = self.tablo(kimlik)
        if not t.row_count:
            return None
        try:
            return t.coordinate_to_cell_key(t.cursor_coordinate).row_key.value
        except Exception:  # noqa: BLE001 - boş/yenilenen tablo
            return None

    def yeniden_doldur(self, kimlik: str, satirlar: list[tuple[str, tuple]]) -> None:
        """Satırları yeniler; imleç aynı anahtarda (yoksa aynı sırada) kalır."""
        t = self.tablo(kimlik)
        eski, sira = self.secili_anahtar(kimlik), t.cursor_row
        t.clear()
        for anahtar, hucreler in satirlar:
            t.add_row(*hucreler, key=anahtar)
        anahtarlar = [a for a, _ in satirlar]
        if anahtarlar:
            t.move_cursor(row=anahtarlar.index(eski) if eski in anahtarlar else min(sira, len(anahtarlar) - 1))

    def aktif_sekme(self) -> str:
        return self.query_one("#git-sekmeler", TabbedContent).active

    def sekmeye_odaklan(self, sekme: str) -> None:
        hedef = {"git-deg": "git-calisma", "git-dal": "git-dallar", "git-stash": "git-stashler",
                 "git-gecmis": "git-gecmis-tablo"}[sekme]
        if sekme == "git-deg" and not self.tablo("git-calisma").row_count and self.tablo("git-hazir").row_count:
            hedef = "git-hazir"
        self.tablo(hedef).focus()

    # --- okuma ---------------------------------------------------------------

    def action_yenile(self) -> None:
        self.yenile()

    @work(thread=True, exclusive=True, group="git-oku")
    def yenile(self) -> None:
        g = git_durumu_oku(self.kok)
        self.app.call_from_thread(self.ciz, g)

    def ciz(self, g: GitDurumu) -> None:
        self.g = g
        self.basligi_ciz()
        if g.hata:
            self.bildir(g.hata, hata=True)
            return
        self.degisiklikleri_ciz()
        self.dallari_ciz()
        self.stashleri_ciz()
        self.gecmisi_ciz()

    def basligi_ciz(self) -> None:
        g = self.g
        t = Text()
        t.append(f" {self.baslik} ", style="bold reverse")
        if g is None or g.durum is None:
            self.query_one("#git-baslik", Static).update(t)
            return
        d = g.durum
        t.append("  dal: ")
        t.append(d.dal or f"(ayrık {d.oid[:8]})", style="bold #89ddff" if d.dal else "bold red")
        t.append(f"  ·  uzak: {c.uzak_metni(d)}")
        if g.ana and d.dal and d.dal != g.ana:
            t.append(f"  ·  ana dal: {g.ana}", style="dim")
        if g.suren:
            t.append(f"   ⚠ {SUREN_ETIKETI.get(g.suren, g.suren)} SÜRÜYOR", style="bold reverse red")
            if g.suren == "birleştirme":
                t.append("  (çakışmaları çöz → hazırla → commit · x: iptal)", style="red")
        t.append("\nNe yapmalı? ", style="bold")
        for i, o in enumerate(g.oneriler[:3]):
            t.append(("" if not i else " · ") + o.metin, style=RENK[o.seviye])
        for ad, k in g.kartlar.items():
            renk = {"aktif": "yellow", "beklemede": "cyan", "bitti": "green"}.get(k.get("durum", ""), "dim")
            t.append(f"\ndevir · {ad} ({k.get('durum', '?')}): ", style=f"bold {renk}")
            t.append(k.get("gorev") or "-")
            if k.get("sonraki"):
                t.append(f"  → {k['sonraki']}", style="dim")
        self.query_one("#git-baslik", Static).update(t)

    def degisiklikleri_ciz(self) -> None:
        d = self.g.degisiklik

        def satir(f: gi.Dosya) -> tuple[str, tuple]:
            renk = "bold red" if f.bolum == "cakisma" else "green" if f.harf == "?" else "yellow"
            if f.bolum == "hazir":
                renk = "green"
            return f"{f.bolum}\0{f.yol}", (Text(f.harf, style=renk), f.yol, Text(f.aciklama, style=renk))

        self.yeniden_doldur("git-calisma", [satir(f) for f in [*d.cakisma, *d.calisma]])
        self.yeniden_doldur("git-hazir", [satir(f) for f in d.hazir])
        cakisma = f" · {len(d.cakisma)} çakışma" if d.cakisma else ""
        self.query_one("#git-calisma-baslik", Label).update(
            f"Hazırlanmamış ({len(d.calisma) + len(d.cakisma)}{cakisma}) · ␣ hazırla · a hepsi · e düzenle")
        self.query_one("#git-hazir-baslik", Label).update(
            f"Hazırlanan ({len(d.hazir)}) · ␣ geri al · u hepsi · c commit mesajı")
        toplam = len(d.calisma) + len(d.cakisma) + len(d.hazir)
        self.query_one("#git-sekmeler", TabbedContent).get_tab("git-deg").label = \
            f"1 Değişiklikler ({toplam})" if toplam else "1 Değişiklikler"
        if d.bos:
            self.query_one("#git-fark", Static).update(Text("Çalışma klasörü temiz: commit edilecek bir şey yok.",
                                                            style="green"))
        else:
            self.fark_goster()

    def dallari_ciz(self) -> None:
        g = self.g
        satirlar = []
        for d in g.dallar:
            if d.ad == g.ana:
                iliski, birlesti = Text("(ana dal)", style="dim"), ""
            else:
                iliski = "?" if d.onde is None else f"↑{d.onde} ↓{d.geride}"
                birlesti = Text("evet", style="green") if d.birlesti else Text("hayır", style="yellow")
            ad = Text(("● " if d.gecerli else "  ") + d.ad, style="bold #89ddff" if d.gecerli else "")
            tarih = Text(kisa_tarih(d.tarih) + "  ")
            tarih.append(c.devir.yas(d.tarih), style="dim")
            wt = g.wt_dallari.get(d.ad, "")
            satirlar.append((d.ad, (ad, tarih, iliski, birlesti, d.upstream or Text("uzak yok", style="dim"),
                                    Text(wt, style="dim"), d.konu)))
        self.yeniden_doldur("git-dallar", satirlar)
        self.query_one("#git-sekmeler", TabbedContent).get_tab("git-dal").label = f"2 Dallar ({len(g.dallar)})"

    def stashleri_ciz(self) -> None:
        liste = self.g.stashler
        self.yeniden_doldur("git-stashler", [(s.ref, (s.ref, s.mesaj, Text(c.devir.yas(s.zaman), style="dim")))
                                             for s in liste])
        self.query_one("#git-sekmeler", TabbedContent).get_tab("git-stash").label = \
            f"3 Stash ({len(liste)})" if liste else "3 Stash"
        if not liste:
            self.query_one("#git-stash-fark", Static).update(Text(
                "Saklanmış değişiklik yok. s: değişiklikleri sakla (izlenmeyenler dahil).\n"
                "Not: stash listesi bütün worktree'lerde ortaktır.", style="dim"))

    def gecmisi_ciz(self) -> None:
        satirlar = []
        for i, s in enumerate(self.g.gecmis):
            if s.commit_mi:
                konu = refler_metni(s.refler)
                konu.append(s.konu)
                satirlar.append((f"{s.oid}\0{i}", (grafik_metni(s), konu, Text(s.yazar, style="dim"),
                                                   Text(c.devir.yas(s.tarih), style="dim"))))
            else:
                satirlar.append((f"\0{i}", (grafik_metni(s), "", "", "")))
        self.yeniden_doldur("git-gecmis-tablo", satirlar)

    # --- önizlemeler ---------------------------------------------------------

    def secili_dosya(self, kimlik: str | None = None) -> gi.Dosya | None:
        kimlik = kimlik or (self.focused.id if self.focused and self.focused.id in ("git-calisma", "git-hazir")
                            else "git-calisma")
        anahtar = self.secili_anahtar(kimlik)
        if not anahtar or not self.g:
            return None
        bolum, yol = anahtar.split("\0", 1)
        d = self.g.degisiklik
        return next((f for f in {"hazir": d.hazir, "calisma": d.calisma, "cakisma": d.cakisma}[bolum]
                     if f.yol == yol), None)

    def fark_goster(self, kimlik: str | None = None) -> None:
        if f := self.secili_dosya(kimlik):
            self.fark_yukle(f)

    @on(DataTable.RowHighlighted, "#git-calisma")
    @on(DataTable.RowHighlighted, "#git-hazir")
    def dosya_secildi(self, olay: DataTable.RowHighlighted) -> None:
        if olay.data_table.has_focus:
            self.fark_goster(olay.data_table.id)

    @on(DataTable.RowHighlighted, "#git-stashler")
    def stash_secildi(self, olay: DataTable.RowHighlighted) -> None:
        if olay.row_key and olay.row_key.value:
            self.stash_farki_yukle(olay.row_key.value)

    @on(DataTable.RowHighlighted, "#git-gecmis-tablo")
    def commit_secildi(self, olay: DataTable.RowHighlighted) -> None:
        oid = (olay.row_key.value or "").split("\0", 1)[0] if olay.row_key else ""
        if oid:
            self.commit_yukle(oid)

    def on_descendant_focus(self, olay) -> None:
        if getattr(olay.widget, "id", None) in ("git-calisma", "git-hazir"):
            self.fark_goster(olay.widget.id)

    @work(thread=True, exclusive=True, group="git-fark")
    def fark_yukle(self, f: gi.Dosya) -> None:
        try:
            metin = gi.dosya_farki(self.kok, f)
        except c.Hata as hata:
            metin = f"(fark alınamadı: {hata})"
        baslik = {"hazir": "hazırlanan (commit'e girecek)", "calisma": "hazırlanmamış",
                  "cakisma": "ÇAKIŞMA: <<<<<<< ile >>>>>>> arasını düzenle (e), sonra hazırla (␣)"}[f.bolum]
        self.son_fark = f"# {f.yol} · {baslik}\n{metin}"
        self.app.call_from_thread(self.query_one("#git-fark", Static).update,
                                  Syntax(self.son_fark, "diff", theme="ansi_dark"))

    @work(thread=True, exclusive=True, group="git-stash-fark")
    def stash_farki_yukle(self, ref: str) -> None:
        metin = c.git(self.kok, "stash", "show", "--stat", "-p", "--no-color", ref, hata_yok=True)
        self.app.call_from_thread(self.query_one("#git-stash-fark", Static).update,
                                  Syntax(metin or f"({ref} okunamadı)", "diff", theme="ansi_dark"))

    @work(thread=True, exclusive=True, group="git-commit")
    def commit_yukle(self, oid: str) -> None:
        self.app.call_from_thread(self.query_one("#git-commit", Static).update,
                                  Text(gm.commit_ayrinti(self.kok, oid)))

    # --- işlem çalıştırma ----------------------------------------------------

    def calistir(self, ad: str, islem, *args, sonra=None) -> None:
        """Yazan işi iş parçacığında çalıştırır; sonucu durum satırına yazar ve yeniler."""
        if self.mesgul:
            self.app.notify(f"önce '{self.mesgul}' bitsin", severity="warning")
            return
        self.mesgul = ad
        self.durum_yaz(Text(f"⟳ {ad}…", style="bold yellow"))
        self._calistir(ad, islem, args, sonra)

    @work(thread=True, group="git-yaz")
    def _calistir(self, ad: str, islem, args, sonra) -> None:
        try:
            sonuc, hata = islem(self.kok, *args), False
        except gi.Cakisma as cakisma:
            sonuc, hata = f"{cakisma} · " + ", ".join(cakisma.dosyalar[:5]), True
        except c.Hata as h:
            sonuc, hata = str(h), True
        self.app.call_from_thread(self._bitti, sonuc, hata, sonra)

    def _bitti(self, sonuc: str, hata: bool, sonra) -> None:
        self.mesgul = ""
        self.bildir(sonuc, hata)
        if sonra and not hata:
            sonra()
        self.yenile()

    def onayla(self, soru: str, evet: str, ne_yapilacak) -> None:
        self.app.push_screen(OnayEkrani(soru, evet), lambda cevap: cevap and ne_yapilacak())

    # --- değişiklikler -------------------------------------------------------

    def action_bosluk(self) -> None:
        odak = self.focused.id if self.focused else ""
        if odak == "git-calisma":
            if f := self.secili_dosya("git-calisma"):
                self.calistir(f"hazırla {f.yol}", gi.hazirla, [f.yol])
        elif odak == "git-hazir":
            if f := self.secili_dosya("git-hazir"):
                self.calistir(f"geri al {f.yol}", gi.geri_al_hazirligi, [f.yol])
        elif odak == "git-dallar":
            self.dal_degistir()
        elif odak == "git-stashler":
            self.stash_uygula()

    @on(DataTable.RowSelected, "#git-calisma")
    @on(DataTable.RowSelected, "#git-hazir")
    @on(DataTable.RowSelected, "#git-dallar")
    @on(DataTable.RowSelected, "#git-stashler")
    def satir_enter(self, olay: DataTable.RowSelected) -> None:
        olay.data_table.focus()
        self.action_bosluk()

    def action_hepsini_hazirla(self) -> None:
        if not self.g:
            return
        d = self.g.degisiklik
        yollar = [f.yol for f in d.calisma] + [f.yol for f in d.cakisma]
        if not yollar:
            self.bildir("hazırlanacak değişiklik yok")
            return
        self.calistir("hepsini hazırla", gi.hazirla, list(dict.fromkeys(yollar)))

    def action_hazirligi_geri_al(self) -> None:
        if self.g and self.g.degisiklik.hazir:
            self.calistir("hazırlığı geri al", gi.geri_al_hazirligi, [f.yol for f in self.g.degisiklik.hazir])

    def action_commit_yaz(self) -> None:
        self.query_one("#git-sekmeler", TabbedContent).active = "git-deg"
        if self.g and not self.g.degisiklik.hazir and not self.g.suren:
            self.app.notify("Hazırlanmış dosya yok: önce ␣ ya da a ile hazırla.", severity="warning")
        self.query_one("#git-mesaj", Input).focus()

    @on(Input.Submitted, "#git-mesaj")
    def commit_gonder(self) -> None:
        kutu = self.query_one("#git-mesaj", Input)
        mesaj = kutu.value.strip()
        if not mesaj:
            self.app.notify("Commit mesajı yaz.", severity="warning")
            return

        def temizle() -> None:
            kutu.value = ""
            self.tablo("git-calisma").focus()

        self.calistir("commit", gi.commit, mesaj, sonra=temizle)

    def action_amend(self) -> None:
        if not self.g or not self.g.durum or not gi.head_var(self.kok):
            return
        son = c.son_commit(self.kok)
        uyari = "\n\n⚠ Bu commit zaten push'lanmış olabilir: düzeltmek geçmişi değiştirir." \
            if self.g.durum.upstream and not self.g.durum.onde else ""

        def mesaj_geldi(mesaj: str | None) -> None:
            if mesaj:
                self.onayla(f"Son commit düzeltilsin mi (amend)?\n  {son.oid} {son.konu}\n→ {mesaj}\n"
                            f"Hazırlanan dosyalar da eklenir.{uyari}", "Düzelt (e)",
                            lambda: self.calistir("amend", gi.commit, mesaj, True))

        self.app.push_screen(GirdiEkrani("Son commit'in yeni mesajı:", son.konu if son else ""), mesaj_geldi)

    def action_duzenle(self) -> None:
        f = self.secili_dosya()
        hedef = str(Path(self.kok) / f.yol) if f else self.kok
        try:
            self.baslat(e.vscode_komutu(hedef))
        except c.Hata as hata:
            self.bildir(str(hata), hata=True)
            return
        self.bildir(f"VS Code'da açılıyor: {f.yol if f else self.kok}")

    # --- dallar --------------------------------------------------------------

    def secili_dal(self) -> str | None:
        return self.secili_anahtar("git-dallar")

    def _kart_uyarisi(self, dal: str) -> str:
        if not self.g:
            return ""
        try:
            kartlar = c.devir_oku(self.kok).kartlar
        except c.Hata:
            return ""
        aktif = [ad for ad, k in kartlar.items() if k.get("dal") == dal and k.get("durum") in ("aktif", "beklemede")]
        return f"\n\n⚠ devir: {', '.join(aktif)} bu dalda çalışıyor görünüyor." if aktif else ""

    def dal_degistir(self) -> None:
        dal = self.secili_dal()
        if not dal or not self.g:
            return
        if self.g.durum and dal == self.g.durum.dal:
            self.bildir(f"zaten {dal} dalındasın")
            return
        if dal in self.g.wt_dallari:
            self.bildir(f"{dal} başka bir worktree'de açık ({self.g.wt_dallari[dal]}); orada çalış", hata=True)
            return
        self._calisan_varsa_sor(lambda: self.calistir(f"{dal} dalına geç", gi.dal_degistir, dal))

    def _calisan_varsa_sor(self, yap) -> None:
        """Klasörde asistan çalışırken dal değişirse dosyalar altından değişir; önce sorar."""
        calisan = c.calisan_sohbetler(self.kok)
        if not calisan:
            yap()
            return
        liste = "\n".join(f"  • {x['ajan']}: {x['gorev'] or 'görev yazılmamış'}" for x in calisan[:5])
        self.onayla(f"Bu klasörde çalışan görünüyor:\n{liste}\n\nDal değişirse dosyalar da değişir. Yine de geçilsin mi?",
                    "Dal değiştir (e)", yap)

    def action_yeni_dal(self) -> None:
        nereden = self.g.durum.dal if self.g and self.g.durum and self.g.durum.dal else "HEAD"

        def ad_geldi(ad: str | None) -> None:
            if ad:
                self._calisan_varsa_sor(lambda: self.calistir(f"dal oluştur {ad}", gi.dal_olustur, ad))

        self.app.push_screen(GirdiEkrani(f"Yeni dalın adı ({nereden} üzerinden oluşturulup geçilir):",
                                         ipucu="ör. ozellik/giris-ekrani"), ad_geldi)

    def action_birlestir(self) -> None:
        if self.aktif_sekme() != "git-dal":
            self.query_one("#git-sekmeler", TabbedContent).active = "git-dal"
            self.tablo("git-dallar").focus()
            self.app.notify("Birleştirilecek dalı seç, sonra m.")
            return
        dal, acik = self.secili_dal(), self.g.durum.dal if self.g and self.g.durum else ""
        if not dal or dal == acik:
            self.bildir("açık dal dışında bir dal seç", hata=True)
            return
        self.onayla(f"'{dal}' dalı açık dal '{acik}' içine birleştirilsin mi?\n(git merge --no-edit {dal})\n\n"
                    "Çakışma çıkarsa birleştirme yarım kalır: dosyaları çöz, hazırla, commit'le ya da x ile iptal et."
                    + self._kart_uyarisi(acik), "Birleştir (e)",
                    lambda: self.calistir(f"{dal} → {acik} birleştir", gi.birlestir, dal))

    def action_birlesmeyi_iptal(self) -> None:
        if not self.g or self.g.suren != "birleştirme":
            self.bildir("süren bir birleştirme yok")
            return
        self.onayla("Yarım kalan birleştirme iptal edilsin mi? (git merge --abort)\n"
                    "Çakışma çözümleri dahil birleştirmeden gelen değişiklikler geri alınır.", "İptal et (e)",
                    lambda: self.calistir("birleştirmeyi iptal et", gi.birlesmeyi_iptal_et))

    def action_sil(self) -> None:
        odak = self.focused.id if self.focused else ""
        if odak == "git-stashler" or (self.aktif_sekme() == "git-stash" and odak != "git-dallar"):
            ref = self.secili_anahtar("git-stashler")
            if ref:
                self.onayla(f"{ref} silinsin mi? (git stash drop)\nSaklanan değişiklikler geri gelmez.",
                            "Sil (e)", lambda: self.calistir(f"{ref} sil", gi.stash_sil, ref))
            return
        if self.aktif_sekme() != "git-dal":
            self.app.notify("Silmek için Dallar (2) ya da Stash (3) sekmesinde bir satır seç.")
            return
        dal = self.secili_dal()
        if dal:
            self.onayla(f"'{dal}' dalı silinsin mi? (git branch -d)\nAna dala girmemişse git reddeder; "
                        "zorla silme yok." + self._kart_uyarisi(dal), "Sil (e)",
                        lambda: self.calistir(f"dal sil {dal}", gi.dal_sil, dal))

    # --- stash ---------------------------------------------------------------

    def action_stash_kaydet(self) -> None:
        if self.g and self.g.degisiklik.bos:
            self.bildir("saklanacak değişiklik yok")
            return

        def mesaj_geldi(mesaj: str | None) -> None:
            if mesaj is not None:
                self.calistir("stash", gi.stash_kaydet, mesaj)

        self.app.push_screen(GirdiEkrani("Değişiklikler saklansın (stash, izlenmeyenler dahil). Mesaj (isteğe bağlı):",
                                         bos_olabilir=True, tamam="Sakla (Enter)"), mesaj_geldi)

    def stash_uygula(self) -> None:
        if ref := self.secili_anahtar("git-stashler"):
            self.calistir(f"{ref} uygula", gi.stash_uygula, ref)

    def action_stash_al(self) -> None:
        if self.aktif_sekme() != "git-stash":
            return
        if ref := self.secili_anahtar("git-stashler"):
            self.calistir(f"{ref} pop", gi.stash_al, ref)

    # --- uzak ----------------------------------------------------------------

    def action_uzak(self, ne: str) -> None:
        islem = {"fetch": gi.fetch, "pull": gi.pull, "push": gi.push}[ne]
        self.calistir(f"git {ne}", islem)

    # --- gezinme -------------------------------------------------------------

    def action_sekme(self, kimlik: str) -> None:
        self.query_one("#git-sekmeler", TabbedContent).active = kimlik
        self.sekmeye_odaklan(kimlik)

    def action_sekme_kaydir(self, yon: int) -> None:
        sira = ["git-deg", "git-dal", "git-stash", "git-gecmis"]
        self.action_sekme(sira[(sira.index(self.aktif_sekme()) + yon) % len(sira)])

    @on(TabbedContent.TabActivated, "#git-sekmeler")
    def sekme_degisti(self, olay: TabbedContent.TabActivated) -> None:
        if olay.pane and olay.pane.id:
            self.sekmeye_odaklan(olay.pane.id)

    def action_geri(self) -> None:
        if self.focused and self.focused.id == "git-mesaj":
            self.tablo("git-calisma").focus()
            return
        if self.mesgul:
            self.app.notify(f"'{self.mesgul}' sürüyor; bitince çık.", severity="warning")
            return
        self.dismiss(None)

    def action_rehber(self) -> None:
        self.app.push_screen(RehberEkrani())


class GitUygulamasi(AracApp):
    """`pano git [yol]`: git ekranını tek başına açar; ekran kapanınca çıkar."""
    TITLE = "pano git"
    CSS = EKRAN_CSS

    def __init__(self, kok: str, panel: str | None = None, baslat=None) -> None:
        super().__init__()
        self.kok, self.panel, self.baslat_ = kok, panel, baslat

    def on_mount(self) -> None:
        try:
            baslik = c.kisa_ad(self.kok, c.ana_klasor(self.kok))
            ad = f"{Path(c.ana_klasor(self.kok)).name} / {baslik}"
        except c.Hata:
            ad = Path(self.kok).name
        self.push_screen(GitEkrani(self.kok, ad, self.panel, self.baslat_), lambda _: self.exit())
