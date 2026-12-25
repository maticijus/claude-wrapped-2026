"""Record cut.html as a vertical video with its voices and music. Output: claude-wrapped-2026-linkedin.mp4

The browser records picture only. Clip start times are logged from the page, and ffmpeg lays the same
audio files on that timeline (music looped under the voices at the page's level).
"""
import functools
import http.server
import json
import pathlib
import subprocess
import threading
import time

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
W, H = 1080, 1920  # cut_rec.html zooms the page 2.16x to fill it
MUSIC_VOL, TAIL = 0.14, 2.5


def main() -> None:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(HERE))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 8766), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    plays: list[tuple[float, str]] = []
    video_dir = HERE / "video_tmp"
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": W, "height": H},
                                  record_video_dir=str(video_dir),
                                  record_video_size={"width": 1080, "height": 1920})
        t0 = time.monotonic()
        page = ctx.new_page()
        page.expose_function("logPlay", lambda src: plays.append((time.monotonic() - t0, src)))
        page.add_init_script("""
            const orig = HTMLMediaElement.prototype.play;
            HTMLMediaElement.prototype.play = function () { window.logPlay(this.src.split('/').pop()); return orig.call(this); };
            window.__ended = false;
        """)
        page.goto("http://127.0.0.1:8766/cut_rec.html")
        page.wait_for_timeout(1500)
        cards = page.locator("section.card").count()
        box = page.locator("#startBtn").bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_function(f"document.getElementById('cardCounter').textContent.startsWith('{cards:02d}')", timeout=400000)
        last = [s for _, s in plays if s != "music.mp3"][-1]
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                             "csv=p=0", str(HERE / "audio" / last)]))
        page.wait_for_timeout(int((dur + TAIL) * 1000))
        total = time.monotonic() - t0
        ctx.close()
        webm = page.video.path()
        browser.close()
    server.shutdown()

    (HERE / "video_tmp" / "timeline.json").write_text(json.dumps({"plays": plays, "total": total, "webm": str(webm)}))
    voices = [(t, s) for t, s in plays if s != "music.mp3"]
    start = next(t for t, s in plays if s == "music.mp3")
    head = max(0.0, start - 0.6)  # trim the wait before the tap
    inputs, filters, mix = ["-stream_loop", "-1", "-i", str(HERE / "audio" / "music.mp3")], [], []
    filters.append(f"[1:a]volume={MUSIC_VOL},adelay={int(start * 1000)}:all=1[m]")  # input 0 is the picture
    mix.append("[m]")
    for i, (t, s) in enumerate(voices, 2):
        inputs += ["-i", str(HERE / "audio" / s)]
        filters.append(f"[{i}:a]adelay={int(t * 1000)}:all=1[v{i}]")
        mix.append(f"[v{i}]")
    filters.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0,atrim=0:{total:.2f},"
                   f"afade=t=out:st={total - 1.5:.2f}:d=1.5[a]")
    out = HERE / "claude-wrapped-2026-linkedin.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "warning", "-i", str(webm), *inputs, "-filter_complex",
                    ";".join(filters), "-map", "0:v", "-map", "[a]", "-ss", f"{head:.2f}", "-t", f"{total - head:.2f}",
                    "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(out)], check=True)
    print(json.dumps({"plays": [(round(t, 2), s) for t, s in plays], "total_s": round(total, 1), "out": str(out)}))


if __name__ == "__main__":
    main()
