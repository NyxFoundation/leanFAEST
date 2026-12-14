"""Check that the RSS sampler includes a child launched by a non-main thread."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import unittest

from measure import tree_rss


class MeasureTests(unittest.TestCase):
    def test_should_include_child_when_spawned_from_non_main_thread(self):
        child = "import time; data=bytearray(16*1024*1024); print('ready',flush=True); time.sleep(2)"
        program = ("import subprocess,threading,sys\n"
                   "def work():\n"
                   f" p=subprocess.Popen([sys.executable,'-c',{child!r}],stdout=subprocess.PIPE,text=True)\n"
                   " p.stdout.readline(); print(p.pid,flush=True); p.wait()\n"
                   "t=threading.Thread(target=work); t.start(); t.join()\n")
        process = subprocess.Popen([sys.executable, "-c", program], stdout=subprocess.PIPE,
                                   text=True, start_new_session=True)
        try:
            pid = int(process.stdout.readline())
            status = (Path(f"/proc/{pid}") / "status").read_text()
            rss = next(int(line.split()[1])*1024 for line in status.splitlines() if line.startswith("VmRSS:"))
            self.assertGreater(tree_rss(process.pid), rss)
        finally:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait()
            process.stdout.close()


if __name__ == "__main__":
    unittest.main()
