"""화면이 읽을 데이터 파일을 만드는 코드. 원자료를 두는 곳(DEFAULT_ROOT)은 scripts/genrank_collect.py에서 읽는다."""
import sys
from pathlib import Path

SCRIPTS = str(Path(__file__).resolve().parent.parent / "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
