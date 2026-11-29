import os
import sys
import time
import random
import threading
import json
import ctypes
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

import win32gui
import win32con
import win32api
import win32process
from pynput import keyboard

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config_bg.json")

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

class AutoVLCMBackgroundApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto VLCM / Mộng Kiếm Hiệp - Click Ngầm (Không Chiếm Chuột)")
        self.root.geometry("640x730")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        self.is_running = False
        self.worker_thread = None
        self.target_hwnd = None
        self.target_title = ""
        self.client_w = 1024
        self.client_h = 768

        # Vòng lặp nhiệm vụ ngày
        self.daily_round = 0
        self.max_daily_round = 20

        # Cài đặt offset responsive mặc định (chuẩn giao diện VLCM)
        # Bảng nhiệm vụ: Cách mép phải 145px, cách mép trên 270px
        self.quest_offset_right = 145
        self.quest_offset_top = 270

        # Nút NPC: Nằm giữa màn hình (offset_x = 0), chiều dọc ở mức 68% chiều cao
        self.npc_ratio_y = 0.68

        self.setup_ui()
        self.load_config()
        self.auto_bind_game_window()
        self.start_hotkeys()

    def setup_ui(self):
        style = ttk.Style()
        style.theme_use("clam")

        # Header
        admin_status = " [ADMINISTRATOR]" if is_admin() else " [CHƯA CHẠY QUYỀN ADMIN - HÃY CHẠY ADMIN]"
        admin_color = "#38bdf8" if is_admin() else "#fbbf24"

        header = tk.Frame(self.root, bg="#0f172a", pady=10)
        header.pack(fill="x")

        tk.Label(
            header,
            text=f"AUTO VLCM - CLICK NGẦM KHÔNG CHIẾM CHUỘT{admin_status}",
            font=("Segoe UI", 11, "bold"),
            fg=admin_color,
            bg="#0f172a"
        ).pack()

        self.lbl_status = tk.Label(
            header,
            text="Trạng thái: ĐANG CHỜ (Bấm F9 để Bắt đầu - F10 để Dừng)",
            font=("Segoe UI", 9, "bold"),
            fg="#f87171",
            bg="#0f172a"
        )
        self.lbl_status.pack(pady=3)

        # 1. KHUNG KẾT NỐI CỬA SỔ GAME (WINDOW BINDER)
        bind_group = tk.LabelFrame(
            self.root,
            text=" 1. Kết Nối Cửa Sổ Game (Chế độ Click Ngầm) ",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=8
        )
        bind_group.pack(fill="x", padx=10, pady=5)

        f_win = tk.Frame(bind_group)
        f_win.pack(fill="x", pady=2)
        tk.Label(f_win, text="Cửa sổ game:", width=14, anchor="w").pack(side="left")
        self.lbl_target_info = tk.Label(
            f_win,
            text="Chưa kết nối (Bấm nút tìm bên cạnh)",
            font=("Segoe UI", 9, "bold"),
            fg="#e11d48",
            anchor="w"
        )
        self.lbl_target_info.pack(side="left", fill="x", expand=True)

        btn_find = ttk.Button(f_win, text="🔍 Tự Tìm Cửa Sổ Game", command=self.auto_bind_game_window)
        btn_find.pack(side="right")

        f_test = tk.Frame(bind_group)
        f_test.pack(fill="x", pady=4)
        ttk.Button(f_test, text="🧪 Thử Click Ngầm Vào Nhiệm Vụ (Chuột bạn sẽ không di chuyển)", command=self.test_click_quest).pack(side="left", expand=True, fill="x", padx=2)
        ttk.Button(f_test, text="🧪 Thử Click Ngầm Vào NPC (Chuột bạn sẽ không di chuyển)", command=self.test_click_npc).pack(side="right", expand=True, fill="x", padx=2)

        # 2. KHUNG TỌA ĐỘ RESPONSIVE TỰ ĐỘNG
        resp_group = tk.LabelFrame(
            self.root,
            text=" 2. Tọa Độ Responsive Tự Động (Tự co giãn theo cửa sổ game) ",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=8
        )
        resp_group.pack(fill="x", padx=10, pady=5)

        # Vị trí dòng nhiệm vụ
        f_rq = tk.Frame(resp_group)
        f_rq.pack(fill="x", pady=3)
        tk.Label(f_rq, text="Dòng Nhiệm Vụ (Bên phải):", width=22, anchor="w").pack(side="left")
        self.lbl_calc_quest = tk.Label(f_rq, text="Tọa độ: (0, 0)", font=("Consolas", 9, "bold"), fg="#0284c7", width=18)
        self.lbl_calc_quest.pack(side="left")

        tk.Label(f_rq, text="Cách mép phải:").pack(side="left")
        self.ent_offset_right = ttk.Entry(f_rq, width=5)
        self.ent_offset_right.insert(0, str(self.quest_offset_right))
        self.ent_offset_right.pack(side="left", padx=2)
        tk.Label(f_rq, text="px | Từ trên xuống:").pack(side="left")
        self.ent_offset_top = ttk.Entry(f_rq, width=5)
        self.ent_offset_top.insert(0, str(self.quest_offset_top))
        self.ent_offset_top.pack(side="left", padx=2)
        tk.Label(f_rq, text="px").pack(side="left")

        # Vị trí nút NPC
        f_rnpc = tk.Frame(resp_group)
        f_rnpc.pack(fill="x", pady=3)
        tk.Label(f_rnpc, text="Nút Hoàn thành NPC:", width=22, anchor="w").pack(side="left")
        self.lbl_calc_npc = tk.Label(f_rnpc, text="Tọa độ: (0, 0)", font=("Consolas", 9, "bold"), fg="#0284c7", width=18)
        self.lbl_calc_npc.pack(side="left")

        tk.Label(f_rnpc, text="Độ cao khung thoại:").pack(side="left")
        self.scale_npc_y = ttk.Scale(f_rnpc, from_=0.55, to=0.85, value=0.68, command=self.on_scale_npc)
        self.scale_npc_y.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_scale_val = tk.Label(f_rnpc, text="68%", width=4)
        self.lbl_scale_val.pack(side="right")

        # 3. CHỌN NHIỆM VỤ & CHIẾN ĐẤU
        task_group = tk.LabelFrame(
            self.root,
            text=" 3. Thiết Lập Nhiệm Vụ & Hỗ Trợ Đánh Quái ",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=8
        )
        task_group.pack(fill="x", padx=10, pady=5)

        # Nhiệm vụ ngày
        f_d = tk.Frame(task_group)
        f_d.pack(fill="x", pady=2)
        self.var_daily = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_d, text="Tự động chạy tuần hoàn Nhiệm Vụ Ngày (20 vòng)", variable=self.var_daily).pack(side="left")

        self.lbl_round_info = tk.Label(f_d, text="Tiến độ: 0/20 vòng", font=("Segoe UI", 9, "bold"), fg="#16a34a")
        self.lbl_round_info.pack(side="left", padx=15)
        ttk.Button(f_d, text="Đặt lại vòng", command=self.reset_rounds).pack(side="right")

        # Hỗ trợ đánh quái & nhặt đồ
        f_c1 = tk.Frame(task_group)
        f_c1.pack(fill="x", pady=2)
        self.var_auto_attack = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_c1, text="Tự ấn phím [A] đánh quái ngầm", variable=self.var_auto_attack).pack(side="left")

        self.var_pickup = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_c1, text="Tự ấn phím [Space] nhặt đồ ngầm", variable=self.var_pickup).pack(side="left", padx=20)

        # Hồi phục
        f_c2 = tk.Frame(task_group)
        f_c2.pack(fill="x", pady=2)
        self.var_hp = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_c2, text="Tự bơm Máu (phím 1)", variable=self.var_hp).pack(side="left")

        self.var_mp = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_c2, text="Tự bơm Mana (phím 2)", variable=self.var_mp).pack(side="left", padx=20)

        # 4. NÚT ĐIỀU KHIỂN CHÍNH
        ctrl_frame = tk.Frame(self.root, pady=6, padx=10)
        ctrl_frame.pack(fill="x")

        self.btn_toggle = tk.Button(
            ctrl_frame,
            text="▶ BẮT ĐẦU AUTO NGẦM [F9]",
            font=("Segoe UI", 11, "bold"),
            bg="#16a34a",
            fg="white",
            activebackground="#15803d",
            height=2,
            command=self.toggle_auto
        )
        self.btn_toggle.pack(fill="x")

        # 5. BẢNG LOG THỜI GIAN THỰC
        log_group = tk.LabelFrame(
            self.root,
            text=" 4. Nhật Ký Hoạt Động Ngầm ",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5
        )
        log_group.pack(fill="both", expand=True, padx=10, pady=5)

        self.txt_log = scrolledtext.ScrolledText(log_group, height=9, font=("Consolas", 8), bg="#0f172a", fg="#e2e8f0")
        self.txt_log.pack(fill="both", expand=True)

        self.log("Auto Click Ngầm sẵn sàng. Chuột bạn hoàn toàn tự do khi auto chạy!")

    def log(self, msg):
        t_str = time.strftime("%H:%M:%S")
        self.txt_log.insert(tk.END, f"[{t_str}] {msg}\n")
        self.txt_log.see(tk.END)

    def on_scale_npc(self, val):
        pct = int(float(val) * 100)
        self.lbl_scale_val.config(text=f"{pct}%")
        self.update_calculated_coords()

    def auto_bind_game_window(self):
        """Tự động tìm kiếm cửa sổ game Mộng Kiếm Hiệp / VLCM"""
        found_hwnds = []

        def enum_cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                cls = win32gui.GetClassName(hwnd)
                rect = win32gui.GetWindowRect(hwnd)
                w = rect[2] - rect[0]
                h = rect[3] - rect[1]

                # Bỏ qua cửa sổ quá nhỏ hoặc chính cửa sổ auto
                if w < 300 or h < 300 or "Auto VLCM" in title:
                    return

                # Tìm theo từ khóa game
                keywords = ["mộng kiếm hiệp", "mộng chí tôn", "mongkiemhiep", "flash", "võ lâm", "vo lam"]
                if any(k in title.lower() for k in keywords) or any(k in cls.lower() for k in ["flash", "air", "macromedia", "apollo"]):
                    found_hwnds.append((hwnd, title, cls, w, h))

        try:
            win32gui.EnumWindows(enum_cb, None)
        except Exception as e:
            self.log(f"Lỗi quét cửa sổ: {e}")

        if found_hwnds:
            # Chọn cửa sổ lớn nhất phù hợp
            self.target_hwnd, self.target_title, cls, w, h = found_hwnds[0]
            self.lbl_target_info.config(
                text=f"Đã kết nối: [{self.target_title}] ({w}x{h}) - HWND: {self.target_hwnd}",
                fg="#16a34a"
            )
            self.log(f"-> Kết nối thành công cửa sổ game: '{self.target_title}' (Kích thước: {w}x{h})")
            self.update_calculated_coords()
        else:
            self.lbl_target_info.config(text="Không tìm thấy game! Hãy mở game lên rồi bấm 'Tìm lại'", fg="#e11d48")
            self.log("[CẢNH BÁO] Không tìm thấy cửa sổ game nào đang chạy!")

    def get_game_client_size(self):
        if self.target_hwnd and win32gui.IsWindow(self.target_hwnd):
            try:
                rect = win32gui.GetClientRect(self.target_hwnd)
                w = rect[2] - rect[0]
                h = rect[3] - rect[1]
                if w > 100 and h > 100:
                    return w, h
            except Exception:
                pass
        return 1024, 768

    def calculate_coords(self):
        w, h = self.get_game_client_size()
        try:
            offset_right = int(self.ent_offset_right.get())
        except ValueError:
            offset_right = 145

        try:
            offset_top = int(self.ent_offset_top.get())
        except ValueError:
            offset_top = 270

        ratio_npc_y = self.scale_npc_y.get()

        # Tọa độ dòng nhiệm vụ (Góc trên bên phải)
        quest_x = max(10, w - offset_right)
        quest_y = max(10, offset_top)

        # Tọa độ nút Hoàn thành NPC (Trục giữa, 68% chiều cao)
        npc_x = w // 2
        npc_y = int(h * ratio_npc_y)

        return (quest_x, quest_y), (npc_x, npc_y), w, h

    def update_calculated_coords(self):
        (qx, qy), (nx, ny), w, h = self.calculate_coords()
        self.lbl_calc_quest.config(text=f"Tọa độ: ({qx}, {qy})")
        self.lbl_calc_npc.config(text=f"Tọa độ: ({nx}, {ny})")

    def post_background_click(self, x, y):
        """Gửi lệnh click chuột ngầm vào cửa sổ game mà không di chuyển chuột thật"""
        if not self.target_hwnd or not win32gui.IsWindow(self.target_hwnd):
            self.auto_bind_game_window()
            if not self.target_hwnd:
                self.log("Không có cửa sổ game để gửi click!")
                return False

        # Thêm độ lệch ngẫu nhiên 1-2px để chống bot
        x += random.randint(-1, 1)
        y += random.randint(-1, 1)

        lParam = win32api.MAKELONG(int(x), int(y))

        # Đánh thức cửa sổ (không đưa lên foreground)
        win32gui.PostMessage(self.target_hwnd, win32con.WM_ACTIVATE, win32con.WA_ACTIVE, 0)
        time.sleep(0.02)

        # Di chuyển chuột ngầm trong client
        win32gui.PostMessage(self.target_hwnd, win32con.WM_MOUSEMOVE, 0, lParam)
        time.sleep(0.03)

        # Click ngầm
        win32gui.PostMessage(self.target_hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lParam)
        time.sleep(0.05)
        win32gui.PostMessage(self.target_hwnd, win32con.WM_LBUTTONUP, 0, lParam)

        # Gửi thêm cho các window con (Flash container nếu có)
        def enum_child(child, _):
            try:
                pt = win32gui.ScreenToClient(child, win32gui.ClientToScreen(self.target_hwnd, (int(x), int(y))))
                c_lParam = win32api.MAKELONG(pt[0], pt[1])
                win32gui.PostMessage(child, win32con.WM_MOUSEMOVE, 0, c_lParam)
                win32gui.PostMessage(child, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, c_lParam)
                time.sleep(0.03)
                win32gui.PostMessage(child, win32con.WM_LBUTTONUP, 0, c_lParam)
            except Exception:
                pass
            return True

        win32gui.EnumChildWindows(self.target_hwnd, enum_child, None)
        return True

    def post_background_key(self, vk_code):
        """Gửi phím ngầm vào game"""
        if not self.target_hwnd or not win32gui.IsWindow(self.target_hwnd):
            return

        win32gui.PostMessage(self.target_hwnd, win32con.WM_KEYDOWN, vk_code, 0)
        time.sleep(0.04)
        win32gui.PostMessage(self.target_hwnd, win32con.WM_KEYUP, vk_code, 0)

        def enum_child(child, _):
            try:
                win32gui.PostMessage(child, win32con.WM_KEYDOWN, vk_code, 0)
                win32gui.PostMessage(child, win32con.WM_KEYUP, vk_code, 0)
            except Exception:
                pass
            return True

        win32gui.EnumChildWindows(self.target_hwnd, enum_child, None)

    def test_click_quest(self):
        (qx, qy), _, _, _ = self.calculate_coords()
        self.log(f"[TEST NGẦM] Gửi click vào Nhiệm Vụ tại ({qx}, {qy})...")
        if self.post_background_click(qx, qy):
            self.log("-> Đã gửi click ngầm thành công! Hãy nhìn vào game xem nhân vật có chạy không.")

    def test_click_npc(self):
        _, (nx, ny), _, _ = self.calculate_coords()
        self.log(f"[TEST NGẦM] Gửi click vào NPC tại ({nx}, {ny})...")
        if self.post_background_click(nx, ny):
            self.log("-> Đã gửi click ngầm thành công! Hãy xem thoại NPC có được bấm không.")

    def reset_rounds(self):
        self.daily_round = 0
        self.lbl_round_info.config(text=f"Tiến độ: 0/{self.max_daily_round} vòng")
        self.log("Đã đặt lại số vòng nhiệm vụ ngày về 0.")

    def toggle_auto(self):
        if not self.is_running:
            self.start_auto()
        else:
            self.stop_auto()

    def start_auto(self):
        if not self.target_hwnd or not win32gui.IsWindow(self.target_hwnd):
            self.auto_bind_game_window()
            if not self.target_hwnd:
                messagebox.showerror("Chưa tìm thấy game", "Vui lòng mở game Mộng Kiếm Hiệp trước khi bắt đầu!")
                return

        self.is_running = True
        self.lbl_status.config(text="Trạng thái: ĐANG CHẠY NGẦM... (Bấm F10 để Dừng)", fg="#22c55e")
        self.btn_toggle.config(text="⏹ DỪNG AUTO [F10]", bg="#ef4444", activebackground="#dc2626")
        self.log(">>> KHỞI ĐỘNG AUTO NGẦM (CHUỘT BẠN HOÀN TOÀN TỰ DO) <<<")

        self.worker_thread = threading.Thread(target=self.bg_loop, daemon=True)
        self.worker_thread.start()

    def stop_auto(self):
        self.is_running = False
        self.lbl_status.config(text="Trạng thái: ĐÃ DỪNG (Bấm F9 để Bắt đầu)", fg="#f87171")
        self.btn_toggle.config(text="▶ BẮT ĐẦU AUTO NGẦM [F9]", bg="#16a34a", activebackground="#15803d")
        self.log(">>> ĐÃ DỪNG AUTO <<<")

    def bg_loop(self):
        last_combat_time = 0
        last_potion_time = 0

        while self.is_running:
            try:
                (qx, qy), (nx, ny), w, h = self.calculate_coords()
                now = time.time()

                # --- 1. BƯỚC A: CLICK DÒNG NHIỆM VỤ ĐỂ NHÂN VẬT TỰ CHẠY ---
                self.log(f"-> [Click Ngầm] Bấm dòng Nhiệm Vụ tại ({qx}, {qy})...")
                self.post_background_click(qx, qy)

                # Chờ xuất phát & kích hoạt đánh quái
                time.sleep(1.2)
                if not self.is_running:
                    break

                if self.var_auto_attack.get():
                    self.post_background_key(ord('A'))

                # --- 2. BƯỚC B: THỜI GIAN CHỜ DI CHUYỂN HOẶC ĐÁNH QUÁI (4 giây) ---
                for _ in range(8):
                    if not self.is_running:
                        break
                    time.sleep(0.5)

                    # Nhặt đồ ngầm
                    if self.var_pickup.get():
                        self.post_background_key(win32con.VK_SPACE)

                    # Bơm máu & mana ngầm
                    if now - last_potion_time >= 4.0:
                        last_potion_time = now
                        if self.var_hp.get():
                            self.post_background_key(ord('1'))
                        if self.var_mp.get():
                            self.post_background_key(ord('2'))

                if not self.is_running:
                    break

                # --- 3. BƯỚC C: CLICK TRẢ / TIẾP NHẬN TẠI NPC ---
                self.log(f"-> [Click Ngầm] Bấm nút Hoàn thành/Tiếp nhận NPC tại ({nx}, {ny})...")
                self.post_background_click(nx, ny)
                time.sleep(0.8)

                # Click thêm lần nữa để bỏ qua hội thoại nếu có
                self.post_background_click(nx, ny)

                # Cập nhật vòng nhiệm vụ ngày
                if self.var_daily.get() and self.daily_round < self.max_daily_round:
                    self.daily_round += 1
                    self.root.after(0, lambda: self.lbl_round_info.config(text=f"Tiến độ: {self.daily_round}/{self.max_daily_round} vòng"))
                    self.log(f"-> Đã xong vòng [{self.daily_round}/{self.max_daily_round}]!")

                    if self.daily_round >= self.max_daily_round:
                        self.log("🎉 ĐÃ HOÀN TẤT ĐỦ 20 VÒNG NHIỆM VỤ NGÀY!")
                        self.root.after(0, self.stop_auto)
                        break

                # Nghỉ trước chu kỳ tiếp theo
                time.sleep(2.0 + random.uniform(0.1, 0.4))

            except Exception as e:
                self.log(f"Lỗi vòng ngầm: {e}")
                time.sleep(1.5)

    def start_hotkeys(self):
        def on_press(key):
            try:
                if key == keyboard.Key.f9:
                    self.root.after(0, self.start_auto)
                elif key == keyboard.Key.f10:
                    self.root.after(0, self.stop_auto)
            except Exception:
                pass

        listener = keyboard.Listener(on_press=on_press)
        listener.daemon = True
        listener.start()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    c = json.load(f)
                    self.quest_offset_right = c.get("offset_right", 145)
                    self.quest_offset_top = c.get("offset_top", 270)
                    self.npc_ratio_y = c.get("npc_ratio", 0.68)
                    self.ent_offset_right.delete(0, tk.END)
                    self.ent_offset_right.insert(0, str(self.quest_offset_right))
                    self.ent_offset_top.delete(0, tk.END)
                    self.ent_offset_top.insert(0, str(self.quest_offset_top))
                    self.scale_npc_y.set(self.npc_ratio_y)
                    self.lbl_scale_val.config(text=f"{int(self.npc_ratio_y * 100)}%")
            except Exception:
                pass

    def save_config(self):
        try:
            offset_right = int(self.ent_offset_right.get())
            offset_top = int(self.ent_offset_top.get())
            npc_ratio = self.scale_npc_y.get()
            c = {
                "offset_right": offset_right,
                "offset_top": offset_top,
                "npc_ratio": npc_ratio
            }
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(c, f, indent=4)
        except Exception:
            pass


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoVLCMBackgroundApp(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app.save_config(), root.destroy()))
    root.mainloop()
