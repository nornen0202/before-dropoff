"""원자료로 다시 만든 것이 저장소의 data/derived와 바이트까지 같은지. 원자료가 없거나 REBUILD=1이 아니면 건너뛴다(1~2분)."""
import os
import tempfile
import unittest
from pathlib import Path

from genrank_collect import DEFAULT_ROOT

from pipeline import build_pets as B

DATA = Path(__file__).parents[2] / "data" / "derived"


@unittest.skipUnless(Path(DEFAULT_ROOT, "public").is_dir(), "원자료(GenRank 응답과 인허가 CSV)가 없어 다시 만들기 시험을 건너뜁니다")
@unittest.skipUnless(os.environ.get("REBUILD"), "REBUILD=1을 주지 않아 다시 만들기 시험을 건너뜁니다")
class Rebuild(unittest.TestCase):
    def check(self, kind):
        with tempfile.TemporaryDirectory() as d:
            index, built, _ = B.build(DEFAULT_ROOT, kind)
            B.write(index, built, Path(d))
            files = {f.name: f.read_bytes() for f in Path(d).glob("*.json")}
        folder = DATA / f"pets-{kind}"
        self.assertEqual(set(files), {f.name for f in folder.glob("*.json")})
        for name, body in files.items():
            self.assertTrue(body == (folder / name).read_bytes().replace(b"\r\n", b"\n"), f"{kind}/{name}이 다릅니다")

    def test_boarding(self):
        self.check("boarding")

    def test_grooming(self):
        self.check("grooming")


if __name__ == "__main__":
    unittest.main()
