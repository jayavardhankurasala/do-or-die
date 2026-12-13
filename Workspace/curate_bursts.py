import json
from pathlib import Path

p = Path("E:/doordie/Workspace/all_frames_telemetry.json")
data = json.loads(p.read_text(encoding="utf-8"))

for slug, info in data.items():
    n_frames = info["meta"]["nb_frames"]
    pts_ms = info["pts_ms"]
    is_60 = info["meta"]["avg_fps"] > 45.0
    min_sep = 28 if is_60 else 18
    ev = info["events"]

    cands = []
    # Top 3 motion bursts (whip_pan / zoom_punch / glide)
    mb = sorted(ev["motion_bursts"], key=lambda x: -x["peak_speed_px_per_frame_720p"])
    for b in mb[:4]:
        cands.append((1000.0 + b["peak_speed_px_per_frame_720p"], b["peak_frame"], f"motion_{b['kind']}"))

    # Flash frames
    for f in ev["flash_frames"][:2]:
        cands.append((950.0 + f["delta_luma"] * 100.0, f["frame"], "flash_cut"))

    # Impact shakes
    sh = sorted(ev["impact_shakes"], key=lambda x: -x["peak_speed_px_f"])
    for s in sh[:2]:
        cands.append((900.0 + s["peak_speed_px_f"], s["start_frame"], "impact_shake"))

    # Object reveals (pop-ins, badges, X-rays)
    orv = sorted(ev["object_reveals"], key=lambda x: -(x["peak_fg_diff"] * 100.0 + x["badge_diff"] * 200.0))
    for o in orv[:4]:
        cands.append((800.0 + o["peak_fg_diff"] * 100.0 + o["badge_diff"] * 200.0, o["start_frame"], "object_reveal"))

    # Real caption pops (hold >= 8 frames so window stays on same word)
    cp = [c for c in ev["caption_events"] if c.get("hold_frames", 0) >= 8 and 0 < c.get("overshoot_pct", 0) <= 120]
    cp.sort(key=lambda x: -x.get("overshoot_pct", 0))
    for c in cp[:3]:
        cands.append((700.0 + c["overshoot_pct"], c["frame"], "caption_pop"))

    # Fillers if < 10
    for b in mb[4:10]:
        cands.append((500.0 + b["peak_speed_px_per_frame_720p"], b["peak_frame"], f"motion_{b['kind']}"))
    for o in orv[4:10]:
        cands.append((400.0 + o["peak_fg_diff"] * 100.0, o["start_frame"], "object_reveal"))

    cands.sort(key=lambda x: -x[0])
    chosen = []
    for score, f_idx, label in cands:
        if all(abs(f_idx - cb["center_frame"]) >= min_sep for cb in chosen):
            sf = max(1, min(n_frames - 15, f_idx - 7))
            chosen.append({
                "burst_rank": 0,
                "label": label,
                "center_frame": int(f_idx),
                "start_frame": int(sf),
                "end_frame": int(min(n_frames, sf + 15)),
                "timestamp_ms": pts_ms[f_idx - 1],
                "score": round(float(score), 2),
            })
        if len(chosen) >= 10:
            break
    chosen.sort(key=lambda x: x["start_frame"])
    for k, cb in enumerate(chosen):
        cb["burst_rank"] = k + 1
    info["top_10_burst_windows"] = chosen
    print(slug, [(c["label"], c["center_frame"]) for c in chosen])

p.write_text(json.dumps(data, indent=2), encoding="utf-8")
out = {k: {kk: vv for kk, vv in v.items() if kk not in ("pts_ms", "events")} for k, v in data.items()}
Path("E:/doordie/Workspace/telemetry_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print("Updated top_10_burst_windows.")
