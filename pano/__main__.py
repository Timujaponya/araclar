"""`python pano` veya kurulu `pano` komutu."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from komutlar import main  # noqa: E402

sys.exit(main())
