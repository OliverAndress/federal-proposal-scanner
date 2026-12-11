"""Record the demo walkthrough as a video with on-screen captions.

    python -m fps &                      # app running in real mode (outputs cached by scripts/evaluate.py)
    python scripts/record_demo.py        # writes docs/demo/demo.webm (+ demo.mp4 if ffmpeg is installed)

Start from an empty .state/ so the library check and the volume are created on camera. Keep .cache/ so
every agent step replays instantly and the recording is identical each time.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

CAPTION_JS = """(t) => {
  let el = document.getElementById('demo-cap');
  if (!el) {
    el = document.createElement('div'); el.id = 'demo-cap';
    el.style.cssText = 'position:fixed;left:50%;bottom:26px;transform:translateX(-50%);max-width:880px;z-index:9999;' +
      'background:rgba(18,22,64,.94);color:#fff;font:600 19px/1.45 "Public Sans",system-ui,sans-serif;padding:14px 22px;' +
      'border-radius:8px;box-shadow:0 10px 30px rgba(0,0,0,.25);text-align:center;transition:opacity .25s';
    document.body.appendChild(el);
  }
  el.style.opacity = t ? 1 : 0; if (t) el.textContent = t;
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--chrome", default=None, help="path to Chrome/Chromium if Playwright's browser isn't installed")
    ap.add_argument("--pace", type=float, default=1.0, help="multiply all pauses (1.2 = slower)")
    args = ap.parse_args()
    out = ROOT / "docs" / "demo"
    raw = out / "raw"
    shutil.rmtree(raw, ignore_errors=True)
    raw.mkdir(parents=True, exist_ok=True)

    def pause(s):
        time.sleep(s * args.pace)

    with sync_playwright() as p:
        launch = {"args": ["--no-sandbox"]}
        if args.chrome:
            launch["executable_path"] = args.chrome
        b = p.chromium.launch(**launch)
        ctx = b.new_context(viewport={"width": 1440, "height": 860}, record_video_dir=str(raw),
                            record_video_size={"width": 1440, "height": 860})
        pg = ctx.new_page()

        def cap(text, hold=3.2):
            pg.evaluate(CAPTION_JS, text)
            pause(hold)

        def click(sel, wait=0.8):
            pg.locator(sel).first.scroll_into_view_if_needed()
            pg.locator(sel).first.click()
            pause(wait)

        pg.goto(args.url + "/#library")
        pg.evaluate("localStorage.clear()")
        pg.goto(args.url + "/#library")
        pg.wait_for_selector("main h1")
        cap("Meridian, a 240-person federal IT contractor, has 10 past contracts: status reports, CPARS evaluations and old proposals.", 4.5)

        cap("Between bids, the agent reads every file and checks each contract record.", 2.5)
        click("button[data-act=scan]")
        pg.wait_for_selector(".health", timeout=300000)
        pause(1)
        cap("Most records have something a proposal manager should know about before citing them.", 3.5)

        click("[data-lib='c02-ntra-govcloud']", 1.0)
        pg.mouse.wheel(0, 380)
        cap("Here it caught an old proposal claiming 99.99% availability. Every status report says 99.95%.", 3.5)
        q = pg.locator("tr.detail button.quote").first
        q.click()
        pause(1)
        cap("Every finding links to the exact passage it came from.", 3.5)

        click("[data-lib='c02-ntra-govcloud']", 0.4)
        click("[data-lib='c06-fba-fedramp-ato']", 0.8)
        pg.mouse.wheel(0, 300)
        cap("On this contract, the reference contact retired. His email bounces.", 3)
        fu = pg.locator("button[data-act^='followup']").first
        if fu.count():
            fu.scroll_into_view_if_needed()
            fu.click()
            pg.wait_for_selector("#modal[open] pre", timeout=180000)
            cap("The agent drafts the follow-up to the program manager. A person sends it; the agent never emails anyone.", 4.5)
            pg.locator("#modal [data-close]").click()
            pause(0.5)

        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.locator("main").evaluate("m => m.scrollTo(0, m.scrollHeight)")
        cap("An RFP drops: Enterprise IT Service Desk and Cloud Operations Support.", 2.5)
        click("button[data-act=newproj]", 1.2)
        click("button[data-act=intake]")
        pg.wait_for_selector("#f-max", timeout=300000)
        pause(0.8)
        cap("The agent reads Sections L and M: up to 3 references, 5-year recency, size thresholds, 4 scope areas.", 4)
        pg.locator("[data-rfp]").nth(1).click()
        pause(1)
        cap("Each rule links to the RFP sentence it came from, so a person can check it before anything is searched.", 4)

        click("button[data-act=confirmreq]", 1.0)
        cap("Now the agent searches each scope area, and searches again where the evidence is thin.", 2.5)
        click("button[data-act=match]")
        pg.wait_for_selector("[data-pick]", timeout=300000)
        pause(1)
        cap("Every contract gets a score for each scope area, with reasons and evidence.", 3.5)
        pg.locator(".note").first.scroll_into_view_if_needed()
        cap("Contract value is hidden from the agent: the biggest, best-rated contract does the wrong kind of work, so it ranks low.", 4.5)
        pg.locator("tr.ineligible").first.scroll_into_view_if_needed()
        cap("The legacy service desk would be a great match, but code rules it out: it ended outside the RFP's recency window.", 4.5)

        click("button[data-act=draft]")
        pg.wait_for_selector(".doc", timeout=400000)
        pause(1)
        cap("One narrative per reference, written only from that contract's documents.", 3)
        pg.locator(".doc .claim.cited").nth(8).scroll_into_view_if_needed()
        pg.locator(".doc .claim.cited").nth(8).click()
        pause(1)
        cap("Click any statement to see the exact passage it cites.", 3.5)
        fl = pg.locator(".doc .claim.flagged")
        if fl.count():
            fl.first.scroll_into_view_if_needed()
            fl.first.click()
            cap("Gaps and conflicts stay visible as placeholders. The agent doesn't guess.", 4)

        click("button[data-act=goreview]", 1.2)
        cap("Review asks only for what matters: each record issue, each flag, and the numbers in each statement.", 4)
        # Show a number check with the dwell timer.
        for i in range(25):
            if pg.locator("#confirm-num").count():
                break
            if pg.locator("[data-cflag$='|acknowledge']").count():
                note = "Called the PM; confirmed and updated the record on file." if i else ""
                if i == 0:
                    cap("A record issue needs a written note saying what was done about it.", 3)
                    note = "Called Marcus Bell (PM); he confirmed the details and updated the record."
                pg.fill("#cf-note", note)
                pg.locator("[data-cflag$='|acknowledge']").click()
            elif pg.locator("[data-flag$='|remove']").count():
                if i < 4:
                    cap("A placeholder can't be waved through: edit it or remove the statement.", 3)
                pg.locator("[data-flag$='|remove']").click()
            pause(0.9)
        if pg.locator("#confirm-num").count():
            cap("Numbers are highlighted next to their source. Confirm unlocks only after the source has been on screen.", 4.5)
            pg.wait_for_selector("#confirm-num:not([disabled])", timeout=20000)
            pg.locator("#confirm-num").click()
            pause(1.2)
            cap("There's no 'approve all'. The source log records who confirmed what, and how long they looked.", 4)
        # Fast-forward the rest. Clicking this quickly trips the tool's own "slow down" warning, which is the point.
        pg.evaluate(CAPTION_JS, "Sped up for this video. Notice the tool's 'slow down' warning: every confirmation time goes into the source log.")
        for _ in range(80):
            if pg.locator("[data-act=gosubmit]").count():
                break
            if pg.locator("#confirm-num").count():
                pg.wait_for_selector("#confirm-num:not([disabled])", timeout=20000)
                pg.locator("#confirm-num").click()
            elif pg.locator("[data-setpoc]").count():
                pg.fill("#poc-text", "Jordan Reyes, Contracting Officer's Representative, jordan.reyes@agency.example.gov, 202-555-0147")
                pg.fill("#poc-note", "Confirmed by phone with the Contracts team for this demo.")
                pg.locator("[data-setpoc]").click()
            elif pg.locator("[data-cflag$='|acknowledge']").count():
                pg.fill("#cf-note", "Confirmed with the program manager; record updated.")
                pg.locator("[data-cflag$='|acknowledge']").click()
            elif pg.locator("[data-flag$='|remove']").count():
                pg.locator("[data-flag$='|remove']").click()
            pause(0.35)

        cap("Meridian's data never mixes with any other customer's.", 2.5)
        pg.select_option("#tenant-select", "northwind")
        pause(1.2)
        pg.locator("main").evaluate("m => m.scrollTo(0, m.scrollHeight)")
        pg.fill("#q", "GovCloud availability service desk")
        pg.locator("button[data-act=search]").click()
        pause(1.2)
        cap("Signed in as a different company, searching for Meridian's work finds nothing.", 3.5)
        pg.select_option("#tenant-select", "meridian")
        pause(1.2)
        pg.goto(args.url + "/#submit")
        pause(2)
        cap("Exports unlock once everything is resolved: a Word file plus a source log for every statement.", 4)
        pg.locator("#cost-panel").scroll_into_view_if_needed()
        pause(1.5)
        cap("Measured cost of this volume is shown here. That's well under the cost of one proposal-hour.", 4)
        cap("Federal Proposal Scanner: the agent does the reading, and people make the decisions.", 4)
        pg.evaluate(CAPTION_JS, "")
        pause(0.8)
        video = pg.video.path()
        ctx.close()
        b.close()

    final = out / "demo.webm"
    shutil.move(video, final)
    shutil.rmtree(raw, ignore_errors=True)
    print("wrote", final)
    if shutil.which("ffmpeg"):
        mp4 = out / "demo.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(final), "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)], check=True)
        print("wrote", mp4)


if __name__ == "__main__":
    sys.exit(main())
