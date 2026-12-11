"""Record the ~80-second demo: a real House RFP arrives as Meridian's SECOND volume.

    python -m fps &                          # app in real mode, outputs cached by scripts/evaluate.py
    python scripts/record_demo_short.py      # writes docs/demo/demo-80s.mp4 (needs ffmpeg)

Start from an empty .state/. Before recording, the script prepares Meridian's first volume (FBA-27) and
reviews it through the same API the Review buttons use, so the camera opens on the second volume and its
carried-over checks. Captions read the real counts from the app, so they always match the screen.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from record_demo import CAPTION_JS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONTACT = "Jordan Reyes, Contracting Officer's Representative, jordan.reyes@agency.example.gov, 202-555-0147"


def api(base, path, body=None, method=None):
    req = urllib.request.Request(base + path, method=method or ("POST" if body is not None else "GET"),
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "X-Tenant": "meridian"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


def finish_review(base, pid):
    """Work the queue item by item, with the same rules the UI enforces (dwell, notes, no bulk approval)."""
    for _ in range(400):
        g = api(base, f"/api/projects/{pid}")["gate"]
        if g["ready"]:
            return
        if g.get("required_open"):
            r = g["required_open"][0]
            body = ({"kind": "set_contact", "contract_id": r["contract_id"], "contact": CONTACT,
                     "note": "Confirmed by phone with the Contracts team."} if r["type"] == "required_poc" else
                    {"kind": "ack_length", "contract_id": r["contract_id"], "note": "Checked in Word: fits on one page."})
        elif g["contract_flags_open"]:
            f = g["contract_flags_open"][0]
            body = {"kind": "resolve_contract_flag", "flag_id": f["id"], "action": "acknowledge",
                    "note": "Confirmed with the program manager; record updated."}
        elif g["flags_open"]:
            f = g["flags_open"][0]
            body = {"kind": "resolve_flag", "claim_id": f["claim_id"], "flag_index": f["flag_index"], "action": "remove"}
        else:
            body = {"kind": "confirm_statement", "claim_id": g["numbers_pending"][0]["claim_id"], "dwell_ms": 4000}
        api(base, f"/api/projects/{pid}/review", body)
    raise RuntimeError("review did not finish")


def prepare_volume_one(base):
    api(base, "/api/library/scan", {})
    pid = api(base, "/api/projects", {"rfp_id": "FBA-27-R-0012"})["id"]
    api(base, f"/api/projects/{pid}/intake", {})
    api(base, f"/api/projects/{pid}/requirements", {"confirm": True}, method="PUT")
    api(base, f"/api/projects/{pid}/match", {})
    api(base, f"/api/projects/{pid}/draft", {})
    finish_review(base, pid)
    api(base, f"/api/projects/{pid}/checklist", {"refs": True, "consent": True, "sign": True}, method="PUT")
    return pid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--chrome", default=None)
    args = ap.parse_args()
    base = args.url
    out = ROOT / "docs" / "demo"
    raw = out / "raw-short"
    shutil.rmtree(raw, ignore_errors=True)
    raw.mkdir(parents=True, exist_ok=True)

    print("Preparing volume 1 (FBA-27) off camera…")
    prepare_volume_one(base)

    with sync_playwright() as p:
        launch = {"args": ["--no-sandbox"]}
        if args.chrome:
            launch["executable_path"] = args.chrome
        b = p.chromium.launch(**launch)
        warm = b.new_page()
        warm.goto(base + "/#library")
        warm.evaluate("localStorage.clear()")
        warm.close()

        ctx = b.new_context(viewport={"width": 1440, "height": 860}, record_video_dir=str(raw),
                            record_video_size={"width": 1440, "height": 860})
        pg = ctx.new_page()

        def cap(text, hold):
            pg.evaluate(CAPTION_JS, text)
            time.sleep(hold * 1.2)  # a little extra reading time

        pg.goto(base + "/#library")
        pg.wait_for_selector(".health")

        # 0-10 s: the library catches problems between bids
        pg.click("[data-lib='c02-ntra-govcloud']")
        pg.mouse.wheel(0, 380)
        time.sleep(0.3)
        pg.locator("tr.detail button.quote").first.click()
        cap("Between bids, the agent checks every contract record. Here it caught an old proposal claiming 99.99% uptime; the records say 99.95%.", 6.5)

        # 10-20 s: a REAL RFP arrives
        pg.locator("main").evaluate("m => m.scrollTo(0, m.scrollHeight)")
        pg.select_option("#rfp-pick", "HOUSE-OAM25035S")
        pg.click("button[data-act=newproj]")
        time.sleep(0.6)
        pg.click("button[data-act=intake]")
        pg.wait_for_selector("#f-max", timeout=300000)
        pg.locator("[data-rfp]").nth(1).click()
        cap("A real RFP: the U.S. House's 2025 IT support solicitation (used as an example). The agent reads its rules; each links to the House's sentence.", 6.5)

        # 20-30 s: search & score
        pg.click("button[data-act=confirmreq]")
        time.sleep(0.5)
        pg.click("button[data-act=match]")
        pg.wait_for_selector("[data-pick]", timeout=300000)
        pg.locator(".note").first.scroll_into_view_if_needed()
        cap("It scores every contract against the House's scope. Contract value is hidden from the agent, and recency is checked by code.", 6.5)

        # 30-40 s: cited draft
        pg.locator("button[data-act=draft]").scroll_into_view_if_needed()
        pg.click("button[data-act=draft]")
        pg.wait_for_selector(".doc", timeout=400000)
        pg.locator(".doc .claim.cited").nth(6).scroll_into_view_if_needed()
        pg.locator(".doc .claim.cited").nth(6).click()
        cap("Every statement cites its source. Click one to see the exact passage.", 4.5)

        # 40-55 s: review memory (the payoff)
        pg.click("button[data-act=goreview]")
        time.sleep(0.8)
        info = pg.evaluate("""() => { const P = S.project, q = queue();
            const carried = Object.values(P.drafts).flatMap(d => d.claims).filter(c => c.carried && !c.removed).length
              + Object.values(P.drafts).flatMap(d => d.contract_flags).filter(f => f.resolved && f.resolved.carried).length
              + Object.values(P.drafts).flatMap(d => d.claims).filter(c => c.attested && c.attested.carried).length;
            return { carried, left: q.length }; }""")
        if pg.locator("[data-showcarried]").count():
            pg.click("[data-showcarried]")
            time.sleep(0.4)
        n, left = info["carried"], info["left"]
        cap(f"It gets faster with use: {n} checks carried over from Meridian's earlier FBA-27 volume. Same facts, unchanged sources, confirmed by Dana.", 6.5)
        cap(f"So this review is {left} items instead of {left + n}. Any carried item can be sent back for a fresh check.", 5)

        # 55-63 s: new facts are still checked fresh
        if pg.locator("[data-showcarried]").count():
            pg.click("[data-showcarried]")
        q = pg.evaluate("queue().findIndex(x => x.kind === 'numbers')")
        if q is not None and q >= 0:
            pg.evaluate(f"S.reviewIdx = {q}; render()")
            time.sleep(0.3)
            cap("New facts still get a fresh check, side by side with the source. Confirm unlocks only after you've looked.", 3.5)
            pg.wait_for_selector("#confirm-num:not([disabled])", timeout=20000)
            pg.locator("#confirm-num").click()
            time.sleep(1.0)

        # 63-70 s: isolation (review finished between scenes)
        pg.evaluate(CAPTION_JS, "")
        pid = pg.evaluate("S.project.id")
        finish_review(base, pid)
        pg.select_option("#tenant-select", "northwind")
        time.sleep(0.9)
        pg.locator("main").evaluate("m => m.scrollTo(0, m.scrollHeight)")
        pg.fill("#q", "service desk Tier 1 availability")
        pg.locator("button[data-act=search]").click()
        cap("Each company is isolated: signed in as another contractor, Meridian's records can't be found.", 4.5)

        # 70-80 s: export and the closing numbers
        pg.select_option("#tenant-select", "meridian")
        time.sleep(0.9)
        pg.goto(base + "/#submit")
        time.sleep(0.8)
        cap("Once every item is reviewed, export unlocks, with a source log of who confirmed what.", 4)
        pg.locator("#cost-panel").scroll_into_view_if_needed()
        cost = pg.evaluate("api(`/api/usage?project_id=${S.project.id}`).then(u => u.cost_usd)")
        cents = max(1, round(float(cost or 0) * 100))
        cap(f"Model cost for this whole volume: {cents} cents. The agent does the reading; people make the decisions.", 4.5)
        pg.evaluate(CAPTION_JS, "")
        time.sleep(0.4)
        video = pg.video.path()
        ctx.close()
        b.close()

    webm = out / "demo-80s.webm"
    shutil.move(video, webm)
    shutil.rmtree(raw, ignore_errors=True)
    print("wrote", webm)
    if shutil.which("ffmpeg"):
        mp4 = out / "demo-80s.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)], check=True)
        webm.unlink()
        print("wrote", mp4)


if __name__ == "__main__":
    main()
