"""Build the Urban Pass data.

Usage: python -m urbanpass [--days N] [--start YYYY-MM-DD] [--out DIR]
Defaults: 7 days starting today (Berlin), written to wordpress/urban-pass/data/.
"""
import argparse
import datetime as dt
import json
from pathlib import Path

from . import catalog, match, stations, usc, wellpass, wellpass_auth

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "wordpress" / "urban-pass" / "data"


def berlin_today():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    return (now + dt.timedelta(hours=match._berlin_offset(now.date().isoformat()))).date()


STATIONS = []


def studio_record(p):
    u, w = p["usc"], p["wellpass"]
    code, label = match.wellpass_status(w)
    features = catalog.studio_features(u, w)
    return {
        "name": u["name"], "wp_name": w["name"], "street": w["street"] or u["street"], "district": u["district"],
        "lat": w.get("lat"), "lng": w.get("lng"), "disciplines": u["disciplines"], "plans": u["plans"],
        "usc_url": f"{usc.BASE}/venues/{u['slug']}", "wp_url": w["url"], "wp_status": code, "wp_label": label,
        "booking": features["booking"],
        "website": w.get("website") or "", "terms": (w.get("terms") or "")[:800],
        "platforms": ["USC", "Wellpass"], **features,
        "gym_id": w.get("gym_id"),
        "near": stations.nearest(w.get("lat"), w.get("lng"), STATIONS),
    }


def plus1_record(w):
    """Compact Wellpass Plus1 studio for the "friend has Wellpass Plus1" mode."""
    booking = w.get("external_booking") or ""
    return {
        "n": w.get("name") or w["slug"], "street": w.get("street", ""), "lat": w.get("lat"), "lng": w.get("lng"),
        "url": w.get("url", ""), "booking": booking or w.get("website", ""), "ext": bool(booking),
        "app": bool(w.get("in_app_booking")), "act": w.get("activities") or [],
        "d": catalog.discount_text(w.get("terms", "")), "terms": (w.get("terms") or "")[:400],
        "near": stations.nearest(w.get("lat"), w.get("lng"), STATIONS),
    }


def compact_class(c):
    w = c["wellpass"]
    wc = w.get("wp_class") or {}
    return {
        "id": c["id"], "t": c["title"], "c": c["category"], "s": c["start"], "e": c["end"], "st": c["venue_slug"],
        "pl": c["plans"], "u": c["spots_left"], "img": c.get("image", ""), "ok": w["confirmed"],
        "w": wc.get("spots"), "act": w["activity_listed"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--start", default=None)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    first = dt.date.fromisoformat(args.start) if args.start else berlin_today()
    dates = [(first + dt.timedelta(days=i)).isoformat() for i in range(args.days)]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    print("USC venues ...", flush=True)
    venues = usc.venues()
    print(f"  {len(venues)}\nWellpass studios ...", flush=True)
    wp = wellpass.berlin()
    print(f"  {len(wp)}")
    print("Stations ...", flush=True)
    STATIONS.extend(stations.berlin())
    pairs = match.match_studios(venues, wp)
    best = {}
    for p in pairs:
        if p["usc"]["slug"] not in best or p["score"] > best[p["usc"]["slug"]]["score"]:
            best[p["usc"]["slug"]] = p
    studios = {slug: studio_record(p) for slug, p in best.items()}
    print(f"Shared studios: {len({s['wp_url'] for s in studios.values()})}")

    # Wellpass Plus1: a separate membership that works at Plus1 partners. For "my friend has Plus1"
    # we need every Plus1 studio and the Wellpass app classes there (both people book in the Wellpass app).
    plus1 = [w for w in wp if w.get("plus1") and w.get("lat") is not None]
    plus1_gym_slug = {w["gym_id"]: w["slug"] for w in plus1 if w.get("in_app_booking") and w.get("gym_id")}
    print(f"Wellpass Plus1 studios: {len(plus1)} ({len(plus1_gym_slug)} with in-app classes)")

    sessions, checked = {}, False
    if wellpass_auth.logged_in():
        try:
            gyms = {s["gym_id"] for s in studios.values() if s["wp_status"] == "app" and s["gym_id"]}
            gyms |= set(plus1_gym_slug)
            sessions = match.wellpass_sessions(gyms, dates[0], len(dates), wellpass_auth.class_sessions)
            checked = True
        except wellpass_auth.AuthError as e:
            print(f"Skipping Wellpass class check: {e}")
    else:
        print("Not logged in to Wellpass - skipping class check.")

    days = []
    used = set()
    for date in dates:
        print(f"{date}: USC classes ...", flush=True)
        all_usc = usc.classes(date)
        joint = match.joint_classes(all_usc, pairs)
        n = match.confirm(joint, date, sessions) if checked else 0
        if checked:
            joint = [c for c in joint if c["wellpass"]["confirmed"] is not False]
        print(f"  {len(joint)} at shared studios, {n} on both schedules")
        used.update(c["venue_slug"] for c in joint)
        wp_day = sorted(({"k": plus1_gym_slug[g], "t": s["name"], "s": s["start"], "e": s["end"], "w": s["spots"]}
                         for g in plus1_gym_slug for s in sessions.get(g, {}).get(date, [])),
                        key=lambda x: (x["s"], x["t"]))
        (out / f"{date}.json").write_text(json.dumps(
            {"date": date, "classes": [compact_class(c) for c in joint], "wp": wp_day},
            ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        def slot(t):
            return "morning" if t < "12:00" else "midday" if t < "17:00" else "evening"
        usc_slots, both_slots = {"morning": 0, "midday": 0, "evening": 0}, {"morning": 0, "midday": 0, "evening": 0}
        for c in all_usc:
            if c["start"]:
                usc_slots[slot(c["start"])] += 1
        for c in joint:
            if c["wellpass"]["confirmed"] and c["start"]:
                both_slots[slot(c["start"])] += 1
        days.append({"date": date, "classes": len(joint), "confirmed": n, "usc_total": len(all_usc),
                     "usc_slots": usc_slots, "both_slots": both_slots})

    for old in out.glob("20??-??-??.json"):
        if old.stem not in dates:
            old.unlink()
    index = {
        "generated": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%MZ"), "city": "Berlin", "wellpass_checked": checked,
        "days": days, "stations": STATIONS,
        "totals": {"usc_venues": len(venues), "wp_studios": len(wp),
                   "shared_studios": len({s["wp_url"] for s in studios.values()}),
                   # for the landing-page Venn diagram: venues per Urban Sports plan, and how many also take Wellpass
                   "usc_plans": {pl: sum(1 for v in venues if pl in v["plans"]) for pl in ("Essential", "Classic", "Premium", "Max")},
                   "shared_plans": {pl: len({s["wp_url"] for s in studios.values() if pl in s["plans"]})
                                    for pl in ("Essential", "Classic", "Premium", "Max")}}, "studios": {k: {kk: vv for kk, vv in v.items() if kk != "gym_id"}
                                  for k, v in studios.items()},
        "courts": catalog.build_courts(venues, wp, pairs, usc.locations()),
        "plus1_places": catalog.build_plus1_places(wp, pairs),
        "wp_plus1": {w["slug"]: plus1_record(w) for w in plus1},
    }
    (out / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(dates)} days to {out}")


if __name__ == "__main__":
    main()
