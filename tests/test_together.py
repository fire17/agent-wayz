"""The scripts of the page share one room: a name that two of them declare stops the second one from starting, and each file alone looks fine. Needs node."""
import json, shutil, subprocess
from pathlib import Path
import pytest

PAGE = Path(__file__).parents[1] / "agentwaze" / "page"; node = shutil.which("node")

@pytest.mark.skipif(not node, reason="node is not here")
@pytest.mark.parametrize("name", ["app.html"])
def test_no_two_scripts_declare_the_same_name(name):
    files = [s.split('"')[0] for s in (PAGE / name).read_text(encoding="utf-8").split('<script src="')[1:]]
    js = """const vm = require('vm'), fs = require('fs'), dir = process.argv[1], ctx = vm.createContext({}), bad = [];
    for (const f of process.argv.slice(2)) { const src = fs.readFileSync(dir + '/' + f, 'utf8');
      try { new vm.Script(src, { filename: f }).runInContext(ctx, { timeout: 5000 }); } catch (e) { if (e instanceof SyntaxError || e.name === 'SyntaxError') bad.push(f + ': ' + e.message); } }
    console.log(JSON.stringify(bad));"""
    # a script that fails for want of a browser has declared its names all the same: they are taken before its first line runs
    got = subprocess.run([node, "-e", js, str(PAGE), *files], capture_output=True, text=True, timeout=60); assert not got.returncode, got.stderr[-800:]
    assert json.loads(got.stdout) == []
