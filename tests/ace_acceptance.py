"""ACE acceptance tests for `029-photo-gallery` (`D:/autostack/auto-photos`).

Exercises the real `auto-ui-tool --internal-vm-exec-ace` package lane with
synthetic valid PNGs, subdirectories, and corrupt image files under
`AUTO_PHOTO_ROOT`: directory scan, corrupt-file recovery, search/sort filtering,
photo viewer navigation, favorites + album switching, dark-mode theme toggle,
missing/empty root recovery, multi-instance isolation, and VM refusal.
"""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import struct
import subprocess
import tempfile
import time
import unittest
import zlib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_ENTRY = REPO_ROOT / "src" / "front" / "app.at"
DEFAULT_TOOL = pathlib.Path(
    r"D:\autostack\plan-artifacts\plan-064\auto-os\build\debug\auto-ui-tool.exe"
)


def resolve_tool_bin() -> pathlib.Path:
    env_bin = os.environ.get("AUTO_UI_ACE_BIN") or os.environ.get("AUTO_UI_TOOL_BIN")
    if env_bin:
        p = pathlib.Path(env_bin)
        if not p.is_file():
            raise FileNotFoundError(f"AUTO_UI_TOOL_BIN not found: {p}")
        return p
    if DEFAULT_TOOL.is_file():
        return DEFAULT_TOOL
    raise FileNotFoundError(
        f"auto-ui-tool.exe not found at {DEFAULT_TOOL}; set AUTO_UI_TOOL_BIN"
    )


def make_png(path: pathlib.Path, width: int = 8, height: int = 8, rgba: tuple[int, int, int, int] = (220, 80, 40, 255)) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    r, g, b, a = rgba
    row = b"\x00" + bytes([r, g, b, a]) * width
    raw = row * height
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def package_states(ev: dict, instance: int = 0) -> dict:
    sessions = ev.get("sessions") or []
    if not sessions:
        raise AssertionError("evidence missing sessions")
    pkg = sessions[0].get("package_states") or []
    if instance >= len(pkg):
        raise AssertionError(
            f"missing package_states[{instance}] (len={len(pkg)})"
        )
    return dict(pkg[instance])


def run_ace_photos(
    *,
    photo_root: pathlib.Path,
    script: str = "",
    hold_ms: int = 2500,
    min_frames: int = 5,
    tick_ms: int = 50,
    instances: int = 1,
    engine: str = "ace",
    expect_ok: bool = True,
) -> tuple[subprocess.CompletedProcess[str], dict | None]:
    tool = resolve_tool_bin()
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-photos-ace-"))
    ev_path = tmp_dir / "evidence.json"
    try:
        env = os.environ.copy()
        env["AUTO_UI_ENGINE"] = engine
        env["AUTO_PHOTO_ROOT"] = str(photo_root)
        env["AUTO_UI_EVIDENCE_PATH"] = str(ev_path)
        env["AUTO_UI_HOLD_MS"] = str(hold_ms)
        env["AUTO_UI_MIN_FRAMES"] = str(min_frames)
        env["AUTO_UI_TICK_INTERVAL_MS"] = str(tick_ms)
        env["AUTO_UI_INSTANCES"] = str(instances)
        if script:
            env["AUTO_UI_SCRIPT"] = script
        else:
            env.pop("AUTO_UI_SCRIPT", None)

        res = subprocess.run(
            [str(tool), "--internal-vm-exec-ace", str(APP_ENTRY)],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        ev = (
            json.loads(ev_path.read_text(encoding="utf-8"))
            if ev_path.is_file()
            else None
        )
        if expect_ok:
            if res.returncode != 0:
                raise AssertionError(
                    f"auto-ui-tool exited {res.returncode}\nstderr:\n{res.stderr}"
                )
            if ev is None:
                raise AssertionError(
                    f"evidence file missing\nstderr:\n{res.stderr}"
                )
            if ev.get("engine") != "package":
                raise AssertionError(
                    f"expected engine=='package', got {ev.get('engine')!r}"
                )
            if ev.get("errors"):
                raise AssertionError(f"unexpected ACE errors: {ev['errors']!r}")
        return res, ev
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


class PhotoGalleryAceAcceptanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="auto-photos-corpus-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        make_png(self.tmp / "alpha_sunset.png", width=12, height=8, rgba=(240, 120, 40, 255))
        time.sleep(0.02)
        make_png(self.tmp / "beta_mountain.png", width=16, height=12, rgba=(40, 120, 220, 255))
        make_png(self.tmp / "trips" / "coast.png", width=10, height=10, rgba=(40, 190, 140, 255))
        (self.tmp / "corrupt.png").write_bytes(b"not-a-valid-png-header")

    def test_favorites_survive_reopen_and_grid_zoom(self) -> None:
        from unittest.mock import patch

        state = self.tmp / "storage.json"
        state.write_text(json.dumps({"shell.theme": "dark"}), encoding="utf-8")
        with patch.dict(os.environ, {"AUTO_VM_STORAGE_FILE": str(state)}):
            for zoom in (2, 4):
                _, ev = run_ace_photos(
                    photo_root=self.tmp,
                    script=(
                        ("6:clickmsg:0:ToggleFav," if zoom == 2 else "")
                        + f"12:send:0:SetDensity:{zoom},16:send:0:SelectAlbum:favorites"
                    ),
                    hold_ms=25000,
                    min_frames=23,
                    tick_ms=90,
                )
                st = package_states(ev)
                self.assertEqual(st["density"], zoom)
                self.assertTrue(st["has_view"])
                self.assertIn("1 项内容", st["view_label"])
                saved = json.loads(state.read_text(encoding="utf-8"))
                self.assertEqual(saved["shell.theme"], "dark")
                self.assertEqual(len(json.loads(saved["photo-gallery.favs"])), 1)

    def test_01_scan_corrupt_recovery_search_sort_and_viewer(self) -> None:
        """Scan directory with corrupt PNG, filter/sort, open viewer, step next/prev, and return to grid."""
        _, ev_filter = run_ace_photos(
            photo_root=self.tmp,
            script="10:send:0:ToggleSort,14:send:0:SetSearch:sunset",
            hold_ms=15000,
            min_frames=3,
            tick_ms=50,
        )
        assert ev_filter is not None
        st_f = package_states(ev_filter)
        self.assertEqual(st_f["load_error"], "")
        self.assertFalse(st_f["root_missing"])
        self.assertTrue(st_f["has_view"])
        self.assertEqual(st_f["sort_dir"], "asc")
        self.assertIn("1 项内容", st_f["view_label"])
        self.assertIn("sunset", st_f["view_label"])

        # Open viewer on real scanned photo, step NextPhoto / PrevPhoto, then BackToGrid.
        _, ev_grid = run_ace_photos(
            photo_root=self.tmp,
            script=(
                "12:clickmsg:0:OpenPhoto,"
                "16:send:0:NextPhoto,"
                "20:send:0:PrevPhoto,"
                "24:send:0:BackToGrid"
            ),
            hold_ms=15000,
            min_frames=3,
            tick_ms=50,
        )
        assert ev_grid is not None
        st = package_states(ev_grid)
        self.assertEqual(st["mode"], "grid")
        self.assertNotEqual(st["cur_title"], "")

        # Verify viewer stays open in mode=="view" and advances to next photo.
        _, ev_view = run_ace_photos(
            photo_root=self.tmp,
            script="12:clickmsg:0:OpenPhoto,18:send:0:NextPhoto",
            hold_ms=15000,
            min_frames=3,
            tick_ms=50,
        )
        assert ev_view is not None
        st_view = package_states(ev_view)
        self.assertEqual(st_view["mode"], "view")
        self.assertNotEqual(st_view["cur_id"], "")
        self.assertNotEqual(st_view["cur_title"], st["cur_title"])

    def test_02_favorites_and_album_and_subdir_navigation(self) -> None:
        """ToggleFav + SelectAlbum('favorites') + NavigateDir('trips') + GoUp."""
        _, ev = run_ace_photos(
            photo_root=self.tmp,
            script=(
                "4:clickmsg:0:ToggleFav,"
                "16:send:0:SelectAlbum:favorites"
            ),
            hold_ms=15000,
            min_frames=20,
            tick_ms=50,
        )
        assert ev is not None
        st = package_states(ev)
        self.assertEqual(st["album"], "favorites")
        self.assertTrue(st["has_view"])
        self.assertIn("1 项内容", st["view_label"])

        _, ev_dir = run_ace_photos(
            photo_root=self.tmp,
            script="4:send:0:NavigateDir:trips,35:clickmsg:0:GoUp",
            hold_ms=15000,
            min_frames=40,
            tick_ms=100,
        )
        assert ev_dir is not None
        nav_rows = [
            row
            for row in (ev_dir.get("dispatch_log") or [])
            if row.get("msg") == "NavigateDir"
        ]
        self.assertTrue(nav_rows, ev_dir.get("dispatch_log"))
        nav_st = dict(nav_rows[-1].get("states") or [])
        self.assertEqual(nav_st.get("dir"), "trips")
        self.assertEqual(nav_st.get("album"), "all")
        self.assertEqual(nav_st.get("has_view"), "true")
        self.assertIn("1 项内容", nav_st.get("view_label", ""))

        st_dir = package_states(ev_dir)
        pkg_events = ev_dir.get("package_events") or []
        self.assertEqual(st_dir["dir"], "", f"events={pkg_events!r}")
        self.assertEqual(st_dir["album"], "all")
        self.assertTrue(st_dir["has_view"])
        self.assertIn("3 项内容", st_dir["view_label"])
        nav_ev = [e for e in pkg_events if e.get("msg") == "NavigateDir"]
        up_ev = [e for e in pkg_events if e.get("msg") == "GoUp"]
        self.assertTrue(nav_ev and nav_ev[-1].get("terminal") == "Ok", pkg_events)
        self.assertTrue(up_ev and up_ev[-1].get("terminal") == "Ok" and up_ev[-1].get("latched") is False, pkg_events)

    def test_03_theme_dark_mode_and_empty_missing_root_recovery(self) -> None:
        """PLAN-058 ToggleDark and graceful recovery on empty/missing AUTO_PHOTO_ROOT."""
        _, ev_dark = run_ace_photos(
            photo_root=self.tmp,
            script="12:send:0:ToggleDark",
            hold_ms=15000,
            min_frames=18,
            tick_ms=50,
        )
        assert ev_dark is not None
        self.assertFalse(package_states(ev_dark)["dark_mode"])

        empty_dir = self.tmp / "empty_sub"
        empty_dir.mkdir()
        _, ev_empty = run_ace_photos(
            photo_root=empty_dir,
            hold_ms=15000,
            min_frames=3,
            tick_ms=50,
        )
        assert ev_empty is not None
        self.assertFalse(package_states(ev_empty)["has_view"])

        missing_dir = self.tmp / "does_not_exist"
        _, ev_missing = run_ace_photos(
            photo_root=missing_dir,
            hold_ms=15000,
            min_frames=3,
            tick_ms=50,
        )
        assert ev_missing is not None
        self.assertTrue(package_states(ev_missing)["root_missing"])
        self.assertFalse(package_states(ev_missing)["has_view"])

    def test_04_multi_instance_isolation_and_negative_vm_rejected(self) -> None:
        """Two instances isolate dark_mode/sort_dir, and AUTO_UI_ENGINE=vm is rejected."""
        _, ev = run_ace_photos(
            photo_root=self.tmp,
            instances=2,
            script="10:send:0:ToggleDark,14:send:0:ToggleSort",
            hold_ms=15000,
            min_frames=20,
            tick_ms=50,
        )
        assert ev is not None
        st0 = package_states(ev, 0)
        st1 = package_states(ev, 1)
        self.assertFalse(st0["dark_mode"])
        self.assertEqual(st0["sort_dir"], "asc")
        self.assertTrue(st1["dark_mode"])
        self.assertEqual(st1["sort_dir"], "desc")

        res_vm, _ = run_ace_photos(
            photo_root=self.tmp,
            engine="vm",
            hold_ms=1000,
            min_frames=1,
            expect_ok=False,
        )
        self.assertNotEqual(res_vm.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
