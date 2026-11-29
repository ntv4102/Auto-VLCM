"""
========================================================================================
   AUTO VLCM / MỘNG CHÍ TÔN (MỘNG KIẾM HIỆP) - CHUYÊN NGHIỆP THEO CHUẨN VIEAUTO / KYGIANG
========================================================================================
Tính năng nổi bật:
1. BACKGROUND MODE (KHÔNG CHIẾM CHUỘT / KHÔNG CHE KHUẤT):
   - Chụp màn hình ngầm bằng Windows GDI PrintWindow (DC Memory).
   - Click và Send Key ngầm bằng PostMessage Win32 API.
   - Chuột thật của bạn tự do 100% làm việc, lướt web, xem phim.

2. HỆ THỐNG NHẬN DIỆN MÔN PHÁI & COMBO SKILL ĐA NĂNG (THEO CHUẨN VIEAUTO):
   - Tự động quét thanh kỹ năng (Skill Bar Slots 1-5) để biết skill nào đã học.
   - Tự nhận diện / hỗ trợ cấu hình theo từng môn phái:
     * Bạch Đà Sơn (Độc công, Linh Xà, Cáp Mô Công)
     * Toàn Chân Giáo (Kiếm pháp, Tam Hoa, Thất Tinh)
     * Đào Hoa Đảo (Lạc Anh, Đạn Chỉ, Bích Hải)
     * Cổ Mộ Phái (Ngọc Nữ, Ám Nhiên, Cửu Âm)
     * Đoàn Thị (Lục Mạch Thần Kiếm, Nhất Dương Chỉ)
     * Cái Bang (Đả Cẩu Bổng, Hàng Long Thập Bát Chưởng)
   - Cho phép chọn nhiều skill cùng lúc, tùy chỉnh thứ tự combo và thời gian hồi chiêu (Cooldown).

3. NHIỆM VỤ & CHIẾN ĐẤU HOÀN THIỆN:
   - Tự động làm Nhiệm Vụ (Chính tuyến, Nhiệm vụ ngày 20 vòng, Tuần hoàn).
   - Phát hiện kẹt / đứng yên (Motion Detection) để tái kích hoạt tìm đường.
   - Tự động Bơm Máu / Mana theo phím gán trên giao diện, theo chu kỳ.
   - Nhặt đồ ngầm (Phím Space).
   - Tự Hồi Sinh tại chỗ / về thành khi chết.
   - Giao diện Tkinter hiện đại, Tab cấu hình trực quan, Phím tắt F9 (Chạy) / F10 (Dừng).
========================================================================================
"""

import os
import sys
import time
import json
import ctypes

# 1. THIẾT LẬP DESKTOP VÀ DPI AWARE TRƯỚC TIÊN (Trước khi bất kỳ GUI window nào được khởi tạo)
try:
    user32 = ctypes.windll.user32
    user32.SetProcessDPIAware()
    hdesk = user32.OpenDesktopW("default", 0, False, 0x01FF)
    if hdesk:
        user32.SetThreadDesktop(hdesk)
except Exception:
    pass

import re
import unicodedata
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from pathlib import Path

import cv2
import numpy as np
import win32gui
import win32con
import win32api
import win32ui

try:
    from pynput import keyboard
    HAS_PYNPUT = True
except ImportError:
    HAS_PYNPUT = False

BASE_DIR = Path(__file__).parent
TEMPLATES_DIR = BASE_DIR / "templates"
CONFIG_FILE = BASE_DIR / "config_vlcm.json"
SECTS_FILE = BASE_DIR / "sects_config.json"


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


class GameWindowCapture:
    """Xử lý chụp ảnh và tương tác chuột/phím nền với cửa sổ Game"""
    @staticmethod
    def get_windows():
        res = []
        try:
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            hdesk = user32.OpenDesktopW("default", 0, False, 0x01FF)
            if hdesk:
                user32.SetThreadDesktop(hdesk)

            WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def enum_cb(hwnd, lparam):
                try:
                    if user32.IsWindowVisible(hwnd):
                        length = user32.GetWindowTextLengthW(hwnd)
                        if length > 0:
                            buff = ctypes.create_unicode_buffer(length + 1)
                            user32.GetWindowTextW(hwnd, buff, length + 1)
                            title = buff.value.strip()

                            rect = wintypes.RECT()
                            user32.GetClientRect(hwnd, ctypes.byref(rect))
                            w = rect.right - rect.left
                            h = rect.bottom - rect.top

                            if (w > 200 and h > 200) or "Mộng" in title or "Kiếm Hiệp" in title:
                                res.append((hwnd, title, w, h))
                except Exception:
                    pass
                return True

            cb_instance = WNDENUMPROC(enum_cb)
            user32.EnumWindows(cb_instance, 0)
        except Exception:
            pass
        return res

    @staticmethod
    def capture_window(hwnd):
        """Chụp nền bên trong Client Area bằng PrintWindow DC Memory"""
        try:
            rect = win32gui.GetClientRect(hwnd)
            w = rect[2] - rect[0]
            h = rect[3] - rect[1]
            if w <= 0 or h <= 0:
                return None

            hwnd_dc = win32gui.GetWindowDC(hwnd)
            mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
            save_dc = mfc_dc.CreateCompatibleDC()

            bmp = win32ui.CreateBitmap()
            bmp.CreateCompatibleBitmap(mfc_dc, w, h)
            save_dc.SelectObject(bmp)

            ok = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 3)
            if not ok:
                ok = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 1)

            bmp_info = bmp.GetInfo()
            bmp_str = bmp.GetBitmapBits(True)
            img = np.frombuffer(bmp_str, dtype=np.uint8).reshape((bmp_info['bmHeight'], bmp_info['bmWidth'], 4))
            img = img[:, :, :3].copy()

            win32gui.DeleteObject(bmp.GetHandle())
            save_dc.DeleteDC()
            mfc_dc.DeleteDC()
            win32gui.ReleaseDC(hwnd, hwnd_dc)
            return img if ok else None
        except Exception:
            return None

    @staticmethod
    def get_deepest_child(hwnd, x, y):
        """Xác định cửa sổ con sâu nhất tại điểm (x, y)"""
        try:
            screen_pt = win32gui.ClientToScreen(hwnd, (x, y))
            while True:
                client_pt = win32gui.ScreenToClient(hwnd, screen_pt)
                child = win32gui.ChildWindowFromPoint(hwnd, client_pt)
                if not child or child == hwnd:
                    return hwnd, client_pt[0], client_pt[1]
                hwnd = child
        except Exception:
            return hwnd, x, y

    @classmethod
    def post_click(cls, hwnd, x, y, button="left", double=False):
        """Gửi sự kiện click chuột ngầm không chiếm chuột thật"""
        try:
            target_hwnd, cx, cy = cls.get_deepest_child(hwnd, x, y)
            lparam = win32api.MAKELONG(int(cx), int(cy))

            down_msg = win32con.WM_LBUTTONDOWN if button == "left" else win32con.WM_RBUTTONDOWN
            up_msg = win32con.WM_LBUTTONUP if button == "left" else win32con.WM_RBUTTONUP
            btn_flag = win32con.MK_LBUTTON if button == "left" else win32con.MK_RBUTTON

            win32gui.PostMessage(target_hwnd, win32con.WM_MOUSEMOVE, 0, lparam)
            win32gui.PostMessage(target_hwnd, down_msg, btn_flag, lparam)
            time.sleep(0.04)
            win32gui.PostMessage(target_hwnd, up_msg, 0, lparam)

            if double:
                time.sleep(0.06)
                win32gui.PostMessage(target_hwnd, down_msg, btn_flag, lparam)
                time.sleep(0.04)
                win32gui.PostMessage(target_hwnd, up_msg, 0, lparam)
            return True
        except Exception:
            return False

    @classmethod
    def _target_hwnd(cls, hwnd, x=None, y=None):
        if x is None or y is None:
            target_hwnd, _, _ = cls.get_deepest_child(hwnd, 10, 10)
            return target_hwnd
        target_hwnd, _, _ = cls.get_deepest_child(hwnd, int(x), int(y))
        return target_hwnd

    @classmethod
    def post_key(cls, hwnd, vk_code):
        """Gửi phím ngầm (WM_KEYDOWN / WM_KEYUP)"""
        return cls.post_key_at(hwnd, vk_code)

    @classmethod
    def post_key_at(cls, hwnd, vk_code, x=None, y=None):
        """Gửi phím ngầm tới cửa sổ con sâu nhất tại điểm x/y (nếu có)."""
        try:
            target_hwnd = cls._target_hwnd(hwnd, x, y)
            win32gui.PostMessage(target_hwnd, win32con.WM_KEYDOWN, vk_code, 0)
            time.sleep(0.03)
            win32gui.PostMessage(target_hwnd, win32con.WM_KEYUP, vk_code, 0)
            return True
        except Exception:
            return False

    @classmethod
    def post_text(cls, hwnd, text, x=None, y=None):
        """Gửi chuỗi ký tự ngầm bằng WM_CHAR, dùng để điền ô tìm tọa độ trên bản đồ."""
        try:
            target_hwnd = cls._target_hwnd(hwnd, x, y)
            for ch in str(text):
                win32gui.PostMessage(target_hwnd, win32con.WM_CHAR, ord(ch), 0)
                time.sleep(0.02)
            return True
        except Exception:
            return False


class AutoVLCMEngine:
    """Lõi xử lý tự động logic cho VLCM / Mộng Chí Tôn"""

    # Tên file mẫu (không dấu, viết thường) được coi là nút hoàn thành / trả nhiệm vụ.
    # Chỉ các mẫu này mới được tính là 1 vòng nhiệm vụ ngày, tránh đếm nhầm nút Nhận/Tiếp tục.
    COMPLETION_TEMPLATE_KEYS = ("hoanthanh", "hoan_thanh", "tra_nhiem", "tranhiem", "complete")
    # Tên file mẫu nút thoại NPC nói chung (nhận, trả, tiếp tục, đồng ý...).
    NPC_TEMPLATE_KEYS = ("npc", "nhan", "tieptuc", "dongy", "hoanthanh", "hoan_thanh", "tra_nhiem", "tranhiem", "complete")
    # Không đếm 2 vòng cách nhau dưới khoảng này (tránh đếm trùng cùng một hộp thoại).
    DAILY_COUNT_DEBOUNCE = 8.0
    # Ảnh mẫu tùy chọn để xác nhận đã về thành sau hồi sinh (vd city_tuongduong.png).
    CITY_TEMPLATE_KEYS = ("city_", "tuongduong", "tuong_duong", "bienkinh", "bien_kinh", "laman", "lam_an")
    # Ảnh mẫu tùy chọn cho giao diện bản đồ. Nếu có, engine ưu tiên bấm đúng vị trí ảnh mẫu;
    # nếu chưa có, engine dùng tỷ lệ tọa độ cấu hình trong config_vlcm.json.
    MAP_INPUT_TEMPLATE_KEYS = ("map_input", "map_search", "tim_toado", "toa_do", "toado")
    MAP_GO_TEMPLATE_KEYS = ("map_go", "map_teleport", "truyen_tong", "truyentong", "di_toi", "go_button")

    def __init__(self, hwnd, config, logger_cb, on_finished_cb=None):
        self.hwnd = hwnd
        self.cfg = config
        self.log = logger_cb
        self.on_finished_cb = on_finished_cb
        self.running = False
        self.templates = {}
        self.skill_cooldowns = {}
        self.daily_count = 0
        self.last_daily_count_time = 0.0
        self.last_revive_time = 0.0
        self.revive_debounce = 6.0
        self.is_navigating_to_train = False
        self.need_return_to_train = False
        self.load_templates()

    @classmethod
    def is_completion_template(cls, name):
        lowered = name.lower()
        return any(k in lowered for k in cls.COMPLETION_TEMPLATE_KEYS)

    @classmethod
    def is_npc_template(cls, name):
        lowered = name.lower()
        return any(k in lowered for k in cls.NPC_TEMPLATE_KEYS)

    def has_completion_template(self):
        return any(self.is_completion_template(name) for name in self.templates)

    @classmethod
    def _template_name_has_key(cls, name, keys):
        lowered = name.lower()
        return any(k in lowered for k in keys)

    def _has_template_key(self, keys):
        return any(self._template_name_has_key(name, keys) for name in self.templates)

    def _find_template_location(self, screen, keys):
        if screen is None:
            return None, None
        for name, tmpl in self.templates.items():
            if self._template_name_has_key(name, keys):
                loc = self.match_template(screen, tmpl)
                if loc:
                    return name, loc
        return None, None

    def detect_death(self, screen, motion_idle_count=0):
        """
        Nhận diện nhân vật chết:
        1. Ưu tiên mẫu nhận diện nếu có trong templates (chứa hoi_sinh, hoisinh, revive, chet).
        2. Cách 2 (Không cần ảnh mẫu):
           - Kiểm tra thanh HP góc trên bên trái: khi chết máu về 0 (ít hoặc không có pixel đỏ) và đứng yên (motion_idle_count >= 2).
           - Tự động lấy tọa độ nút hồi sinh theo tỷ lệ cấu hình (mặc định 46% ngang, 58% dọc).
        """
        if screen is None:
            return False, None, ""

        # 1. Tìm theo template hình ảnh
        for key in ("hoi_sinh", "hoisinh", "revive", "chet", "tu_vong"):
            if key in self.templates:
                loc = self.match_template(screen, self.templates[key])
                if loc:
                    return True, loc, f"ảnh mẫu '{key}'"
            for name, tmpl in self.templates.items():
                if key in name.lower():
                    loc = self.match_template(screen, tmpl)
                    if loc:
                        return True, loc, f"ảnh mẫu '{name}'"

        # 2. Cách 2: Tự động phát hiện theo thanh HP và trạng thái đứng yên
        if self.cfg.get("auto_revive", True):
            h, w = screen.shape[:2]
            # Vùng thanh máu HP ở góc trên bên trái (sau avatar)
            y1, y2 = max(0, int(h * 0.03)), min(h, int(h * 0.16))
            x1, x2 = max(0, int(w * 0.02)), min(w, int(w * 0.22))
            hp_roi = screen[y1:y2, x1:x2]
            if hp_roi.size > 0:
                # Pixel màu đỏ của thanh máu: Red > 130, Green < 85, Blue < 85
                red_pixels = int(np.sum((hp_roi[:, :, 2] > 130) & (hp_roi[:, :, 0] < 85) & (hp_roi[:, :, 1] < 85)))
                # Nếu thanh máu mất hẳn pixel đỏ và nhân vật không di chuyển
                if red_pixels < 15 and motion_idle_count >= 2:
                    rx = int(w * float(self.cfg.get("revive_ratio_x", 0.46) or 0.46))
                    ry = int(h * float(self.cfg.get("revive_ratio_y", 0.58) or 0.58))
                    return True, (rx, ry), f"thanh máu HP = 0 ({red_pixels} px đỏ)"

        return False, None, ""

    def _sleep_interruptible(self, seconds):
        end_time = time.time() + max(0.0, float(seconds))
        while self.running and time.time() < end_time:
            time.sleep(min(0.2, max(0.0, end_time - time.time())))

    @staticmethod
    def _ratio_point(width, height, ratio_x, ratio_y):
        x = int(max(0.0, min(1.0, float(ratio_x))) * width)
        y = int(max(0.0, min(1.0, float(ratio_y))) * height)
        return x, y

    def _train_destination_text(self):
        train_x = str(self.cfg.get("train_x", "")).strip()
        train_y = str(self.cfg.get("train_y", "")).strip()
        if train_x and train_y:
            return f"{train_x},{train_y}"
        return str(self.cfg.get("train_map_name", "")).strip()

    def _submit_map_destination(self, use_ratio_fallback=True):
        """Điền tọa độ bãi train vào bản đồ và bấm nút Đi/Truyền tống bằng PostMessage."""
        _, _, _, gw, gh = self.get_game_coords()
        screen = GameWindowCapture.capture_window(self.hwnd)

        train_x = str(self.cfg.get("train_x", "")).strip()
        train_y = str(self.cfg.get("train_y", "")).strip()
        train_map = str(self.cfg.get("train_map_name", "")).strip()

        # Vị trí ô nhập X / ô tìm kiếm
        input_x_loc = self._ratio_point(gw, gh, self.cfg.get("map_input_ratio_x", 0.48), self.cfg.get("map_input_ratio_y", 0.78))
        # Vị trí ô nhập Y (chuẩn bản đồ 2 ô số)
        input_y_loc = self._ratio_point(gw, gh, self.cfg.get("map_input_y_ratio_x", 0.54), self.cfg.get("map_input_y_ratio_y", 0.78))
        # Vị trí nút Đi
        go_loc = self._ratio_point(gw, gh, self.cfg.get("map_go_ratio_x", 0.62), self.cfg.get("map_go_ratio_y", 0.78))

        _, tmpl_input = self._find_template_location(screen, self.MAP_INPUT_TEMPLATE_KEYS)
        if tmpl_input:
            input_x_loc = tmpl_input
        _, tmpl_go = self._find_template_location(screen, self.MAP_GO_TEMPLATE_KEYS)
        if tmpl_go:
            go_loc = tmpl_go

        if train_x and train_y:
            # Điền ô X
            self.log(f"[BAI TRAIN] Click ô nhập X tại {input_x_loc}, điền '{train_x}'...")
            GameWindowCapture.post_click(self.hwnd, input_x_loc[0], input_x_loc[1])
            self._sleep_interruptible(0.3)
            for _ in range(12):
                GameWindowCapture.post_key_at(self.hwnd, win32con.VK_BACK, input_x_loc[0], input_x_loc[1])
            GameWindowCapture.post_text(self.hwnd, train_x, input_x_loc[0], input_x_loc[1])
            self._sleep_interruptible(0.3)

            # Điền ô Y
            self.log(f"[BAI TRAIN] Click ô nhập Y tại {input_y_loc}, điền '{train_y}'...")
            GameWindowCapture.post_click(self.hwnd, input_y_loc[0], input_y_loc[1])
            self._sleep_interruptible(0.3)
            for _ in range(12):
                GameWindowCapture.post_key_at(self.hwnd, win32con.VK_BACK, input_y_loc[0], input_y_loc[1])
            GameWindowCapture.post_text(self.hwnd, train_y, input_y_loc[0], input_y_loc[1])
            self._sleep_interruptible(0.3)
        elif train_map or train_x:
            dest = train_map or train_x
            self.log(f"[BAI TRAIN] Click ô tìm kiếm tại {input_x_loc}, điền '{dest}'...")
            GameWindowCapture.post_click(self.hwnd, input_x_loc[0], input_x_loc[1])
            self._sleep_interruptible(0.3)
            for _ in range(20):
                GameWindowCapture.post_key_at(self.hwnd, win32con.VK_BACK, input_x_loc[0], input_x_loc[1])
            GameWindowCapture.post_text(self.hwnd, dest, input_x_loc[0], input_x_loc[1])
            self._sleep_interruptible(0.3)
        else:
            self.log("[BAI TRAIN] Chưa cấu hình Tọa độ X/Y hoặc Tên Map để điền vào bản đồ.")
            return False

        # Click nút Đi / Truyền
        self.log(f"[BAI TRAIN] Click nút Đi/Truyền tống tại {go_loc}...")
        GameWindowCapture.post_click(self.hwnd, go_loc[0], go_loc[1])
        self._sleep_interruptible(0.3)
        GameWindowCapture.post_key(self.hwnd, win32con.VK_RETURN)
        self._sleep_interruptible(0.8)
        return True

    def _wait_until_arrived_at_train(self):
        """Chờ nhân vật di chuyển xong bằng Motion Detection, có timeout để không kẹt vô hạn."""
        timeout = float(self.cfg.get("train_return_timeout", 90.0) or 90.0)
        min_wait = float(self.cfg.get("train_return_min_wait", 8.0) or 8.0)
        threshold = float(self.cfg.get("motion_threshold", 2.2) or 2.2)
        start = time.time()
        last_screen = None
        idle_count = 0
        motion_seen = False
        self.log(f"[BAI TRAIN] Đang chờ nhân vật di chuyển tới bãi train (tối đa {int(timeout)}s)...")
        while self.running and time.time() - start < timeout:
            screen = GameWindowCapture.capture_window(self.hwnd)
            elapsed = time.time() - start
            if screen is not None and last_screen is not None and screen.shape == last_screen.shape:
                diff = cv2.absdiff(screen, last_screen).mean()
                if diff >= threshold:
                    motion_seen = True
                    idle_count = 0
                elif elapsed >= min_wait:
                    idle_count += 1
                    # Chỉ coi là đã tới khi đã thấy nhân vật di chuyển rồi dừng lại.
                    # Đứng yên mà chưa từng thấy chuyển động có thể là đang kẹt trong thành.
                    if idle_count >= 5 and motion_seen:
                        self.log("[BAI TRAIN] Motion Detection: Nhân vật đã dừng di chuyển, coi như đã tới bãi train.")
                        return True
            last_screen = screen
            self._sleep_interruptible(0.6)
        if self.running:
            self.log("[BAI TRAIN] Hết thời gian chờ di chuyển; tiếp tục vòng lặp tự đánh.")
        return False

    def _return_to_train_spot(self):
        """Sau khi hồi sinh về thành: mở bản đồ/truyền tống, quay lại bãi train rồi bật lại đánh quái."""
        if not self.cfg.get("auto_return_train"):
            return False

        self.is_navigating_to_train = True
        try:
            method = str(self.cfg.get("train_return_method", "map") or "map").strip().lower()
            train_x = str(self.cfg.get("train_x", "")).strip()
            train_y = str(self.cfg.get("train_y", "")).strip()
            train_map = str(self.cfg.get("train_map_name", "")).strip()
            teleport_vk = self.vk_from_key_name(self.cfg.get("teleport_key"))

            if method != "teleport" and not (train_x or train_map):
                self.log("[BAI TRAIN] Tự quay lại đang bật nhưng chưa có Tọa độ X/Y hoặc Tên Map.")
                return False

            wait_after_revive = float(self.cfg.get("train_return_wait_after_revive", 3.0) or 3.0)
            self.log(f"[BAI TRAIN] Đã về thành, chờ {wait_after_revive:.1f}s để game load giao diện (TẠM KHÓA tự đánh Z)...")
            self._sleep_interruptible(wait_after_revive)
            if not self.running:
                return False

            if method == "teleport" and teleport_vk:
                self.log(f"[BAI TRAIN] Gửi phím truyền tống '{self.cfg.get('teleport_key')}' để bay về map train...")
                GameWindowCapture.post_key(self.hwnd, teleport_vk)
                self._sleep_interruptible(1.2)
                submitted = self._submit_map_destination(use_ratio_fallback=False)
            else:
                self.log("[BAI TRAIN] Mở bản đồ bằng phím M...")
                GameWindowCapture.post_key(self.hwnd, ord('M'))
                self._sleep_interruptible(1.2)
                submitted = self._submit_map_destination(use_ratio_fallback=True)

            if not submitted:
                self.log("[BAI TRAIN] Không gửi được đích đến trên bản đồ; dừng quay lại để tránh bấm nhầm trong thành.")
                return False

            # Đóng bản đồ
            GameWindowCapture.post_key(self.hwnd, win32con.VK_ESCAPE)
            self._sleep_interruptible(0.5)

            # Chờ nhân vật chạy đến nơi
            arrived = self._wait_until_arrived_at_train()
            if arrived and self.running:
                self.log("[BAI TRAIN] Đã tới bãi train! Bật lại tự đánh (phím Z) và tiếp tục combo skill.")
                GameWindowCapture.post_key(self.hwnd, ord('Z'))
                return True
            return False
        finally:
            self.is_navigating_to_train = False

    def load_templates(self):
        """Tải các template nhận diện nếu có trong templates/"""
        self.templates.clear()
        if not TEMPLATES_DIR.exists():
            return
        for ext in ("*.png", "*.jpg"):
            for file_path in TEMPLATES_DIR.rglob(ext):
                try:
                    img = cv2.imdecode(np.fromfile(str(file_path), dtype=np.uint8), cv2.IMREAD_COLOR)
                    if img is not None:
                        self.templates[file_path.stem] = img
                except Exception:
                    pass
        if self.templates:
            self.log(f"Đã nạp {len(self.templates)} mẫu nhận diện hình ảnh.")

    def match_template(self, screen_img, template, threshold=0.82):
        if screen_img is None or template is None:
            return None
        th, tw = template.shape[:2]
        sh, sw = screen_img.shape[:2]
        if th > sh or tw > sw:
            return None

        res = cv2.matchTemplate(screen_img, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val >= threshold:
            return max_loc[0] + tw // 2, max_loc[1] + th // 2
        return None

    def scan_active_skills(self, screen):
        """Quét thanh skill bar để nhận diện những ô skill đã có võ công"""
        if screen is None:
            return [1, 2, 3]
        h, w = screen.shape[:2]
        # Thanh kỹ năng nằm ở trục giữa dưới đáy
        center_x = w // 2
        bar_y = int(h * 0.95)
        # Các ô 1..5 nằm bên trái quả cầu (cách tâm quả cầu khoảng 240px đến 80px)
        active_slots = []
        for slot in range(1, 6):
            offset_x = center_x - 240 + (slot - 1) * 38
            if 0 <= offset_x < w and 0 <= bar_y < h:
                patch = screen[max(0, bar_y - 18):min(h, bar_y + 18), max(0, offset_x - 18):min(w, offset_x + 18)]
                if patch.size > 0 and patch.mean() > 56.0:
                    active_slots.append(slot)
        return active_slots or [1, 2, 3]

    def get_game_coords(self):
        """Tính toán tọa độ chuẩn theo giao diện VLCM"""
        rect = win32gui.GetClientRect(self.hwnd)
        w = max(rect[2] - rect[0], 800)
        h = max(rect[3] - rect[1], 600)

        # 1. Dòng nhiệm vụ ở cột bên phải dưới mini-map
        quest_x = w - self.cfg.get("quest_offset_right", 145)
        quest_y = self.cfg.get("quest_offset_top", 270)

        # 2. Nút hội thoại NPC / Nhận / Trả nhiệm vụ (Trục giữa, tầm 65%-70% chiều cao)
        npc_ratio_y = self.cfg.get("npc_ratio_y", 0.68)
        npc_x = w // 2
        npc_y = int(h * npc_ratio_y)

        # 3. Nút Hồi sinh tại chỗ / về thành khi chết (Cách 2: Tọa độ theo tỷ lệ)
        revive_ratio_x = float(self.cfg.get("revive_ratio_x", 0.46) or 0.46)
        revive_ratio_y = float(self.cfg.get("revive_ratio_y", 0.58) or 0.58)
        revive_x = int(w * revive_ratio_x)
        revive_y = int(h * revive_ratio_y)

        return (quest_x, quest_y), (npc_x, npc_y), (revive_x, revive_y), w, h

    def execute_skill_rotation(self):
        """Thực thi chuỗi Combo Skill nhiều chiêu cùng lúc theo thời gian hồi chiêu"""
        selected_skills = self.cfg.get("selected_skills", ["1", "2", "3"])
        skill_delays = self.cfg.get("skill_delays", {"1": 0.5, "2": 1.2, "3": 3.0, "4": 5.0, "5": 8.0})
        now = time.time()

        for sk in selected_skills:
            cd = skill_delays.get(sk, 1.0)
            last_cast = self.skill_cooldowns.get(sk, 0)
            if now - last_cast >= cd:
                # Gửi phím skill (1, 2, 3, 4, 5...)
                GameWindowCapture.post_key(self.hwnd, ord(str(sk)))
                self.skill_cooldowns[sk] = now
                time.sleep(0.04)

    @staticmethod
    def vk_from_key_name(name):
        """Doi ten phim trong config (vd 'F1', '6', 'Z') thanh ma VK cua Windows."""
        if not name:
            return None
        name = str(name).strip().upper()
        if len(name) == 1 and name.isalnum():
            return ord(name)
        if name.startswith("F") and name[1:].isdigit():
            n = int(name[1:])
            if 1 <= n <= 12:
                return win32con.VK_F1 + (n - 1)
        return None

    def run_loop(self):
        self.running = True
        self.log(">>> AUTO BẮT ĐẦU CHẠY NGẦM (Chuột của bạn hoàn toàn tự do) <<<")

        # Canh bao cac tinh nang bat tren giao dien nhung chua co du lieu de chay that
        if (self.cfg.get("auto_hp") and not self.cfg.get("hp_key")) or (self.cfg.get("auto_mp") and not self.cfg.get("mp_key")):
            self.log("[CANH BAO] Bơm máu/mana đang bật nhưng chưa gán phím, sẽ không bơm.")
        if self.cfg.get("auto_daily"):
            if self.has_completion_template():
                self.log(f"[NHIEM VU NGAY] Đếm vòng đã sẵn sàng: tự dừng khi đủ {self.cfg.get('max_daily', 20)} vòng.")
            else:
                self.log("[CANH BAO] Đếm vòng nhiệm vụ ngày: cần ảnh mẫu nút hoàn thành để đếm đúng.")

        if self.cfg.get("auto_return_train"):
            dest_text = self._train_destination_text()
            method = str(self.cfg.get("train_return_method", "map") or "map").strip().lower()
            self.log(f"[BAI TRAIN] Tự quay lại bãi train đang BẬT: Đích '{dest_text}', cách '{method}'.")
            if "hoi_sinh" not in self.templates and self.cfg.get("auto_revive", True):
                self.log("[BAI TRAIN] Đang dùng CÁCH 2: Tự động hồi sinh theo tọa độ & thanh máu HP (không cần ảnh mẫu).")
            if self.cfg.get("run_train_on_start"):
                self.log("[BAI TRAIN] Tùy chọn 'Tự chạy về bãi train khi bắt đầu' đang bật -> Kích hoạt ngay!")
                self.need_return_to_train = True

        last_quest_click = 0
        last_potion_time = 0
        last_combat_key_time = 0
        last_screen = None
        motion_idle_count = 0

        while self.running:
            try:
                if not win32gui.IsWindow(self.hwnd):
                    self.log("[LỖI] Cửa sổ game đã bị đóng!")
                    break

                now = time.time()
                (qx, qy), (nx, ny), (rx, ry), gw, gh = self.get_game_coords()

                # 1. Chụp màn hình ngầm để kiểm tra trạng thái
                screen = GameWindowCapture.capture_window(self.hwnd)

                # 2. Kiểm tra nhân vật chết & Xử lý Hồi Sinh (Ưu tiên ảnh mẫu hoặc CÁCH 2: Tọa độ)
                is_dead, dead_loc, dead_reason = self.detect_death(screen, motion_idle_count)
                if is_dead and (now - self.last_revive_time >= self.revive_debounce):
                    self.last_revive_time = now
                    self.log(f"[HỒI SINH] Phát hiện nhân vật chết ({dead_reason})! Click nút hồi sinh tại {dead_loc}")
                    GameWindowCapture.post_click(self.hwnd, dead_loc[0], dead_loc[1])
                    motion_idle_count = 0
                    last_screen = None
                    if self.cfg.get("auto_return_train", True):
                        self.log("[BAI TRAIN] Đã bấm hồi sinh, kích hoạt quy trình quay lại bãi train...")
                        returned = self._return_to_train_spot()
                        last_quest_click = time.time()
                        last_combat_key_time = time.time()
                        if not returned and self.running:
                            self.log("[BAI TRAIN] Quay lại bãi train thất bại, tự dừng auto để tránh bấm nhầm trong thành. Kiểm tra ảnh mẫu/tỷ lệ click bản đồ rồi bấm F9 lại.")
                            self.running = False
                    else:
                        time.sleep(1.0)
                    continue

                # Kích hoạt chạy về bãi train nếu có cờ yêu cầu (ví dụ bấm F8 hoặc bắt đầu ở thành)
                if self.need_return_to_train:
                    self.need_return_to_train = False
                    returned = self._return_to_train_spot()
                    last_quest_click = time.time()
                    last_combat_key_time = time.time()
                    if not returned and self.running:
                        self.log("[BAI TRAIN] Quay lại bãi train thất bại, tự dừng auto để tránh bấm nhầm trong thành. Kiểm tra ảnh mẫu/tỷ lệ click bản đồ rồi bấm F9 lại.")
                        self.running = False
                    continue

                # Nếu đang trong quá trình quay lại bãi train, tạm hoãn vòng lặp đánh quái
                if self.is_navigating_to_train:
                    time.sleep(0.5)
                    continue

                # 3. Xử lý nhận diện hình ảnh NPC (Nhiệm vụ ngày)
                clicked_by_template = False
                if screen is not None and self.templates:
                    for name, tmpl in self.templates.items():
                        if self.is_npc_template(name):
                            loc = self.match_template(screen, tmpl)
                            if loc:
                                self.log(f"[NPC] Bấm nút '{name}' tại {loc}")
                                GameWindowCapture.post_click(self.hwnd, loc[0], loc[1])
                                clicked_by_template = True
                                last_quest_click = now

                                if self.cfg.get("auto_daily") and self.is_completion_template(name):
                                    if now - self.last_daily_count_time >= self.DAILY_COUNT_DEBOUNCE:
                                        self.daily_count += 1
                                        self.last_daily_count_time = now
                                        max_daily = self.cfg.get("max_daily", 20)
                                        self.log(f"[NHIEM VU NGAY] Đã hoàn thành {self.daily_count}/{max_daily} vòng.")
                                        if self.daily_count >= max_daily:
                                            self.log("[NHIEM VU NGAY] Đã đủ số vòng, tự động dừng auto.")
                                            self.running = False
                                time.sleep(0.6)
                                break

                if not self.running:
                    break

                # 4. Phân tích chuyển động (Motion Detection) để phát hiện kẹt / đứng yên
                if screen is not None and last_screen is not None and screen.shape == last_screen.shape:
                    diff = cv2.absdiff(screen, last_screen).mean()
                    if diff < self.cfg.get("motion_threshold", 2.2):
                        motion_idle_count += 1
                    else:
                        motion_idle_count = 0
                else:
                    motion_idle_count = 0
                last_screen = screen

                # 5. Tự động tìm đường / Nhấp dòng nhiệm vụ
                # QUAN TRỌNG: Khi bật Train Bãi (auto_return_train=True) và không bật Nhiệm vụ ngày,
                # TUYỆT ĐỐI KHÔNG CLICK DÒNG NHIỆM VỤ để tránh bị kéo đi làm quest!
                allow_quest_click = self.cfg.get("auto_daily", False) or not self.cfg.get("auto_return_train", False)
                need_quest_click = allow_quest_click and ((now - last_quest_click > 10.0) or (motion_idle_count >= 5))
                if need_quest_click and not clicked_by_template:
                    self.log(f"[TÌM ĐƯỜNG] Click bảng nhiệm vụ tại ({qx}, {qy})...")
                    GameWindowCapture.post_click(self.hwnd, qx, qy)
                    last_quest_click = now
                    motion_idle_count = 0
                    time.sleep(0.8)

                    # Luôn thử bấm thoại NPC sau khi đã chạy tới nơi
                    GameWindowCapture.post_click(self.hwnd, nx, ny)

                # 6. Tự động Đánh quái & Hệ thống Combo Skill theo môn phái
                # Chỉ bật đánh khi KHÔNG trong quá trình di chuyển về bãi train
                if not self.is_navigating_to_train and self.cfg.get("auto_attack", True):
                    if now - last_combat_key_time > self.cfg.get("attack_interval", 1.5):
                        # Phím Z: Bật/Tắt tự đánh chuẩn trong VLCM (Phím A là Bế quan)
                        GameWindowCapture.post_key(self.hwnd, ord('Z'))
                        last_combat_key_time = now

                    # Combo nhiều skill cùng lúc (Xoay tua Cooldown)
                    if self.cfg.get("use_skills", True):
                        self.execute_skill_rotation()

                # 7. Tự động Nhặt đồ (Phím cách / Space: Nhặt nhanh)
                if not self.is_navigating_to_train and self.cfg.get("auto_pickup", True):
                    GameWindowCapture.post_key(self.hwnd, win32con.VK_SPACE)

                # 7. Tự động Bơm Máu / Mana theo phím người dùng gán trong config (hp_key/mp_key)
                # Không tự đoán phím: bản background dùng 1/2 nhưng ở bản master 1-5 là phím skill,
                # nên chỉ gửi phím khi người dùng đã gán rõ trong config_vlcm.json.
                if now - last_potion_time >= self.cfg.get("potion_delay", 3.0):
                    sent_potion = False
                    if self.cfg.get("auto_hp"):
                        vk_hp = self.vk_from_key_name(self.cfg.get("hp_key"))
                        if vk_hp:
                            GameWindowCapture.post_key(self.hwnd, vk_hp)
                            sent_potion = True
                    if self.cfg.get("auto_mp"):
                        vk_mp = self.vk_from_key_name(self.cfg.get("mp_key"))
                        if vk_mp:
                            GameWindowCapture.post_key(self.hwnd, vk_mp)
                            sent_potion = True
                    if sent_potion:
                        last_potion_time = now

                time.sleep(0.6)
            except Exception as e:
                self.log(f"[CẢNH BÁO] Lỗi vòng lặp: {e}")
                time.sleep(1.5)

        self.log(">>> AUTO ĐÃ DỪNG <<<")
        if self.on_finished_cb:
            try:
                self.on_finished_cb()
            except Exception:
                pass

    def stop(self):
        self.running = False


class ModernAutoVLCMGUI:
    """Giao diện điều khiển chuyên nghiệp, đa chức năng cho Auto VLCM"""
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Võ Lâm Chi Mộng / Mộng Chí Tôn - Pro Edition (Background)")
        self.root.geometry("980x760")
        self.root.minsize(900, 680)
        self.root.resizable(True, True)

        self.selected_hwnd = None
        self.engine = None
        self.worker_thread = None
        self._log_queue = queue.Queue()

        self.sects_data = {}
        self.load_sects_data()

        self.config = {
            "selected_sect": "Toàn Chân Giáo",
            "selected_skills": ["1", "2", "3"],
            "skill_delays": {"1": 0.5, "2": 1.2, "3": 2.5, "4": 4.0, "5": 6.0},
            "quest_offset_right": 145,
            "quest_offset_top": 270,
            "npc_ratio_y": 0.68,
            "motion_threshold": 2.2,
            "auto_attack": True,
            "attack_interval": 1.5,
            "use_skills": True,
            "auto_pickup": True,
            "auto_hp": True,
            "auto_mp": True,
            "hp_key": "",
            "mp_key": "",
            "potion_delay": 3.0,
            "auto_daily": True,
            "max_daily": 20,
            "auto_revive": True,
            "revive_ratio_x": 0.46,
            "revive_ratio_y": 0.58,
            "auto_return_train": True,
            "run_train_on_start": False,
            "train_map_name": "",
            "train_x": "",
            "train_y": "",
            "train_return_method": "map",
            "teleport_key": "",
            "train_return_wait_after_revive": 2.5,
            "train_return_timeout": 90.0,
            "train_return_min_wait": 8.0,
            "map_input_ratio_x": 0.50,
            "map_input_ratio_y": 0.78,
            "map_go_ratio_x": 0.62,
            "map_go_ratio_y": 0.78,
            "train_reference_file": "train_reference.png"
        }
        self.load_config()

        self.setup_ui()
        self.root.after(100, self._poll_log_queue)
        self.refresh_window_list()
        self.init_global_hotkeys()

    def load_sects_data(self):
        if SECTS_FILE.exists():
            try:
                with open(SECTS_FILE, "r", encoding="utf-8") as f:
                    self.sects_data = json.load(f)
            except Exception:
                pass

    def load_config(self):
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.config.update(data)
            except Exception:
                pass

    def save_config(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
        except Exception:
            pass

    def setup_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", font=("Segoe UI", 9), padding=(10, 6))
        style.configure("TCheckbutton", font=("Segoe UI", 9), padding=(2, 3))
        style.configure("TRadiobutton", font=("Segoe UI", 9), padding=(2, 3))
        style.configure("TLabel", font=("Segoe UI", 9))
        style.configure("TLabelframe", padding=(10, 8))
        style.configure("TLabelframe.Label", font=("Segoe UI", 9, "bold"))
        style.configure("TNotebook.Tab", font=("Segoe UI", 9, "bold"), padding=(14, 8))
        self.root.configure(bg="#eef2f7")

        def card(parent, title):
            frame = ttk.LabelFrame(parent, text=f" {title} ")
            frame.pack(fill="x", pady=(0, 10))
            return frame

        def hint(parent, text, wrap=620):
            ttk.Label(parent, text=text, foreground="#64748b", wraplength=wrap, justify="left").pack(anchor="w", pady=(2, 6))

        # Header gọn: tiêu đề bên trái, trạng thái bên phải.
        admin_flag = "Admin" if is_admin() else "Nên chạy Admin"
        header = tk.Frame(self.root, bg="#0f172a", padx=14, pady=10)
        header.pack(fill="x")
        tk.Label(header, text="AUTO VLCM", font=("Segoe UI", 15, "bold"), fg="#f8fafc", bg="#0f172a").pack(side="left")
        tk.Label(header, text=f"  {admin_flag}", font=("Segoe UI", 9, "bold"), fg="#38bdf8" if is_admin() else "#fbbf24", bg="#0f172a").pack(side="left", pady=(5, 0))
        self.lbl_status = tk.Label(
            header,
            text="Đang chờ  •  F9 Bắt đầu  •  F10 Dừng  •  F8 Về bãi train",
            font=("Segoe UI", 9, "bold"),
            fg="#cbd5e1",
            bg="#0f172a",
        )
        self.lbl_status.pack(side="right", pady=(5, 0))

        main = tk.Frame(self.root, bg="#eef2f7", padx=10, pady=10)
        main.pack(fill="both", expand=True)

        # Cột điều khiển luôn nhìn thấy: chọn game, chạy/dừng và thao tác nhanh.
        left = tk.Frame(main, bg="#eef2f7", width=310)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)

        win_card = card(left, "1. Cửa sổ game")
        ttk.Label(win_card, text="Chọn đúng cửa sổ VLCM đang mở:").pack(anchor="w")
        self.cb_windows = ttk.Combobox(win_card, state="readonly")
        self.cb_windows.pack(fill="x", pady=(4, 6))
        self.cb_windows.bind("<<ComboboxSelected>>", self.on_window_selected)
        ttk.Button(win_card, text="Làm mới danh sách", command=self.refresh_window_list).pack(fill="x")

        run_card = card(left, "2. Chạy auto")
        self.btn_toggle = tk.Button(
            run_card,
            text="▶ BẮT ĐẦU [F9]",
            font=("Segoe UI", 12, "bold"),
            bg="#16a34a",
            fg="white",
            activebackground="#15803d",
            height=2,
            command=self.toggle_auto,
        )
        self.btn_toggle.pack(fill="x", pady=(2, 6))
        ttk.Button(run_card, text="Về bãi train ngay [F8]", command=self.trigger_return_train_now).pack(fill="x", pady=2)
        ttk.Button(run_card, text="Chụp ảnh cửa sổ game", command=self.btn_capture_test).pack(fill="x", pady=2)
        ttk.Button(run_card, text="Nhận diện skill đang có", command=self.btn_auto_detect_skills).pack(fill="x", pady=2)
        hint(run_card, "Luồng dùng nhanh: chọn cửa sổ game → kiểm tra tab Chiến đấu/Bãi train → bấm Bắt đầu.", wrap=260)

        help_card = card(left, "Phím tắt")
        ttk.Label(help_card, text="F9  Bắt đầu\nF10  Dừng\nF8  Về bãi train ngay", justify="left").pack(anchor="w")

        # Khu vực cài đặt bên phải, chia theo việc người dùng cần làm.
        notebook = ttk.Notebook(main)
        notebook.pack(side="left", fill="both", expand=True)

        tab_combat = ttk.Frame(notebook, padding=12)
        tab_train = ttk.Frame(notebook, padding=12)
        tab_quest = ttk.Frame(notebook, padding=12)
        tab_advanced = ttk.Frame(notebook, padding=12)
        tab_log = ttk.Frame(notebook, padding=12)

        notebook.add(tab_combat, text="Chiến đấu")
        notebook.add(tab_train, text="Bãi train")
        notebook.add(tab_quest, text="Nhiệm vụ")
        notebook.add(tab_advanced, text="Nâng cao")
        notebook.add(tab_log, text="Nhật ký")

        # ==================== CHIẾN ĐẤU ====================
        sect_card = card(tab_combat, "Môn phái")
        sect_row = ttk.Frame(sect_card)
        sect_row.pack(fill="x")
        ttk.Label(sect_row, text="Môn phái:").pack(side="left")
        self.cb_sects = ttk.Combobox(sect_row, values=list(self.sects_data.keys()), state="readonly", width=24)
        self.cb_sects.set(self.config.get("selected_sect", "Bạch Đà Sơn"))
        self.cb_sects.pack(side="left", padx=8)
        self.cb_sects.bind("<<ComboboxSelected>>", self.on_sect_changed)
        self.lbl_sect_desc = ttk.Label(sect_card, text="", foreground="#0284c7", wraplength=640, justify="left")
        self.lbl_sect_desc.pack(fill="x", pady=(6, 0))

        self.skill_box = ttk.LabelFrame(tab_combat, text=" Skill dùng để combo ")
        self.skill_box.pack(fill="x", pady=(0, 10))
        self.skill_vars = {}
        self.skill_delay_entries = {}
        self.skill_frames = []
        self.rebuild_skill_list(self.skill_box)

        combat_card = card(tab_combat, "Đánh quái và nhặt đồ")
        self.var_auto_attack = tk.BooleanVar(value=self.config["auto_attack"])
        self.var_pickup = tk.BooleanVar(value=self.config["auto_pickup"])
        self.var_hp = tk.BooleanVar(value=self.config["auto_hp"])
        self.var_mp = tk.BooleanVar(value=self.config["auto_mp"])
        ttk.Checkbutton(combat_card, text="Tự đánh quái (phím Z)", variable=self.var_auto_attack, command=self.update_cfg).grid(row=0, column=0, sticky="w", padx=(0, 18), pady=2)
        ttk.Checkbutton(combat_card, text="Tự nhặt đồ (Space)", variable=self.var_pickup, command=self.update_cfg).grid(row=0, column=1, sticky="w", pady=2)
        ttk.Checkbutton(combat_card, text="Bơm máu", variable=self.var_hp, command=self.update_cfg).grid(row=1, column=0, sticky="w", padx=(0, 18), pady=2)
        ttk.Checkbutton(combat_card, text="Bơm mana", variable=self.var_mp, command=self.update_cfg).grid(row=1, column=1, sticky="w", pady=2)

        potion_row = ttk.Frame(combat_card)
        potion_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Label(potion_row, text="Phím máu:").pack(side="left")
        self.ent_hp_key = ttk.Entry(potion_row, width=6)
        self.ent_hp_key.insert(0, str(self.config.get("hp_key", "")))
        self.ent_hp_key.pack(side="left", padx=4)
        self.ent_hp_key.bind("<FocusOut>", lambda e: self.update_cfg())
        ttk.Label(potion_row, text="Phím mana:").pack(side="left", padx=(12, 0))
        self.ent_mp_key = ttk.Entry(potion_row, width=6)
        self.ent_mp_key.insert(0, str(self.config.get("mp_key", "")))
        self.ent_mp_key.pack(side="left", padx=4)
        self.ent_mp_key.bind("<FocusOut>", lambda e: self.update_cfg())
        ttk.Label(potion_row, text="Chu kỳ (giây):").pack(side="left", padx=(12, 0))
        self.ent_potion_delay = ttk.Entry(potion_row, width=6)
        self.ent_potion_delay.insert(0, str(self.config.get("potion_delay", 3.0)))
        self.ent_potion_delay.pack(side="left", padx=4)
        self.ent_potion_delay.bind("<FocusOut>", lambda e: self.update_cfg())
        hint(combat_card, "Để trống phím máu/mana nếu chưa muốn bơm thuốc. Auto không tự đoán phím vì 1-5 đang là phím skill.")

        # ==================== BÃI TRAIN ====================
        train_card = card(tab_train, "Tự quay lại bãi train")
        self.var_auto_return_train = tk.BooleanVar(value=bool(self.config.get("auto_return_train", True)))
        self.var_run_train_on_start = tk.BooleanVar(value=bool(self.config.get("run_train_on_start", False)))
        self.var_auto_revive = tk.BooleanVar(value=bool(self.config.get("auto_revive", True)))
        ttk.Checkbutton(train_card, text="Khi chết và về thành, tự quay lại bãi train", variable=self.var_auto_return_train, command=self.update_cfg).pack(anchor="w", pady=2)
        ttk.Checkbutton(train_card, text="Bấm Bắt đầu [F9] là chạy về bãi train luôn", variable=self.var_run_train_on_start, command=self.update_cfg).pack(anchor="w", pady=2)
        ttk.Checkbutton(train_card, text="Tự bấm hồi sinh khi chết", variable=self.var_auto_revive, command=self.update_cfg).pack(anchor="w", pady=2)

        spot_card = card(tab_train, "Vị trí bãi train")
        ttk.Label(spot_card, text="Tên map:").pack(anchor="w")
        self.cb_train_map = ttk.Combobox(spot_card, values=["Chiến Trường", "Đào Hoa Đảo", "Cổ Mộ", "Cổ Mộ Phái", "Tương Dương", "Biện Kinh", "Lâm An", "Thục Cương Sơn", "Vô Lượng Sơn", "Chung Nam Sơn"])
        self.cb_train_map.set(str(self.config.get("train_map_name", "")))
        self.cb_train_map.pack(fill="x", pady=(4, 8))
        self.cb_train_map.bind("<<ComboboxSelected>>", lambda e: self.update_cfg())
        self.cb_train_map.bind("<FocusOut>", lambda e: self.update_cfg())

        xy_row = ttk.Frame(spot_card)
        xy_row.pack(fill="x")
        ttk.Label(xy_row, text="Tọa độ X:").pack(side="left")
        self.ent_train_x = ttk.Entry(xy_row, width=10)
        self.ent_train_x.insert(0, str(self.config.get("train_x", "")))
        self.ent_train_x.pack(side="left", padx=4)
        self.ent_train_x.bind("<FocusOut>", lambda e: self.update_cfg())
        ttk.Label(xy_row, text="Tọa độ Y:").pack(side="left", padx=(12, 0))
        self.ent_train_y = ttk.Entry(xy_row, width=10)
        self.ent_train_y.insert(0, str(self.config.get("train_y", "")))
        self.ent_train_y.pack(side="left", padx=4)
        self.ent_train_y.bind("<FocusOut>", lambda e: self.update_cfg())
        ttk.Button(xy_row, text="Lấy vị trí hiện tại", command=self.btn_capture_train_spot).pack(side="left", padx=(12, 0))
        hint(spot_card, "Đứng đúng bãi train rồi bấm Lấy vị trí hiện tại. Auto đọc tọa độ cyan trên mini-map bằng OpenCV, không cần cài Tesseract.")

        travel_card = card(tab_train, "Cách quay lại")
        self.var_train_return_method = tk.StringVar(value=str(self.config.get("train_return_method", "map") or "map"))
        ttk.Radiobutton(travel_card, text="Mở bản đồ (M), nhập tọa độ rồi bấm Đi", variable=self.var_train_return_method, value="map", command=self.update_cfg).pack(anchor="w", pady=2)
        ttk.Radiobutton(travel_card, text="Dùng Thần Hành Phù / Truyền Tống Phù", variable=self.var_train_return_method, value="teleport", command=self.update_cfg).pack(anchor="w", pady=2)
        teleport_row = ttk.Frame(travel_card)
        teleport_row.pack(fill="x", pady=(6, 0))
        ttk.Label(teleport_row, text="Phím truyền tống:").pack(side="left")
        self.ent_teleport_key = ttk.Entry(teleport_row, width=6)
        self.ent_teleport_key.insert(0, str(self.config.get("teleport_key", "")))
        self.ent_teleport_key.pack(side="left", padx=4)
        self.ent_teleport_key.bind("<FocusOut>", lambda e: self.update_cfg())
        ttk.Label(teleport_row, text="Chỉ cần khi chọn cách truyền tống.", foreground="#64748b").pack(side="left", padx=4)

        action_row = ttk.Frame(tab_train)
        action_row.pack(fill="x", pady=(2, 0))
        ttk.Button(action_row, text="Chạy về bãi train ngay", command=self.trigger_return_train_now).pack(side="left")
        ttk.Button(action_row, text="Thử mở bản đồ và điền tọa độ", command=self.btn_test_map_destination).pack(side="left", padx=8)
        hint(tab_train, "Khi đang train bãi mà không bật nhiệm vụ ngày, auto không bấm dòng nhiệm vụ để tránh bị kéo đi làm quest.")

        # ==================== NHIỆM VỤ ====================
        quest_card = card(tab_quest, "Nhiệm vụ ngày")
        self.var_daily = tk.BooleanVar(value=self.config["auto_daily"])
        ttk.Checkbutton(quest_card, text="Tự chạy nhiệm vụ ngày theo vòng", variable=self.var_daily, command=self.update_cfg).pack(anchor="w", pady=2)
        daily_row = ttk.Frame(quest_card)
        daily_row.pack(fill="x", pady=(6, 0))
        ttk.Label(daily_row, text="Dừng sau số vòng:").pack(side="left")
        self.sp_max_daily = ttk.Spinbox(daily_row, from_=1, to=100, width=6, command=self.update_cfg)
        self.sp_max_daily.set(self.config["max_daily"])
        self.sp_max_daily.pack(side="left", padx=6)
        ttk.Button(daily_row, text="Thử click dòng nhiệm vụ", command=self.btn_test_click_quest).pack(side="left", padx=10)
        hint(quest_card, "Auto bấm dòng nhiệm vụ, chờ nhân vật di chuyển rồi bấm thoại NPC. Đếm vòng cần ảnh mẫu nút hoàn thành/trả nhiệm vụ trong thư mục templates.")

        # ==================== NÂNG CAO ====================
        hint(tab_advanced, "Chỉ chỉnh các tỷ lệ này khi auto bấm lệch vị trí. Bình thường cứ để mặc định.")
        revive_card = card(tab_advanced, "Nút hồi sinh")
        revive_row = ttk.Frame(revive_card)
        revive_row.pack(fill="x")
        ttk.Label(revive_row, text="Vị trí nút hồi sinh X / Y:").pack(side="left")
        self.ent_revive_x = ttk.Entry(revive_row, width=7)
        self.ent_revive_x.insert(0, str(self.config.get("revive_ratio_x", 0.46)))
        self.ent_revive_x.pack(side="left", padx=4)
        self.ent_revive_x.bind("<FocusOut>", lambda e: self.update_cfg())
        self.ent_revive_y = ttk.Entry(revive_row, width=7)
        self.ent_revive_y.insert(0, str(self.config.get("revive_ratio_y", 0.58)))
        self.ent_revive_y.pack(side="left", padx=4)
        self.ent_revive_y.bind("<FocusOut>", lambda e: self.update_cfg())
        ttk.Button(revive_row, text="Thử click hồi sinh", command=self.btn_test_revive_click).pack(side="left", padx=8)

        map_card = card(tab_advanced, "Nút trên bản đồ")
        map_grid = ttk.Frame(map_card)
        map_grid.pack(fill="x")
        ttk.Label(map_grid, text="Ô nhập X:").grid(row=0, column=0, sticky="w", pady=3)
        self.ent_map_input_x = ttk.Entry(map_grid, width=7)
        self.ent_map_input_x.insert(0, str(self.config.get("map_input_ratio_x", 0.48)))
        self.ent_map_input_x.grid(row=0, column=1, padx=4, pady=3)
        self.ent_map_input_x.bind("<FocusOut>", lambda e: self.update_cfg())
        self.ent_map_input_y = ttk.Entry(map_grid, width=7)
        self.ent_map_input_y.insert(0, str(self.config.get("map_input_ratio_y", 0.78)))
        self.ent_map_input_y.grid(row=0, column=2, padx=4, pady=3)
        self.ent_map_input_y.bind("<FocusOut>", lambda e: self.update_cfg())
        ttk.Label(map_grid, text="Ô nhập Y:").grid(row=1, column=0, sticky="w", pady=3)
        self.ent_map_input_y_x = ttk.Entry(map_grid, width=7)
        self.ent_map_input_y_x.insert(0, str(self.config.get("map_input_y_ratio_x", 0.54)))
        self.ent_map_input_y_x.grid(row=1, column=1, padx=4, pady=3)
        self.ent_map_input_y_x.bind("<FocusOut>", lambda e: self.update_cfg())
        self.ent_map_input_y_y = ttk.Entry(map_grid, width=7)
        self.ent_map_input_y_y.insert(0, str(self.config.get("map_input_y_ratio_y", 0.78)))
        self.ent_map_input_y_y.grid(row=1, column=2, padx=4, pady=3)
        self.ent_map_input_y_y.bind("<FocusOut>", lambda e: self.update_cfg())
        ttk.Label(map_grid, text="Nút Đi:").grid(row=2, column=0, sticky="w", pady=3)
        self.ent_map_go_x = ttk.Entry(map_grid, width=7)
        self.ent_map_go_x.insert(0, str(self.config.get("map_go_ratio_x", 0.62)))
        self.ent_map_go_x.grid(row=2, column=1, padx=4, pady=3)
        self.ent_map_go_x.bind("<FocusOut>", lambda e: self.update_cfg())
        self.ent_map_go_y = ttk.Entry(map_grid, width=7)
        self.ent_map_go_y.insert(0, str(self.config.get("map_go_ratio_y", 0.78)))
        self.ent_map_go_y.grid(row=2, column=2, padx=4, pady=3)
        self.ent_map_go_y.bind("<FocusOut>", lambda e: self.update_cfg())

        quest_pos_card = card(tab_advanced, "Dòng nhiệm vụ và thoại NPC")
        q_row = ttk.Frame(quest_pos_card)
        q_row.pack(fill="x", pady=2)
        ttk.Label(q_row, text="Dòng nhiệm vụ cách mép phải:").pack(side="left")
        self.ent_q_right = ttk.Entry(q_row, width=7)
        self.ent_q_right.insert(0, str(self.config["quest_offset_right"]))
        self.ent_q_right.pack(side="left", padx=4)
        ttk.Label(q_row, text="px, từ trên xuống:").pack(side="left")
        self.ent_q_top = ttk.Entry(q_row, width=7)
        self.ent_q_top.insert(0, str(self.config["quest_offset_top"]))
        self.ent_q_top.pack(side="left", padx=4)
        ttk.Label(q_row, text="px").pack(side="left")
        npc_row = ttk.Frame(quest_pos_card)
        npc_row.pack(fill="x", pady=(8, 2))
        ttk.Label(npc_row, text="Thoại NPC theo chiều dọc:").pack(side="left")
        self.scale_npc = ttk.Scale(npc_row, from_=0.5, to=0.85, value=self.config["npc_ratio_y"], command=self.on_scale_npc)
        self.scale_npc.pack(side="left", fill="x", expand=True, padx=6)
        self.lbl_npc_pct = ttk.Label(npc_row, text=f"{int(self.config['npc_ratio_y']*100)}%", width=5)
        self.lbl_npc_pct.pack(side="right")
        ttk.Button(quest_pos_card, text="Lưu tọa độ nhiệm vụ", command=self.save_coords_settings).pack(anchor="w", pady=(8, 0))

        # ==================== NHẬT KÝ ====================
        self.txt_log = scrolledtext.ScrolledText(tab_log, height=24, font=("Consolas", 9), bg="#0f172a", fg="#f8fafc")
        self.txt_log.pack(fill="both", expand=True)

        self.on_sect_changed(None)
        self.log("Đã mở Auto VLCM. Chọn cửa sổ game ở cột bên trái rồi bấm Bắt đầu.")

    def rebuild_skill_list(self, parent):
        for f in self.skill_frames:
            f.destroy()
        self.skill_frames.clear()
        self.skill_vars.clear()
        self.skill_delay_entries.clear()

        sect_name = self.cb_sects.get()
        sect_info = self.sects_data.get(sect_name, {})
        skills = sect_info.get("skills", {})
        self.lbl_sect_desc.config(text=f"Mô tả: {sect_info.get('description', '')}")

        selected_skills = self.config.get("selected_skills", ["1", "2", "3"])
        skill_delays = self.config.get("skill_delays", {})

        parent.columnconfigure(0, weight=1)
        for row_idx, (key, sk) in enumerate(skills.items()):
            f_row = ttk.Frame(parent)
            f_row.grid(row=row_idx, column=0, sticky="ew", pady=3)
            f_row.columnconfigure(0, weight=1)
            self.skill_frames.append(f_row)

            is_sel = key in selected_skills
            var = tk.BooleanVar(value=is_sel)
            self.skill_vars[key] = var

            chk = ttk.Checkbutton(f_row, text=f"Phím {key}: {sk['name']} ({sk['type'].upper()})", variable=var, command=self.update_cfg)
            chk.grid(row=0, column=0, sticky="w")
            ttk.Label(f_row, text="Hồi chiêu:").grid(row=0, column=1, sticky="e", padx=(12, 4))
            ent_cd = ttk.Entry(f_row, width=6)
            cd_val = skill_delays.get(key, sk.get("cooldown", 1.0))
            ent_cd.insert(0, str(cd_val))
            ent_cd.grid(row=0, column=2, sticky="e")
            ent_cd.bind("<FocusOut>", lambda e: self.update_cfg())
            ttk.Label(f_row, text="giây").grid(row=0, column=3, sticky="w", padx=(4, 0))
            self.skill_delay_entries[key] = ent_cd

    def on_sect_changed(self, event):
        sect_name = self.cb_sects.get()
        self.config["selected_sect"] = sect_name
        sect_info = self.sects_data.get(sect_name, {})
        # Chi dat lai combo mac dinh khi nguoi dung thuc su doi mon phai tren giao dien.
        # Luc khoi dong (event is None) phai giu nguyen selected_skills da luu trong config,
        # neu khong lua chon skill cua nguoi dung se bi ghi de moi lan mo app.
        if event is not None:
            self.config["selected_skills"] = sect_info.get("default_combo", ["1", "2", "3"])

        if hasattr(self, "skill_box"):
            self.rebuild_skill_list(self.skill_box)
        self.save_config()

    def btn_auto_detect_skills(self):
        """Tự động nhận diện các ô kỹ năng có skill trên màn hình game thật"""
        if not self.selected_hwnd or not win32gui.IsWindow(self.selected_hwnd):
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn cửa sổ game hợp lệ trước!")
            return
        screen = GameWindowCapture.capture_window(self.selected_hwnd)
        if screen is None:
            messagebox.showerror("Lỗi", "Không thể chụp màn hình game!")
            return

        engine = AutoVLCMEngine(self.selected_hwnd, self.config, self.log)
        active_slots = engine.scan_active_skills(screen)
        active_str = [str(s) for s in active_slots]
        self.log(f"-> Đã quét thanh kỹ năng: Phát hiện các ô phím {active_str} đang có skill!")

        # Tự động tick các ô skill tương ứng
        for key, var in self.skill_vars.items():
            var.set(key in active_str)
        self.update_cfg()
        messagebox.showinfo("Nhận diện thành công", f"Đã tự động nhận diện các phím skill khả dụng: {active_str}")

    @staticmethod
    def _normalize_text(text):
        normalized = unicodedata.normalize("NFD", str(text or ""))
        return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").lower()

    KNOWN_TRAIN_MAPS = [
        "Chiến Trường", "Đào Hoa Đảo", "Cổ Mộ", "Cổ Mộ Phái", "Tương Dương",
        "Biện Kinh", "Lâm An", "Thục Cương Sơn", "Vô Lượng Sơn", "Chung Nam Sơn",
    ]

    @staticmethod
    def _pixel_font_templates():
        rows = {
            "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
            "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
            "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
            "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
            "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
            "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
            "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
            "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
            "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
            "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
            ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
            "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
            "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
            "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
            "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
            "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
            "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
            "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
            "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
            "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
            "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
            "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
            "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
            "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
            "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
            "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
            "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
            "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
            "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
            "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
            "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
            "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
            "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
            "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
            "X": ["10001", "01010", "00100", "00100", "00100", "01010", "10001"],
            "Y": ["10001", "01010", "00100", "00100", "00100", "00100", "00100"],
            "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
            " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
        }
        return {ch: np.array([[c == "1" for c in row] for row in glyph], dtype=bool) for ch, glyph in rows.items()}

    @staticmethod
    def _normalize_glyph(mask_crop, y_offset=0, line_height=None):
        ys, xs = np.where(mask_crop)
        if len(xs) == 0:
            return None
        crop = mask_crop[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        h, w = crop.shape[:2]
        if line_height:
            scale = 7.0 / max(float(line_height), 1.0)
        else:
            scale = min(5.0 / max(w, 1), 7.0 / max(h, 1))
        new_w = max(1, min(5, int(round(w * scale))))
        new_h = max(1, min(7, int(round(h * scale))))
        resized = cv2.resize(crop.astype(np.uint8) * 255, (new_w, new_h), interpolation=cv2.INTER_AREA)
        canvas = np.zeros((7, 5), dtype=bool)
        y0 = max(0, min(7 - new_h, int(round(float(y_offset) * scale))))
        x0 = (5 - new_w) // 2
        canvas[y0:y0 + new_h, x0:x0 + new_w] = resized > 80
        return canvas

    @classmethod
    def _recognize_cyan_digits(cls, mask):
        templates = cls._pixel_font_templates()
        digit_templates = {ch: templates[ch] for ch in "0123456789:"}
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
        components = []
        for idx in range(1, num_labels):
            x, y, w, h, area = stats[idx]
            if area < 2 or w > 14 or h < 2 or h > 20:
                continue
            components.append({"x": int(x), "y": int(y), "w": int(w), "h": int(h), "area": int(area), "label": idx})
        components.sort(key=lambda c: (c["x"], c["y"]))
        groups = []
        for comp in components:
            merged = False
            for group in groups:
                x_overlap = comp["x"] <= group["x"] + group["w"] + 1 and group["x"] <= comp["x"] + comp["w"] + 1
                y_close = comp["y"] <= group["y"] + group["h"] + 3 and group["y"] <= comp["y"] + comp["h"] + 3
                if x_overlap and y_close:
                    group["labels"].append(comp["label"])
                    group["x"] = min(group["x"], comp["x"])
                    group["y"] = min(group["y"], comp["y"])
                    group["w"] = max(group["x"] + group["w"], comp["x"] + comp["w"]) - group["x"]
                    group["h"] = max(group["y"] + group["h"], comp["y"] + comp["h"]) - group["y"]
                    merged = True
                    break
            if not merged:
                groups.append({**comp, "labels": [comp["label"]]})
        groups.sort(key=lambda g: g["x"])
        line_y0 = min((g["y"] for g in groups), default=0)
        line_height = max((g["h"] for g in groups), default=7)
        items = []
        for group in groups:
            group_mask = np.isin(labels, group["labels"])
            crop = group_mask[group["y"]:group["y"] + group["h"], group["x"]:group["x"] + group["w"]]
            glyph = cls._normalize_glyph(crop, y_offset=group["y"] - line_y0, line_height=line_height)
            if glyph is None:
                continue
            best_char, best_dist = None, 999
            for ch, tmpl in digit_templates.items():
                dist = int(np.count_nonzero(glyph != tmpl))
                if dist < best_dist:
                    best_char, best_dist = ch, dist
            if best_dist <= 12:
                items.append({"char": best_char, "x": group["x"], "y": group["y"], "w": group["w"], "h": group["h"], "dist": best_dist})
        return items

    @staticmethod
    def _parse_coordinate_items(items):
        text = "".join(item["char"] for item in items)
        m = re.search(r"(\d{1,4}):(\d{1,4})", text)
        if m:
            return m.group(1), m.group(2)
        digits = [item for item in items if item["char"].isdigit()]
        if len(digits) < 4:
            return None
        gaps = []
        for i in range(len(digits) - 1):
            gaps.append((digits[i + 1]["x"] - (digits[i]["x"] + digits[i]["w"]), i))
        gap, split_idx = max(gaps)
        if gap >= 4:
            left = "".join(item["char"] for item in digits[:split_idx + 1])
            right = "".join(item["char"] for item in digits[split_idx + 1:])
            if left and right:
                return left, right
        return None

    @classmethod
    def _render_map_name_template(cls, map_name):
        templates = cls._pixel_font_templates()
        normalized = cls._normalize_text(map_name).upper()
        normalized = "".join(ch if ch in templates else " " for ch in normalized).strip()
        if not normalized:
            return None
        width = len(normalized) * 6 - 1
        canvas = np.zeros((7, width), dtype=bool)
        for i, ch in enumerate(normalized):
            canvas[:, i * 6:i * 6 + 5] = templates[ch]
        return canvas

    @classmethod
    def _detect_known_map_name(cls, roi, coord_end_x, digit_y0, digit_y1):
        try:
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            # Ưu tiên ảnh mẫu tên map do người dùng chụp: templates/map_name_chientruong.png...
            if TEMPLATES_DIR.exists():
                for file_path in TEMPLATES_DIR.glob("map_name_*.png"):
                    try:
                        tmpl = cv2.imdecode(np.fromfile(str(file_path), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
                        if tmpl is None or tmpl.shape[0] > gray.shape[0] or tmpl.shape[1] > gray.shape[1]:
                            continue
                        res = cv2.matchTemplate(gray, tmpl, cv2.TM_CCOEFF_NORMED)
                        if float(res.max()) >= 0.82:
                            key = cls._normalize_text(file_path.stem.replace("map_name_", "")).replace(" ", "")
                            for map_name in cls.KNOWN_TRAIN_MAPS:
                                if cls._normalize_text(map_name).replace(" ", "") == key:
                                    return map_name
                    except Exception:
                        pass
            cyan = (roi[:, :, 0] > 140) & (roi[:, :, 1] > 120) & (roi[:, :, 2] < 80)
            text_mask = cyan | (gray > 150)
            num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(text_mask.astype(np.uint8), connectivity=8)
            comps = []
            for idx in range(1, num_labels):
                x, y, w, h, area = stats[idx]
                if x <= coord_end_x + 1 or area < 2 or w > 18 or h < 3 or h > 20:
                    continue
                if y + h < digit_y0 - 4 or y > digit_y1 + 4:
                    continue
                comps.append({"x": int(x), "y": int(y), "w": int(w), "h": int(h), "label": idx})
            comps.sort(key=lambda c: c["x"])
            if len(comps) > 2 and comps[0]["w"] <= 3:
                comps = comps[1:]
            if len(comps) > 2 and comps[-1]["w"] <= 3:
                comps = comps[:-1]
            if not comps:
                return None
            x0 = min(c["x"] for c in comps)
            y0 = min(c["y"] for c in comps)
            x1 = max(c["x"] + c["w"] for c in comps)
            y1 = max(c["y"] + c["h"] for c in comps)
            if x1 - x0 < 18 or y1 - y0 < 4:
                return None
            bracket_mask = np.isin(labels[y0:y1, x0:x1], [c["label"] for c in comps])
            scored = []
            for map_name in cls.KNOWN_TRAIN_MAPS:
                tmpl = cls._render_map_name_template(map_name)
                if tmpl is None:
                    continue
                rendered_w = max(1, int(round(tmpl.shape[1] * (y1 - y0) / 7.0)))
                width_factor = min(rendered_w, x1 - x0) / max(rendered_w, x1 - x0)
                resized = cv2.resize(tmpl.astype(np.uint8) * 255, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA) > 80
                inter = np.count_nonzero(resized & bracket_mask)
                union = np.count_nonzero(resized | bracket_mask)
                iou = inter / union if union else 0.0
                scored.append((iou * (0.5 + 0.5 * width_factor), map_name))
            scored.sort(reverse=True)
            if scored and scored[0][0] >= 0.30 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.04):
                return scored[0][1]
        except Exception:
            return None
        return None

    def _read_train_spot_cv(self, screen):
        """Đọc Map/X/Y từ thanh tiêu đề mini-map bằng OpenCV/NumPy, không cần Tesseract."""
        try:
            h, w = screen.shape[:2]
            roi_x0 = int(w * 0.58)
            roi_y1 = min(h, max(34, min(48, int(h * 0.07))))
            roi = screen[0:roi_y1, roi_x0:w]
            if roi.size == 0:
                return None
            cyan_mask = (roi[:, :, 0] > 140) & (roi[:, :, 1] > 120) & (roi[:, :, 2] < 80)
            items = self._recognize_cyan_digits(cyan_mask)
            parsed = self._parse_coordinate_items(items)
            if not parsed:
                return None
            result = {"train_x": parsed[0], "train_y": parsed[1]}
            coord_end_x = max(item["x"] + item["w"] for item in items)
            digit_y0 = min(item["y"] for item in items)
            digit_y1 = max(item["y"] + item["h"] for item in items)
            map_name = self._detect_known_map_name(roi, coord_end_x, digit_y0, digit_y1)
            if map_name:
                result["train_map_name"] = map_name
            return result
        except Exception:
            return None

    def btn_capture_train_spot(self):
        """Lưu vị trí bãi train hiện tại: chụp ảnh tham chiếu và đọc Map/X/Y bằng OpenCV."""
        if not self.selected_hwnd or not win32gui.IsWindow(self.selected_hwnd):
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn cửa sổ game hợp lệ trước!")
            return
        screen = GameWindowCapture.capture_window(self.selected_hwnd)
        if screen is None:
            messagebox.showerror("Lỗi", "Không thể chụp màn hình game!")
            return
        reference_path = BASE_DIR / "train_reference.png"
        try:
            ok, encoded = cv2.imencode(".png", screen)
            if ok:
                encoded.tofile(str(reference_path))
                self.config["train_reference_file"] = reference_path.name
        except Exception:
            pass

        read_result = self._read_train_spot_cv(screen)
        if read_result:
            if read_result.get("train_map_name"):
                self.cb_train_map.set(read_result["train_map_name"])
            if read_result.get("train_x"):
                self.ent_train_x.delete(0, tk.END)
                self.ent_train_x.insert(0, read_result["train_x"])
            if read_result.get("train_y"):
                self.ent_train_y.delete(0, tk.END)
                self.ent_train_y.insert(0, read_result["train_y"])
            self.update_cfg()
            self.log(f"[BAI TRAIN] Da lay vi tri hien tai bang OpenCV: {read_result}. Anh tham chieu: {reference_path.name}.")
            messagebox.showinfo("Đã lấy vị trí", "Đã điền Map/Tọa độ bãi train bằng OpenCV và lưu cấu hình.")
            return

        self.save_config()
        self.log(f"[BAI TRAIN] Da luu anh tham chieu bai train {reference_path.name}; chua doc duoc toa do cyan tren mini-map, hay dien Map/X/Y thu cong tren tab Bai Train.")
        messagebox.showinfo("Đã lưu ảnh bãi train", "Đã lưu ảnh tham chiếu bãi train. Chưa đọc được tọa độ cyan trên mini-map, bạn điền Map và tọa độ X/Y thủ công nhé.")

    def log(self, msg):
        # Engine chạy ở thread riêng, còn Tkinter chỉ an toàn khi sửa giao diện
        # từ thread chính. Đưa dòng nhật ký vào hàng đợi, thread chính sẽ in ra.
        t = time.strftime("%H:%M:%S")
        self._log_queue.put(f"[{t}] {msg}\n")

    def _poll_log_queue(self):
        try:
            while True:
                line = self._log_queue.get_nowait()
                self.txt_log.insert(tk.END, line)
                self.txt_log.see(tk.END)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_log_queue)

    def on_scale_npc(self, val):
        pct = int(float(val) * 100)
        self.lbl_npc_pct.config(text=f"{pct}%")
        self.config["npc_ratio_y"] = round(float(val), 2)

    def update_cfg(self):
        self.config["auto_daily"] = self.var_daily.get()
        try:
            self.config["max_daily"] = int(self.sp_max_daily.get())
        except ValueError:
            pass
        self.config["auto_attack"] = self.var_auto_attack.get()
        self.config["auto_pickup"] = self.var_pickup.get()
        self.config["auto_hp"] = self.var_hp.get()
        self.config["auto_mp"] = self.var_mp.get()
        # Phím bơm máu/mana: chuẩn hoá viết hoa, phím không hợp lệ thì coi như chưa gán.
        for cfg_key, entry in (("hp_key", self.ent_hp_key), ("mp_key", self.ent_mp_key)):
            raw = entry.get().strip().upper()
            self.config[cfg_key] = raw if AutoVLCMEngine.vk_from_key_name(raw) else ""
        try:
            self.config["potion_delay"] = max(0.5, float(self.ent_potion_delay.get()))
        except ValueError:
            pass

        # Bãi train & tự quay lại sau hồi sinh & hồi sinh Cách 2.
        if hasattr(self, "var_auto_return_train"):
            self.config["auto_return_train"] = bool(self.var_auto_return_train.get())
            if hasattr(self, "var_run_train_on_start"):
                self.config["run_train_on_start"] = bool(self.var_run_train_on_start.get())
            if hasattr(self, "var_auto_revive"):
                self.config["auto_revive"] = bool(self.var_auto_revive.get())
            if hasattr(self, "ent_revive_x"):
                try:
                    self.config["revive_ratio_x"] = max(0.0, min(1.0, float(self.ent_revive_x.get())))
                except ValueError:
                    pass
            if hasattr(self, "ent_revive_y"):
                try:
                    self.config["revive_ratio_y"] = max(0.0, min(1.0, float(self.ent_revive_y.get())))
                except ValueError:
                    pass

            self.config["train_map_name"] = self.cb_train_map.get().strip()
            self.config["train_x"] = self.ent_train_x.get().strip()
            self.config["train_y"] = self.ent_train_y.get().strip()
            method = self.var_train_return_method.get().strip().lower()
            self.config["train_return_method"] = method if method in ("map", "teleport") else "map"
            raw_teleport = self.ent_teleport_key.get().strip().upper()
            self.config["teleport_key"] = raw_teleport if AutoVLCMEngine.vk_from_key_name(raw_teleport) else ""
            for cfg_key, entry in (
                ("map_input_ratio_x", getattr(self, "ent_map_input_x", None)),
                ("map_input_ratio_y", getattr(self, "ent_map_input_y", None)),
                ("map_input_y_ratio_x", getattr(self, "ent_map_input_y_x", None)),
                ("map_input_y_ratio_y", getattr(self, "ent_map_input_y_y", None)),
                ("map_go_ratio_x", getattr(self, "ent_map_go_x", None)),
                ("map_go_ratio_y", getattr(self, "ent_map_go_y", None)),
            ):
                if entry is not None:
                    try:
                        self.config[cfg_key] = max(0.0, min(1.0, float(entry.get())))
                    except ValueError:
                        pass

        # Cập nhật danh sách skill được chọn & cooldown
        sel_skills = [k for k, v in self.skill_vars.items() if v.get()]
        self.config["selected_skills"] = sel_skills

        delays = {}
        for k, ent in self.skill_delay_entries.items():
            try:
                delays[k] = float(ent.get())
            except ValueError:
                delays[k] = 1.0
        self.config["skill_delays"] = delays
        self.save_config()

    def save_coords_settings(self):
        try:
            self.config["quest_offset_right"] = int(self.ent_q_right.get())
            self.config["quest_offset_top"] = int(self.ent_q_top.get())
            self.save_config()
            self.log("Đã lưu thiết lập tọa độ thành công.")
            messagebox.showinfo("Thành công", "Đã lưu thiết lập cấu hình!")
        except ValueError:
            messagebox.showerror("Lỗi", "Tọa độ phải là số nguyên!")

    def refresh_window_list(self):
        wins = GameWindowCapture.get_windows()
        self.win_map = {}
        items = []
        best_match = None

        for hwnd, title, w, h in wins:
            if "Auto Võ Lâm" in title or "Auto VLCM" in title or "Phân Tích" in title:
                continue
            display_name = f"{title} [{w}x{h}] (hwnd: {hwnd})"
            self.win_map[display_name] = hwnd
            items.append(display_name)

            t_low = title.lower()
            if any(k in t_low for k in ["mộng", "mong", "vlcm", "kiếm hiệp", "kiem hiep", "chí tôn", "chi ton", "mctair"]):
                if "máy chủ" in t_low or "server" in t_low or best_match is None:
                    best_match = display_name

        self.cb_windows["values"] = items
        if best_match:
            self.cb_windows.set(best_match)
            self.selected_hwnd = self.win_map[best_match]
            self.log(f"Đã tự động nhận diện cửa sổ game: {best_match}")
        elif items:
            self.cb_windows.current(0)
            self.selected_hwnd = self.win_map[items[0]]

    def on_window_selected(self, _):
        sel = self.cb_windows.get()
        if sel in self.win_map:
            self.selected_hwnd = self.win_map[sel]
            self.log(f"Đã chọn: {sel}")

    def btn_capture_test(self):
        if not self.selected_hwnd or not win32gui.IsWindow(self.selected_hwnd):
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn cửa sổ game hợp lệ!")
            return
        img = GameWindowCapture.capture_window(self.selected_hwnd)
        if img is not None:
            out_path = BASE_DIR / "capture.png"
            cv2.imencode(".png", img)[1].tofile(str(out_path))
            self.log(f"Đã lưu ảnh chụp màn hình game vào: {out_path}")
            messagebox.showinfo("Thành công", f"Đã chụp ảnh game thành công!\nLưu tại: {out_path.name}")
        else:
            messagebox.showerror("Lỗi", "Không thể chụp màn hình cửa sổ (có thể game đang bị thu nhỏ Minimize).")

    def btn_test_click_quest(self):
        if not self.selected_hwnd:
            return
        rect = win32gui.GetClientRect(self.selected_hwnd)
        w = rect[2] - rect[0]
        qx = w - int(self.ent_q_right.get())
        qy = int(self.ent_q_top.get())
        self.log(f"[TEST] Gửi click ngầm vào Nhiệm Vụ tại ({qx}, {qy})...")
        GameWindowCapture.post_click(self.selected_hwnd, qx, qy)

    def btn_test_revive_click(self):
        """Gửi 1 click ngầm vào đúng tọa độ nút Hồi sinh theo tỷ lệ cấu hình để kiểm tra trực quan."""
        if not self.selected_hwnd or not win32gui.IsWindow(self.selected_hwnd):
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn cửa sổ game hợp lệ trước!")
            return
        rect = win32gui.GetClientRect(self.selected_hwnd)
        w = max(rect[2] - rect[0], 800)
        h = max(rect[3] - rect[1], 600)
        try:
            rx_pct = float(self.ent_revive_x.get())
            ry_pct = float(self.ent_revive_y.get())
        except ValueError:
            rx_pct, ry_pct = 0.46, 0.58
        rx = int(w * rx_pct)
        ry = int(h * ry_pct)
        self.log(f"[TEST HỒI SINH] Gửi click ngầm vào nút Hồi Sinh tại ({rx}, {ry}) [tỷ lệ: {rx_pct*100:.1f}%, {ry_pct*100:.1f}%]...")
        GameWindowCapture.post_click(self.selected_hwnd, rx, ry)

    def btn_test_map_destination(self):
        """Test mở bản đồ M, điền X, Y và bấm nút Đi."""
        if not self.selected_hwnd or not win32gui.IsWindow(self.selected_hwnd):
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn cửa sổ game hợp lệ trước!")
            return
        self.update_cfg()
        test_engine = AutoVLCMEngine(self.selected_hwnd, self.config, self.log)
        def _run_test():
            self.log("[TEST BẢN ĐỒ] Bắt đầu thử mở bản đồ M và điền tọa độ...")
            GameWindowCapture.post_key(self.selected_hwnd, ord('M'))
            time.sleep(1.2)
            test_engine._submit_map_destination(use_ratio_fallback=True)
            time.sleep(1.0)
            GameWindowCapture.post_key(self.selected_hwnd, win32con.VK_ESCAPE)
            self.log("[TEST BẢN ĐỒ] Đã hoàn tất thử nghiệm bản đồ.")
        threading.Thread(target=_run_test, daemon=True).start()

    def trigger_return_train_now(self):
        """Kích hoạt tức thì quay lại bãi train (phím tắt F8 hoặc nút bấm)."""
        if not self.selected_hwnd or not win32gui.IsWindow(self.selected_hwnd):
            messagebox.showwarning("Cảnh báo", "Chưa chọn cửa sổ game hợp lệ!")
            return
        self.update_cfg()
        if self.engine and self.engine.running:
            self.log("[F8 / THỦ CÔNG] Đã nhận lệnh: Đang cho nhân vật chạy về bãi train...")
            self.engine.need_return_to_train = True
        else:
            self.log("[F8 / THỦ CÔNG] Auto chưa chạy; thực thi quy trình về bãi train 1 lần...")
            engine_once = AutoVLCMEngine(self.selected_hwnd, self.config, self.log)
            engine_once.running = True
            def _run_once():
                engine_once._return_to_train_spot()
                self.log("[F8 / THỦ CÔNG] Hoàn tất quy trình chạy về bãi train.")
            threading.Thread(target=_run_once, daemon=True).start()

    def toggle_auto(self):
        if self.engine and self.engine.running:
            self.stop_auto()
        else:
            self.start_auto()

    def start_auto(self):
        # Chan chay trung: bam F9 nhieu lan khong duoc tao them vong lap/thread moi.
        if (self.engine and self.engine.running) or (self.worker_thread and self.worker_thread.is_alive()):
            self.log("Auto dang chay roi, bo qua lenh bat lai (F10 de dung truoc).")
            return
        if not self.selected_hwnd or not win32gui.IsWindow(self.selected_hwnd):
            self.refresh_window_list()
            if not self.selected_hwnd:
                messagebox.showerror("Lỗi", "Chưa tìm thấy cửa sổ game!")
                return

        self.update_cfg()
        self.engine = AutoVLCMEngine(
            self.selected_hwnd, self.config, self.log,
            on_finished_cb=lambda: self.root.after(0, self._on_engine_finished),
        )
        self.worker_thread = threading.Thread(target=self.engine.run_loop, daemon=True)
        self.worker_thread.start()

        self.lbl_status.config(text="Trạng thái: ĐANG CHẠY AUTO NGẦM... (Bấm F10 để Dừng | F8: Về bãi train)", fg="#22c55e")
        self.btn_toggle.config(text="⏹ DỪNG AUTO [F10]", bg="#ef4444", activebackground="#dc2626")

    def stop_auto(self):
        if self.engine:
            self.engine.stop()
        self.lbl_status.config(text="Trạng thái: ĐÃ DỪNG (F9: Bắt đầu | F10: Dừng | F8: Về bãi train)", fg="#94a3b8")
        self.btn_toggle.config(text="▶ BẮT ĐẦU AUTO NGẦM [F9]", bg="#16a34a", activebackground="#15803d")

    def _on_engine_finished(self):
        # Vòng lặp tự kết thúc (đủ vòng nhiệm vụ ngày, cửa sổ game đóng...):
        # đưa nút bấm và dòng trạng thái về trạng thái chờ.
        self.lbl_status.config(text="Trạng thái: ĐÃ DỪNG (F9: Bắt đầu | F10: Dừng | F8: Về bãi train)", fg="#94a3b8")
        self.btn_toggle.config(text="▶ BẮT ĐẦU AUTO NGẦM [F9]", bg="#16a34a", activebackground="#15803d")

    def init_global_hotkeys(self):
        """Lắng nghe phím F8 / F9 / F10 toàn cục ngay cả khi đang ở ứng dụng khác"""
        if not HAS_PYNPUT:
            return
        def on_press(key):
            try:
                if key == keyboard.Key.f9:
                    self.root.after(0, self.start_auto)
                elif key == keyboard.Key.f10:
                    self.root.after(0, self.stop_auto)
                elif key == keyboard.Key.f8:
                    self.root.after(0, self.trigger_return_train_now)
            except Exception:
                pass

        listener = keyboard.Listener(on_press=on_press)
        listener.daemon = True
        listener.start()


def main():
    root = tk.Tk()
    app = ModernAutoVLCMGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
