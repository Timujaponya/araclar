"""İsteğe bağlı sistem tepsisi (system tray) denetleyicisi (C57)."""
from __future__ import annotations


class SistemTepsisi:
    """pystray varsa sistem tepsisi simgesi açar; yoksa sessizce devre dışı kalır."""

    def __init__(self, baslik: str = "Araçlar", ac_islevi=None, cik_islevi=None):
        self.baslik = baslik
        self.ac_islevi = ac_islevi
        self.cik_islevi = cik_islevi
        self.durum = "hazır"
        self.etkin = False
        self._simge = None

    def baslat(self) -> bool:
        try:
            import pystray  # type: ignore
        except ImportError:
            self.etkin = False
            return False
        self.etkin = True
        self._simge = pystray
        return True

    def durum_guncelle(self, yeni_durum: str) -> None:
        self.durum = yeni_durum

    def kapat(self) -> None:
        self.etkin = False
        self._simge = None
