"""The counter delivered in docs/beta/counter must stay green. Run its own unittest suite unchanged."""
import subprocess
import sys

from beta_demo.repository import LocalFileRepository


def test_counter_unittests_pass():
    counter_dir = LocalFileRepository().file_path("counter_dir")
    r = subprocess.run([sys.executable, "-m", "unittest", "-v", "test_counter"], cwd=counter_dir,
                       capture_output=True, text=True, timeout=300)
    print(r.stderr)
    assert r.returncode == 0, r.stderr
    assert "Ran 4 tests" in r.stderr and "OK" in r.stderr
