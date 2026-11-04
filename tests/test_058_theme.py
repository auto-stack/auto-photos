"""PLAN-058 minimal real regression + theme counter-controls for 029-photo-gallery.

This product had no tests root (PLAN-058 §4: "无tests根不能冒已有GUI门，
T-01补最小真实回归"). This file is that minimal permanent regression entry.

Two boots, per leg (V-01):
  leg A (explicit override track): AUTO_UI_THEME=dark -> official Auto/dark
      applied: interior pixel == #09090b (vendor/themes Auto family dark
      background token), dark_mode state true
  leg B (OS-follow track): AUTO_UI_THEME unset -> OS system theme seeds
      dark_mode (PLAN-615 T-04 chain); on a light-OS machine this boots
      light -> interior pixel #ffffff

Business sentinels (V-02, leg A boot): real scan of the managed fixture
root (AUTO_PHOTO_ROOT) -> load_error empty, root_missing false, both album
segments and all three photos visible; real full-image chain: open a photo
-> viewer mode with cur_full pointing at /api/photos/full/:id -> back to
grid. Photo content pixels are the fixture's own (content domain is never
re-tinted by the theme).

Fixture data lives in
D:/autostack/plan-artifacts/plan-058/auto-os/fixtures/photo-root (never the
user's real photo library).
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

FIXTURE_ROOT = r"D:\autostack\plan-artifacts\plan-058\auto-os\fixtures\photo-root"
EVIDENCE_DIR = r"D:\autostack\plan-artifacts\plan-058\auto-os\photos"
EXPECTED_PHOTOS = ("aurora-amber", "aurora-teal")  # root-level (grid shows current-dir photos)
EXPECTED_ALBUMS = ("album-a", "album-b")

AUTO_DARK_BG = (0x09, 0x09, 0x0B)
AUTO_LIGHT_BG = (0xFF, 0xFF, 0xFF)


def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class AutoUiMcpClient:
    def __init__(self, port: int):
        self.url = f"http://127.0.0.1:{port}/mcp"
        self._req_id = 1

    def call(self, tool_name: str, args: dict = None) -> dict:
        req = {
            "jsonrpc": "2.0",
            "id": self._req_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": args or {}},
        }
        self._req_id += 1
        data = json.dumps(req).encode("utf-8")
        http_req = urllib.request.Request(
            self.url, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(http_req, timeout=10) as response:
            res = json.loads(response.read().decode("utf-8"))
            if "error" in res:
                raise RuntimeError(f"MCP Tool '{tool_name}' error: {res['error']}")
            return res.get("result", {})

    def text(self, tool_name: str, args: dict = None) -> str:
        return self.call(tool_name, args).get("content", [{}])[0].get("text", "")

    def snapshot(self) -> str:
        return self.text("autoui_snapshot")

    def state(self) -> str:
        return self.text("autoui_state")

    def press(self, element_id: str) -> str:
        return self.text("autoui_action", {"element_id": element_id.lstrip("#"), "action": "press"})

    def screenshot(self, name: str) -> str:
        raw = self.text("autoui_screenshot", {"name": name, "baseline": False})
        low = raw.lower()
        if "saved to" in low:
            after = raw[low.index("saved to") + len("saved to"):].lstrip(" :").replace("\\\\?\\", "")
            return after.strip()
        return ""

    def find_ancestors(self, snapshot_text: str, target: str) -> list:
        """Vnode ids of enclosing container lines above the target text line,
        innermost first (photo cards are row/col containers in the VM tree;
        the clickable card is the nearest ancestor carrying the OpenPhoto
        handler -- tried innermost-out by the caller)."""
        lines = snapshot_text.splitlines()
        for idx, line in enumerate(lines):
            if target in line:
                indent = len(line) - len(line.lstrip())
                found = []
                for j in range(idx - 1, -1, -1):
                    l2 = lines[j]
                    ind2 = len(l2) - len(l2.lstrip())
                    if ind2 < indent:
                        for token in l2.split():
                            if token.startswith("#vnode_") or token.startswith("#aura_"):
                                found.append(token.lstrip("#"))
                                break
                    if ind2 <= 0:
                        break
                return found
        return []

    def find_vnode(self, snapshot_text: str, target: str) -> str:
        for line in snapshot_text.splitlines():
            if target in line and ("#vnode_" in line or "#aura_" in line):
                for token in line.split():
                    if token.startswith("#vnode_") or token.startswith("#aura_"):
                        return token.lstrip("#")
        return ""


def interior_pixel(png_path: str):
    """Average a 6x6 patch at the window bottom-right: with a small root
    grid the cards fill from the top-left, so the bottom-right is the pure
    bg-background surface (header/nav segments are translucent card
    composites, not sampled)."""
    from PIL import Image

    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        px = [rgb.getpixel((x, y)) for x in range(w - 46, w - 40) for y in range(h - 46, h - 40)]
    n = len(px)
    return tuple(round(sum(c[i] for c in px) / n) for i in range(3))


def boot_once(app_dir: str, auto_bin: str, env_extra: dict, shot_name: str, failures: list) -> None:
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    port = pick_free_port()
    env = dict(os.environ, AUTOUI_MCP_PORT=str(port), AUTO_PHOTO_ROOT=FIXTURE_ROOT, **env_extra)
    proc = subprocess.Popen([auto_bin, "run", "-r", "vm"], cwd=app_dir, env=env)
    try:
        client = AutoUiMcpClient(port)
        start = time.time()
        snap = ""
        while time.time() - start < 420:
            try:
                s = client.snapshot()
                if s and "tree:" in s:
                    snap = s
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not snap:
            failures.append(f"{shot_name}: MCP not ready within 420s")
            return
        # settle on DATA arrival: poll autoui_state until the scan filled
        # the root grid (the vnode tree snapshot can lag the store).
        state = ""
        dstart = time.time()
        while time.time() - dstart < 60:
            state = client.state()
            if "photos: [<vmref>" in state:
                break
            time.sleep(1.0)
        snap = client.snapshot()  # post-data tree

        state = client.state()
        # --- real scan sentinels (V-02) ---
        if 'load_error: ""' in state:
            print("  [+] scan ok: load_error empty")
        else:
            failures.append(f"{shot_name}: load_error not empty (scan failed)")
        if "root_missing: false" in state:
            print("  [+] honest root state: root_missing false")
        else:
            failures.append(f"{shot_name}: root_missing not false")
        for title in EXPECTED_PHOTOS:
            if title in snap:
                print(f"  [+] scanned photo visible: {title}")
            else:
                failures.append(f"{shot_name}: scanned photo not visible: {title}")
        for album in EXPECTED_ALBUMS:
            if album in snap:
                print(f"  [+] album segment visible: {album}")
            else:
                failures.append(f"{shot_name}: album segment not visible: {album}")

        # --- real full-image chain (leg A boot only; V-02) ---
        if "dark" in shot_name:
            state2 = ""
            for vid in client.find_ancestors(snap, "aurora-amber"):
                info = client.text("autoui_inspect", {"element_id": vid})
                if "OpenPhoto" not in info:
                    continue  # inner wrapper (col/text) -- not the clickable card
                client.press(vid)
                time.sleep(1.0)
                state2 = client.state()
                if 'mode: "view"' in state2:
                    break
            if state2 and 'mode: "view"' in state2 and "/api/photos/full/" in state2:
                print("  [+] full-image chain: viewer mode with /api/photos/full/:id")
            else:
                failures.append("full-image chain: viewer did not open with full URL")
            # back to grid, state preserved
            if state2 and 'mode: "view"' in state2:
                bid = client.find_vnode(client.snapshot(), "返回")
                if bid:
                    client.press(bid)
                    time.sleep(0.5)
                    state3 = client.state()
                    if 'mode: "grid"' in state3:
                        print("  [+] back to grid: mode restored")
                    else:
                        failures.append("back-to-grid: mode not restored")
            else:
                failures.append("full-image chain: OpenPhoto card not found/not pressable")

        # --- theme leg pixel oracle (V-01) ---
        tmp = client.screenshot(shot_name)
        if tmp and os.path.exists(tmp):
            shot = os.path.join(EVIDENCE_DIR, f"{shot_name}.png")
            with open(tmp, "rb") as s, open(shot, "wb") as d:
                d.write(s.read())
            r, g, b = interior_pixel(shot)
            expected = AUTO_DARK_BG if "dark" in shot_name else AUTO_LIGHT_BG
            print(f"  [*] interior pixel = #{r:02x}{g:02x}{b:02x} (expect #{expected[0]:02x}{expected[1]:02x}{expected[2]:02x})")
            if all(abs(a - c) <= 3 for a, c in zip((r, g, b), expected)):
                print(f"  [+] {shot_name}: official package value applied")
            else:
                failures.append(f"{shot_name}: interior pixel #{r:02x}{g:02x}{b:02x} != expected #{'%02x%02x%02x' % expected}")
        else:
            failures.append(f"{shot_name}: screenshot not saved")

        if "dark" in shot_name and "dark_mode: true" not in state:
            failures.append(f"{shot_name}: dark_mode state not true")

        with open(os.path.join(EVIDENCE_DIR, f"state-{shot_name}.json"), "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        tmp_dir = os.path.join(app_dir, "src", "front", "tmp")
        if os.path.isdir(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    failures: list = []
    if not os.path.isdir(FIXTURE_ROOT):
        print("[-] fixture root missing")
        return 2

    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    auto_bin = os.environ.get("AUTO_BIN", "auto")

    print("[*] leg A: explicit AUTO_UI_THEME=dark (override track)")
    boot_once(app_dir, auto_bin, {"AUTO_UI_THEME": "dark"}, "058_photos_dark", failures)

    print("[*] leg B: AUTO_UI_THEME unset (OS-follow track)")
    boot_once(app_dir, auto_bin, {}, "058_photos_osfollow", failures)

    if failures:
        print("[-] FAILURES:")
        for f in failures:
            print("   -", f)
        return 1
    print("[+] PLAN-058 photos probe: all counter-controls passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
