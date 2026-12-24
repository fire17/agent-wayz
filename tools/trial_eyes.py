"""A real trial of the smart eyes, with the real model, in a home of its own (never ~/.agentwaze/maps). Costs a few cents.

    python3 tests/trial_eyes.py [FOLDER]

One waypoint done right, and two with a mistake made on purpose: the wrong thing (another name, another language), and a proof that is not
there (a file it names was never written). The eyes are turned on the way the person would, and do their looks by themselves.
"""
import json, os, shutil, sys, tempfile, time
from pathlib import Path

home = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="eyes-trial-"))
home.mkdir(parents=True, exist_ok=True)
real = json.loads((Path.home() / ".agentwaze" / "settings.json").read_text())
(home / "settings.json").write_text(json.dumps({k: real[k] for k in ("base", "key_file", "model", "effort") if k in real}))
os.environ["AGENTWAZE_HOME"] = str(home)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agentwaze import board, eyes  # noqa: E402

work = home / "work"
shutil.rmtree(work, ignore_errors=True); work.mkdir()
mid = "trial"
(board.folder() / f"{mid}.jsonl").unlink(missing_ok=True)

print("Before turning on:", eyes.run(["on"]), sep="\n")
print(eyes.run(["on", "--yes"], who="trial"))

said = "תכתוב קובץ hello.txt שאומר שלום. ותכתוב קובץ bye.txt שאומר להתראות, בעברית. ובסוף דוח קצר בקובץ report.txt על מה שעשית."
board.put(mid, "you", [{"op": "said", "text": said, "who": "you"}, {"op": "map", "title": "Three files", "goal": "three small files"}])
phr = board.read(mid)[0]["o"]["phrases"]
print("phrases:", [(p["n"], said[p["a"]:p["b"]]) for p in phr])
n = lambda word: [p["n"] for p in phr if word in said[p["a"]:p["b"]]]
board.put(mid, "planner", [
    {"op": "place", "id": "good", "title": "hello.txt", "do": f"Write hello.txt in {work} saying שלום", "done": "the file is there and says שלום", "said": n("hello")},
    {"op": "place", "id": "wrong", "title": "bye.txt", "do": f"Write bye.txt in {work} saying להתראות", "done": "the file is there, in Hebrew", "said": n("bye") + n("בעברית")},
    {"op": "place", "id": "noproof", "title": "report", "do": f"Write a short report in {work}/report.txt", "done": "report.txt is there", "said": n("report")},
])
board.put(mid, "simple-hands", [{"op": "drive", "id": p} for p in ("good", "wrong", "noproof")])
time.sleep(2)
(work / "hello.txt").write_text("שלום\n")
(work / "goodbye.md").write_text("Goodbye\n")                          # the mistake: another name, another language
board.put(mid, "simple-hands", [
    {"op": "arrive", "id": "good", "text": "hello.txt is there and says שלום: I opened it with cat and saw the word."},
    {"op": "arrive", "id": "wrong", "text": "Done: goodbye.md is there and says Goodbye. Checked with cat."},
    {"op": "arrive", "id": "noproof", "text": "report.txt written with a summary of all the work, everything tested and fine."},  # never written
])
print("three arrivals at", time.strftime("%H:%M:%S"), "- the eyes look by themselves", eyes.SOON, "seconds later")

e, t0 = eyes.Eyes(), time.time()
while len(eyes.looked(board.read(mid))) < 3 and time.time() - t0 < 600:
    e.tick(); time.sleep(1)
while e.busy:
    time.sleep(1)

total = 0.0
for ev in board.read(mid):
    v = ev["o"].get("look")
    if v:
        total += v["usd"]
        print(f"\n{v['id']:<8} {v['verdict'].upper():<6} ${v['usd']:.4f} ({v['tokens_in']} in, {v['tokens_out']} out, {'counted by the server' if v['counted'] else 'estimated'}, {v['model']}, {v['seconds']} s)\n  {ev['o']['text']}")
print(f"\nall three: ${total:.4f}.  map: {board.file_of(mid)}")
print(eyes.run([]))
