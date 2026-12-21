"""Gemini CLI adaptörü (ACP). Deneysel: bu depoda gerçek sürümle henüz denenmedi."""
from .acp import AcpOturumu


class GeminiOturumu(AcpOturumu):
    BASLIK = "Gemini CLI"
    KISA = "Gemini"
    SIRA, HARF, RENK = 40, "G", "#1a73e8"
    KOMUT = "gemini"
    ARGLAR = ("--acp",)
    DENEYSEL = True
    KIPLER = {"planla": "plan", "sor": "default"}


ADAPTOR = GeminiOturumu
