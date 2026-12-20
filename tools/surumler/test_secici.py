import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import secici


class TestSecici(unittest.TestCase):
    def test_main_her_zaman_commit(self):
        kayit = b"main\tabc\t.\ntest/base\tdef\t\ntest/deneme\t123\t.\n"
        with patch.object(secici, "git", side_effect=[kayit, b" M pencere/web/index.html"]):
            veri = secici.dallar(".")
        self.assertEqual(veri["main"], ("abc", None))
        self.assertEqual(veri["test/deneme"], ("123", Path(".")))
        self.assertEqual(veri["test/base"], ("def", None))

    def test_ayri_profil(self):
        with tempfile.TemporaryDirectory() as dizin:
            kok = Path(dizin)
            web = kok / "pencere/web"
            web.mkdir(parents=True)
            sayfa = web / "index.html"
            sayfa.write_text('<nav id="yan"></nav>', encoding="utf8")
            sunucu = kok / "pencere/sunucu.py"
            sunucu.write_text('Path.home() / ".config" / "araclar"', encoding="utf8")
            eski = kok / "pano/cekirdek.py"
            eski.parent.mkdir()
            eski.write_text("subprocess.run(args, capture_output=True, env=ortam)", encoding="utf8")
            secici.hazirla(kok, "test/abc&def", kok / "profil")
            self.assertIn("CREATE_NO_WINDOW", eski.read_text("utf8"))
            self.assertIn("test/abc&amp;def", sayfa.read_text("utf8"))
            self.assertNotIn("Path.home()", sunucu.read_text("utf8"))
            self.assertIn("profil", sunucu.read_text("utf8"))
            with self.assertRaises(ValueError):
                secici.hazirla(kok, "test/ikinci", kok / "profil")


if __name__ == "__main__":
    unittest.main()
