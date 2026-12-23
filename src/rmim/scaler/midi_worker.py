"""Plays a note list into a MIDI port in real time. Runs under a Python that has python-rtmidi (the NeoCP / MusicAI one).

stdin line 1: {"port": "...", "bpm": 120, "lead": 4, "notes": [[pitch, start, duration, velocity, channel], ...]}   -> "ready"
stdin line 2: go                                                                                                     -> "done" + statistics
{"list": true} prints the ports and exits."""
import json
import sys
import time


def main():
    import mido
    job = json.loads(sys.stdin.readline())
    if job.get("list"):
        print(json.dumps({"inputs": mido.get_input_names(), "outputs": mido.get_output_names()}), flush=True)
        return
    names = mido.get_output_names()
    want = job["port"]
    name = next((n for n in names if n == want), None) or next((n for n in names if n.rsplit(" ", 1)[0] == want), None)
    if not name:
        print(json.dumps({"error": f"MIDI port '{want}' not found", "outputs": names}), flush=True)
        return
    ev = []
    for p, s, d, v, ch in job["notes"]:
        # a short gap: Scaler closes a note before the same pitch starts again
        ev += [(s, 1, mido.Message("note_on", note=p, velocity=v, channel=ch)), (s + max(d - .02, d * .8), 0, mido.Message("note_off", note=p, velocity=0, channel=ch))]
    ev.sort(key=lambda e: (e[0], e[1]))
    beat = 60.0 / job["bpm"]
    late = 0.0
    with mido.open_output(name) as out:
        print("ready", flush=True)
        if sys.stdin.readline().strip() != "go":
            return
        t0 = time.perf_counter() + job["lead"] * beat
        try:
            for b, _, m in ev:
                t = t0 + b * beat
                while (dt := t - time.perf_counter()) > 0:
                    time.sleep(dt - .002 if dt > .004 else 0)
                late = max(late, time.perf_counter() - t)
                out.send(m)
            time.sleep(.1)
        finally:
            for ch in {m.channel for _, _, m in ev}:
                out.send(mido.Message("control_change", control=123, value=0, channel=ch))
    print(json.dumps({"done": True, "events": len(ev), "max_late_ms": round(late * 1000, 2)}), flush=True)


if __name__ == "__main__":
    main()
