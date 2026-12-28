"""버전 계산과 배포 절차를 외부 연결 없는 임시 Git 저장소에서 검사합니다."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from app_version import ROOT, app_version


@unittest.skipUnless(shutil.which("git"), "Git required")
class VersionTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo = self.root / "work"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "CarryDeck test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgSign", "false")
        self.git("config", "tag.gpgSign", "false")
        (self.repo / "VERSION").write_text("0.0.0\n")
        shutil.copy(ROOT / "app_version.py", self.repo)
        shutil.copy(ROOT / ".gitignore", self.repo)
        (self.repo / "scripts").mkdir()
        shutil.copy(ROOT / "scripts/release.sh", self.repo / "scripts")
        self.git("add", ".")
        self.git("commit", "-qm", "initial")
        self.git("tag", "build-abcdef")
        self.git("switch", "-qc", "develop")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def test_annotated_versions_only(self):
        self.assertEqual(app_version(self.repo), "0.0.0")
        self.git("tag", "-a", "v0.1.9", "-m", "release")
        self.assertEqual(app_version(self.repo), "0.1.9")
        for tag in ("v0.1.10-rc1", "v01.2.3", "v0.1.11+4"):
            self.git("commit", "--allow-empty", "-qm", "development")
            self.git("tag", "-a", tag, "-m", "unrelated")
        self.git("tag", "v0.1.99")
        self.assertEqual(app_version(self.repo), "0.1.9+3")
        self.git("tag", "-a", "v0.1.10", "-m", "release")
        self.assertEqual(app_version(self.repo), "0.1.10")

    def test_without_git(self):
        (self.root / "VERSION").write_text("0.1.0+2\n")
        self.assertEqual(app_version(self.root), "0.1.0+2")

    @unittest.skipUnless(shutil.which("bash"), "Bash required")
    def test_release(self):
        remote = self.root / "origin.git"
        self.git("init", "--bare", "-q", str(remote))
        self.git("remote", "add", "origin", str(remote))
        self.git("push", "-q", "origin", "main", "develop")
        (self.repo / "tests").mkdir()

        def release(version, succeeds=False):
            result = subprocess.run(["bash", "scripts/release.sh", version], cwd=self.repo,
                                    input="y\n", capture_output=True, text=True,
                                    env=dict(os.environ, PYTHON=sys.executable))
            self.assertEqual(result.returncode == 0, succeeds, result.stdout + result.stderr)

        release("0.1.0")  # 변경 사항이 없음
        self.git("commit", "--allow-empty", "-qm", "add feature")
        release("v0.1.0")
        check = self.repo / "tests/test_check.py"
        check.write_text("import unittest\nclass Check(unittest.TestCase):\n    def test_ok(self): self.fail()\n")
        self.git("add", ".")
        self.git("commit", "-qm", "failing test")
        release("0.1.0")
        self.assertEqual((self.repo / "VERSION").read_text(), "0.0.0\n")
        self.assertEqual(self.git("status", "--porcelain"), "")
        check.write_text(check.read_text().replace("self.fail()", "self.assertTrue(True)"))
        self.git("commit", "-qam", "fix test")
        release("0.1.0", True)
        self.assertEqual(self.git("cat-file", "-t", "v0.1.0"), "tag")
        self.assertEqual(self.git("log", "-1", "--format=%s"), "chore(release): 0.1.0")
        for ref in ("main", "origin/main", "origin/develop", "v0.1.0^{}"):
            self.assertEqual(self.git("rev-parse", ref), self.git("rev-parse", "develop"))
        release("0.1.0")
        release("0.1.1")
        self.git("commit", "--allow-empty", "-qm", "fix feature")
        self.assertEqual(app_version(self.repo), "0.1.0+1")
        release("0.0.9")
        release("0.1.1", True)
        self.assertEqual(app_version(self.repo), "0.1.1")
