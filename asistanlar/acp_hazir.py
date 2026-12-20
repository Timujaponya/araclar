"""Hazır ACP (Agent Client Protocol) adaptör tanımları (C98)."""
from .acp import AcpOturumu


class GeminiAcpOturum(AcpOturumu):
    BASLIK = "Gemini CLI (ACP)"
    KISA = "Gemini"
    KOMUT = "gemini"
    DENENEN = "0.1"
    KIPLER = {"planla": "plan", "sor": "ask", "duzenle": "edit"}


class OpenCodeAcpOturum(AcpOturumu):
    BASLIK = "OpenCode (ACP)"
    KISA = "OpenCode"
    KOMUT = "opencode"
    DENENEN = "0.1"
    KIPLER = {"planla": "plan", "sor": "ask", "duzenle": "edit"}


HAZIR_ACP = {
    "gemini-acp": GeminiAcpOturum,
    "opencode-acp": OpenCodeAcpOturum,
}
