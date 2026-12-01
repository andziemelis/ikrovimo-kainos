"""Add one live-status snapshot to the busy-times history and write the file the website reads.

Usage: python scripts/record_busy.py <snapshot.json> <folder>

<snapshot.json> comes from build_pl.py (BUSY_SNAPSHOT). <folder> holds the history and is the
busy-data branch of this repository, which the data bot force-pushes as a single commit:
  state-pl.json.gz   running averages: for every location and every hour of the week (Monday 0:00 = 0),
                     the share of working points in use, and how many samples that average is made of
  busy-pl.json       what the website reads: one character per hour of the week for each location,
                     "0"-"9" (share in use, 0 = quiet, 9 = all in use) or "-" (not enough samples yet)

Times are Polish local time (EIPA's timestamps carry the offset). The bot is scheduled every 30 minutes,
but GitHub runs it only about once an hour (~21 runs a day), so each hour of the week gets roughly one
sample a week. To show something within about 3 weeks, each hour is shown as a weighted average with the
hours on either side (1-2-1), once those three hours have MIN_N samples between them. That also smooths
the bars. The average weighs recent weeks more (at most CAP samples count), so it follows changes over time.
"""
import gzip, json, sys
from datetime import datetime, timezone
from pathlib import Path

CAP = 12            # newest ~6 weeks carry the average
MIN_N = 6           # samples an hour and its two neighbours need between them before it is shown (~3 weeks)
SLOTS = 7 * 24
MAX_AGE_H = 3       # a snapshot older than this is not recorded as "now"
MIN_POINTS = 200    # fewer working points with a known state than this: something is wrong, skip
MAX_IN_USE = 0.6    # more than this share in use across Poland: the status values are probably read reversed

README = """# Busy times (generated)

Written by the data bot (`scripts/record_busy.py` on `main`) on every data run (about hourly) and force-pushed as one commit.
Don't edit by hand. `busy-pl.json` is what the website reads; `state-pl.json.gz` holds the running averages.
Source: live point status in Poland's EIPA register (Urząd Dozoru Technicznego).
"""


def when(s):
    t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timestamp without a time zone")
    return t


def check(snap, now=None):
    """Return why this snapshot must not be recorded, or None if it's fine."""
    now = now or datetime.now(timezone.utc)
    gen = when(snap["generated"])
    if (now - gen).total_seconds() > MAX_AGE_H * 3600:
        return f"snapshot from {snap['generated']} is too old to count as now"
    known = sum(k for _, k in snap["loc"].values())
    in_use = sum(o for o, _ in snap["loc"].values())
    if known < MIN_POINTS:
        return f"only {known} working points with a known state"
    if in_use / known > MAX_IN_USE:
        return (f"{in_use} of {known} working points look in use ({in_use / known:.0%}); the status values are "
                "probably read the wrong way round (FREE in scripts/build_pl.py)")
    return None


def new_state(snap):
    return {"v": 1, "since": snap["generated"], "last": None, "samples": 0, "loc": {}}


def update(state, snap):
    """Add a snapshot to the running averages. Returns False if this snapshot was already recorded."""
    if state.get("last") == snap["generated"]:
        return False
    gen = when(snap["generated"])
    slot = gen.weekday() * 24 + gen.hour
    for key, (in_use, known) in snap["loc"].items():
        if known <= 0:
            continue
        avg, n = state["loc"].setdefault(key, [[0] * SLOTS, [0] * SLOTS])
        k = min(n[slot] + 1, CAP)
        avg[slot] = round(avg[slot] + (1000 * in_use / known - avg[slot]) / k)   # per mille
        n[slot] = k
    state["last"] = snap["generated"]
    state["samples"] = state.get("samples", 0) + 1
    return True


def hour_value(avg, n, i):
    """Share in use (0-1000) at hour i, pooled with the hours either side (weights 1-2-1), or None."""
    near = [((i + d) % SLOTS, 2 if d == 0 else 1) for d in (-1, 0, 1)]
    if sum(n[j] for j, _ in near) < MIN_N:
        return None
    w = sum(n[j] * k for j, k in near)
    return sum(avg[j] * n[j] * k for j, k in near) / w


def site_file(state, snap):
    loc = {}
    for key, (avg, n) in state["loc"].items():
        vals = [hour_value(avg, n, i) for i in range(SLOTS)]
        s = "".join("-" if v is None else str(min(9, round(v * 9 / 1000))) for v in vals)
        if s.strip("-"):
            loc[key] = s
    known = sum(k for _, k in snap["loc"].values())
    in_use = sum(o for o, _ in snap["loc"].values())
    return {"v": 1, "since": state["since"], "upd": state["last"], "minN": MIN_N, "samples": state["samples"],
            "now": {"networks": snap.get("networks"), "points": known, "inUse": in_use}, "loc": loc}


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    snap = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    folder = Path(sys.argv[2])
    problem = check(snap)
    if problem:
        sys.exit("Not recording: " + problem)
    state_path, site_path = folder / "state-pl.json.gz", folder / "busy-pl.json"
    state = json.loads(gzip.decompress(state_path.read_bytes())) if state_path.exists() else new_state(snap)
    if not update(state, snap):
        print("This snapshot is already recorded")
        return
    folder.mkdir(parents=True, exist_ok=True)
    state_path.write_bytes(gzip.compress(json.dumps(state, separators=(",", ":")).encode(), mtime=0))
    site = site_file(state, snap)
    site_path.write_text(json.dumps(site, separators=(",", ":")), encoding="utf-8")
    (folder / "README.md").write_text(README, encoding="utf-8")
    print(f"Recorded {snap['generated']}: {len(snap['loc'])} locations; {len(site['loc'])} have busy times so far "
          f"({state['samples']} samples since {state['since']})")


if __name__ == "__main__":
    main()
