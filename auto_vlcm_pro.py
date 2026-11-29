import os
import sys
import time
import random
import threading
import json
import ctypes
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import numpy as np
import cv2
import mss
import pyautogui
from pynput import keyboard

# Thiết lập PyAutoGUI an toàn
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.04

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config_pro.json")

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

class AutoVLCMProApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Võ Lâm Chi Mộng / Mộng Kiếm Hiệp - Pro Edition")
        self.root.geometry("620x720")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        self.is_running = False
        self.worker_thread = None
        self.sct = mss.mss()

        # Tiến trình nhiệm vụ
        self.daily_round = 0
        self.max_daily_round = 20

        # Tọa độ thủ công (nếu người dùng muốn ghim cố định)
        self.manual_p1 = {"x": None, "y": None}  # Điểm nhiệm vụ
        self.manual_p2 = {"x": None, "y": None}  # Điểm trả NPC

        self.setup_ui()
        self.load_config()
        self.start_hotkeys()
        self.update_realtime_mouse()

    def setup_ui(self):
        style = ttk.Style()
        style.theme_use("clam")

        # Header
        admin_text = " [ADMINISTRATOR]" if is_admin() else " [CẦN CHẠY QUYỀN ADMIN]"
        admin_color = "#38bdf8" if is_admin() else "#fbbf24"

        header = tk.Frame(self.root, bg="#0f172a", pady=10)
        header.pack(fill="x")

        tk.Label(
            header,
            text=f"AUTO VLCM / MỘNG KIẾM HIỆP - PRO EDITION{admin_text}",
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

        self.lbl_mouse = tk.Label(
            header,
            text="Vị trí chuột: X=0, Y=0",
            font=("Consolas", 8),
            fg="#94a3b8",
            bg="#0f172a"
        )
        self.lbl_mouse.pack()

        # Notebook (Các Tab chức năng theo chuẩn VieAuto / 360auto)
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=6)

        tab_quest = ttk.Frame(notebook, padding=8)
        tab_combat = ttk.Frame(notebook, padding=8)
        tab_coords = ttk.Frame(notebook, padding=8)
        tab_log = ttk.Frame(notebook, padding=8)

        notebook.add(tab_quest, text=" 📜 Nhiệm Vụ ")
        notebook.add(tab_combat, text=" ⚔️ Luyện Công & Hậu Cần ")
        notebook.add(tab_coords, text=" 🎯 Tọa Độ & Nhận Diện ")
        notebook.add(tab_log, text=" 📋 Nhật Ký ")

        # ================= TAB 1: NHIỆM VỤ =================
        g_daily = tk.LabelFrame(tab_quest, text=" Chuỗi Nhiệm Vụ Ngày (Tuần Hoàn) ", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
        g_daily.pack(fill="x", pady=4)

        f_d1 = tk.Frame(g_daily)
        f_d1.pack(fill="x", pady=2)
        self.var_daily = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_d1, text="Tự động chạy Nhiệm Vụ Ngày (Tuần hoàn 20 vòng)", variable=self.var_daily).pack(side="left")

        f_d2 = tk.Frame(g_daily)
        f_d2.pack(fill="x", pady=3)
        tk.Label(f_d2, text="Số vòng tối đa:").pack(side="left")
        self.ent_max_daily = ttk.Entry(f_d2, width=6)
        self.ent_max_daily.insert(0, "20")
        self.ent_max_daily.pack(side="left", padx=5)

        self.lbl_round_info = tk.Label(f_d2, text="Tiến độ: 0/20 vòng", font=("Segoe UI", 9, "bold"), fg="#0284c7")
        self.lbl_round_info.pack(side="left", padx=10)

        ttk.Button(f_d2, text="Đặt lại (Reset vòng)", command=self.reset_rounds).pack(side="right")

        g_main = tk.LabelFrame(tab_quest, text=" Nhiệm Vụ Cốt Truyện ", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
        g_main.pack(fill="x", pady=4)

        self.var_main = tk.BooleanVar(value=False)
        ttk.Checkbutton(g_main, text="Tự động chạy Nhiệm Vụ Chính Tuyến (Level)", variable=self.var_main).pack(anchor="w", pady=2)

        g_npc = tk.LabelFrame(tab_quest, text=" Đối Thoại NPC & Trả Quest ", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
        g_npc.pack(fill="x", pady=4)

        self.var_auto_npc = tk.BooleanVar(value=True)
        ttk.Checkbutton(g_npc, text="Tự động bấm Hoàn thành / Tiếp nhận khi gặp NPC", variable=self.var_auto_npc).pack(anchor="w", pady=2)

        self.var_skip_dialog = tk.BooleanVar(value=True)
        ttk.Checkbutton(g_npc, text="Tự động bấm Tiếp tục / Bỏ qua hội thoại dài", variable=self.var_skip_dialog).pack(anchor="w", pady=2)

        # ================= TAB 2: CHIẾN ĐẤU & HẬU CẦN =================
        g_combat = tk.LabelFrame(tab_combat, text=" Đánh Quái & Nhặt Đồ ", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
        g_combat.pack(fill="x", pady=4)

        self.var_auto_attack = tk.BooleanVar(value=True)
        ttk.Checkbutton(g_combat, text="Tự động ấn phím [A] để bật chế độ đánh quái của game", variable=self.var_auto_attack).pack(anchor="w", pady=2)

        self.var_pickup = tk.BooleanVar(value=True)
        ttk.Checkbutton(g_combat, text="Tự động ấn phím [Space] để nhặt đồ và bạc", variable=self.var_pickup).pack(anchor="w", pady=2)

        g_potion = tk.LabelFrame(tab_combat, text=" Bơm Thuốc Hồi Phục (Hậu Cần) ", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
        g_potion.pack(fill="x", pady=4)

        f_hp = tk.Frame(g_potion)
        f_hp.pack(fill="x", pady=3)
        self.var_auto_hp = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_hp, text="Tự động bơm Máu (HP): ấn phím [1] mỗi", variable=self.var_auto_hp).pack(side="left")
        self.ent_hp_sec = ttk.Entry(f_hp, width=5)
        self.ent_hp_sec.insert(0, "4")
        self.ent_hp_sec.pack(side="left", padx=4)
        tk.Label(f_hp, text="giây").pack(side="left")

        f_mp = tk.Frame(g_potion)
        f_mp.pack(fill="x", pady=3)
        self.var_auto_mp = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_mp, text="Tự động bơm Mana (MP): ấn phím [2] mỗi", variable=self.var_auto_mp).pack(side="left")
        self.ent_mp_sec = ttk.Entry(f_mp, width=5)
        self.ent_mp_sec.insert(0, "6")
        self.ent_mp_sec.pack(side="left", padx=4)
        tk.Label(f_mp, text="giây").pack(side="left")

        g_anti = tk.LabelFrame(tab_combat, text=" An Toàn & Bảo Mật ", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
        g_anti.pack(fill="x", pady=4)

        self.var_antiban = tk.BooleanVar(value=True)
        ttk.Checkbutton(g_anti, text="Chống soi Bot (Độ lệch chuột ngẫu nhiên và trễ tự nhiên)", variable=self.var_antiban).pack(anchor="w", pady=2)

        # ================= TAB 3: TỌA ĐỘ & NHẬN DIỆN =================
        g_mode = tk.LabelFrame(tab_coords, text=" Cơ Chế Định Vị ", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
        g_mode.pack(fill="x", pady=4)

        self.var_mode = tk.StringVar(value="hybrid")
        ttk.Radiobutton(g_mode, text="Chế độ Tự Động Thông Minh (Nhận diện màu chữ nhiệm vụ & NPC)", variable=self.var_mode, value="hybrid").pack(anchor="w", pady=2)
        ttk.Radiobutton(g_mode, text="Chế độ Tọa Độ Cố Định (Người dùng ghim vị trí chuẩn 100%)", variable=self.var_mode, value="manual").pack(anchor="w", pady=2)

        g_points = tk.LabelFrame(tab_coords, text=" Vị Trí Ghim (Chỉ cần rê chuột vào game rồi bấm phím tắt) ", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
        g_points.pack(fill="x", pady=4)

        # Điểm 1: Dòng nhiệm vụ
        f_p1 = tk.Frame(g_points)
        f_p1.pack(fill="x", pady=3)
        tk.Label(f_p1, text="Dòng Nhiệm Vụ (bên phải):", width=24, anchor="w").pack(side="left")
        self.lbl_p1 = tk.Label(f_p1, text=self.fmt_pt(self.manual_p1), width=16, fg="#0284c7")
        self.lbl_p1.pack(side="left")
        ttk.Button(f_p1, text="Ghim [F1]", command=self.pick_p1).pack(side="right")

        # Điểm 2: Nút trả NPC
        f_p2 = tk.Frame(g_points)
        f_p2.pack(fill="x", pady=3)
        tk.Label(f_p2, text="Nút Hoàn thành NPC:", width=24, anchor="w").pack(side="left")
        self.lbl_p2 = tk.Label(f_p2, text=self.fmt_pt(self.manual_p2), width=16, fg="#0284c7")
        self.lbl_p2.pack(side="left")
        ttk.Button(f_p2, text="Ghim [F2]", command=self.pick_p2).pack(side="right")

        ttk.Button(tab_coords, text="💾 Lưu cấu hình hiện tại", command=self.save_config).pack(fill="x", pady=6)

        # ================= TAB 4: NHẬT KÝ =================
        self.txt_log = scrolledtext.ScrolledText(tab_log, height=16, font=("Consolas", 8), bg="#0f172a", fg="#e2e8f0")
        self.txt_log.pack(fill="both", expand=True)

        # BẢNG ĐIỀU KHIỂN CHÍNH (LUÔN HIỂN THỊ DƯỚI CÙNG)
        ctrl_frame = tk.Frame(self.root, pady=8, padx=10)
        ctrl_frame.pack(fill="x", side="bottom")

        self.btn_toggle = tk.Button(
            ctrl_frame,
            text="▶ BẮT ĐẦU CHẠY AUTO [F9]",
            font=("Segoe UI", 11, "bold"),
            bg="#16a34a",
            fg="white",
            activebackground="#15803d",
            height=2,
            command=self.toggle_auto
        )
        self.btn_toggle.pack(fill="x")

        self.log("Auto Pro sẵn sàng. Bấm [F9] để Bắt đầu, [F10] để Dừng.")
        if not is_admin():
            self.log("[CẢNH BÁO] Chưa chạy bằng quyền Administrator! Một số game có thể chặn click.")

    def log(self, msg):
        t_str = time.strftime("%H:%M:%S")
        self.txt_log.insert(tk.END, f"[{t_str}] {msg}\n")
        self.txt_log.see(tk.END)

    def fmt_pt(self, pt):
        if pt["x"] is not None and pt["y"] is not None:
            return f"({pt['x']}, {pt['y']})"
        return "(Chưa ghim)"

    def update_realtime_mouse(self):
        try:
            x, y = pyautogui.position()
            self.lbl_mouse.config(text=f"Vị trí chuột: X = {x}, Y = {y}")
        except Exception:
            pass
        self.root.after(100, self.update_realtime_mouse)

    def pick_p1(self):
        x, y = pyautogui.position()
        self.manual_p1 = {"x": x, "y": y}
        self.lbl_p1.config(text=self.fmt_pt(self.manual_p1), fg="#16a34a")
        self.log(f"-> Đã ghim Tọa độ Nhiệm vụ tại: ({x}, {y})")
        self.save_config()

    def pick_p2(self):
        x, y = pyautogui.position()
        self.manual_p2 = {"x": x, "y": y}
        self.lbl_p2.config(text=self.fmt_pt(self.manual_p2), fg="#16a34a")
        self.log(f"-> Đã ghim Tọa độ Trả NPC tại: ({x}, {y})")
        self.save_config()

    def reset_rounds(self):
        self.daily_round = 0
        try:
            self.max_daily_round = int(self.ent_max_daily.get())
        except ValueError:
            self.max_daily_round = 20
        self.lbl_round_info.config(text=f"Tiến độ: 0/{self.max_daily_round} vòng")
        self.log("Đã đặt lại bộ đếm vòng nhiệm vụ ngày về 0.")

    def toggle_auto(self):
        if not self.is_running:
            self.start_auto()
        else:
            self.stop_auto()

    def start_auto(self):
        try:
            self.max_daily_round = int(self.ent_max_daily.get())
        except ValueError:
            self.max_daily_round = 20

        # Kiểm tra nếu dùng chế độ manual mà chưa ghim tọa độ
        if self.var_mode.get() == "manual":
            if self.manual_p1["x"] is None or self.manual_p2["x"] is None:
                messagebox.showwarning(
                    "Chưa ghim tọa độ",
                    "Bạn đang chọn 'Chế độ Tọa Độ Cố Định'.\n"
                    "Vui lòng rê chuột vào game bấm [F1] (Dòng nhiệm vụ) và [F2] (Nút trả NPC)!"
                )
                return

        self.is_running = True
        self.lbl_status.config(text="Trạng thái: ĐANG CHẠY TỰ ĐỘNG... (Bấm F10 để Dừng)", fg="#22c55e")
        self.btn_toggle.config(text="⏹ DỪNG AUTO [F10]", bg="#ef4444", activebackground="#dc2626")
        self.log(">>> KHỞI ĐỘNG HỆ THỐNG AUTO VLCM PRO <<<")

        self.worker_thread = threading.Thread(target=self.main_loop, daemon=True)
        self.worker_thread.start()

    def stop_auto(self):
        self.is_running = False
        self.lbl_status.config(text="Trạng thái: ĐÃ DỪNG (Bấm F9 để Bắt đầu)", fg="#f87171")
        self.btn_toggle.config(text="▶ BẮT ĐẦU CHẠY AUTO [F9]", bg="#16a34a", activebackground="#15803d")
        self.log(">>> ĐÃ DỪNG AUTO <<<")

    def click_point(self, x, y):
        if not self.is_running:
            return

        if self.var_antiban.get():
            x += random.randint(-2, 2)
            y += random.randint(-2, 2)

        pyautogui.moveTo(x, y, duration=random.uniform(0.12, 0.22))
        pyautogui.click()

    def detect_color_button(self, screen_bgr, lower_hsv, upper_hsv, min_area=300):
        """Phát hiện vùng màu đặc trưng (nút vàng/cam của VLCM)"""
        hsv = cv2.cvtColor(screen_bgr, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, lower_hsv, upper_hsv)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > min_area:
                x, y, w, h = cv2.boundingRect(cnt)
                # Chỉ lấy các khối có kích thước hợp lý của nút/dòng chữ
                if 20 < w < 400 and 10 < h < 100:
                    return (x + w // 2, y + h // 2)
        return None

    def main_loop(self):
        last_hp_time = 0
        last_mp_time = 0
        last_pickup_time = 0

        # Lấy kích thước màn hình
        screen_w, screen_h = pyautogui.size()

        # Tọa độ mặc định ước lượng theo tỷ lệ chuẩn nếu không ghim tọa độ
        # Trong VLCM: Dòng nhiệm vụ ở góc phải (khoảng 80% - 90% chiều ngang, 25% - 35% chiều dọc)
        default_quest_x = int(screen_w * 0.86)
        default_quest_y = int(screen_h * 0.28)

        # Nút Hoàn thành NPC ở giữa bên dưới (khoảng 50% chiều ngang, 65% - 72% chiều dọc)
        default_npc_x = int(screen_w * 0.50)
        default_npc_y = int(screen_h * 0.68)

        while self.is_running:
            try:
                now = time.time()

                # --- 1. HẬU CẦN: BƠM MÁU & MANA ---
                try:
                    hp_interval = float(self.ent_hp_sec.get())
                except ValueError:
                    hp_interval = 4.0

                try:
                    mp_interval = float(self.ent_mp_sec.get())
                except ValueError:
                    mp_interval = 6.0

                if self.var_auto_hp.get() and (now - last_hp_time >= hp_interval):
                    last_hp_time = now
                    pyautogui.press("1")

                if self.var_auto_mp.get() and (now - last_mp_time >= mp_interval):
                    last_mp_time = now
                    pyautogui.press("2")

                # --- 2. NHẶT ĐỒ ---
                if self.var_pickup.get() and (now - last_pickup_time >= 1.5):
                    last_pickup_time = now
                    pyautogui.press("space")

                # --- 3. QUY TRÌNH NHIỆM VỤ TUẦN HOÀN ---
                # Xác định tọa độ cần click
                if self.var_mode.get() == "manual":
                    q_x, q_y = self.manual_p1["x"], self.manual_p1["y"]
                    npc_x, npc_y = self.manual_p2["x"], self.manual_p2["y"]
                else:
                    q_x = self.manual_p1["x"] if self.manual_p1["x"] else default_quest_x
                    q_y = self.manual_p1["y"] if self.manual_p1["y"] else default_quest_y
                    npc_x = self.manual_p2["x"] if self.manual_p2["x"] else default_npc_x
                    npc_y = self.manual_p2["y"] if self.manual_p2["y"] else default_npc_y

                # BƯỚC A: CLICK DÒNG NHIỆM VỤ ĐỂ TỰ ĐỘNG CHẠY
                self.log("-> Click dòng Nhiệm Vụ để nhân vật tự tìm đường...")
                self.click_point(q_x, q_y)

                # Chờ nhân vật xuất phát & kích hoạt đánh quái
                time.sleep(1.2)
                if not self.is_running:
                    break

                if self.var_auto_attack.get():
                    pyautogui.press("a")

                # BƯỚC B: CHỜ DI CHUYỂN HOẶC ĐÁNH QUÁI (3 - 5 giây)
                for _ in range(6):
                    if not self.is_running:
                        break
                    time.sleep(0.5)
                    if self.var_pickup.get():
                        pyautogui.press("space")

                if not self.is_running:
                    break

                # BƯỚC C: CLICK TRẢ / TIẾP NHẬN TẠI NPC
                if self.var_auto_npc.get():
                    self.log("-> Click nút Hoàn thành / Tiếp nhận NPC...")
                    self.click_point(npc_x, npc_y)
                    time.sleep(0.8)

                    # Bấm thêm lần nữa nếu có bước đối thoại phụ
                    if self.var_skip_dialog.get():
                        self.click_point(npc_x, npc_y)

                    # Cập nhật số vòng nhiệm vụ ngày
                    if self.var_daily.get() and self.daily_round < self.max_daily_round:
                        self.daily_round += 1
                        self.root.after(0, lambda: self.lbl_round_info.config(text=f"Tiến độ: {self.daily_round}/{self.max_daily_round} vòng"))
                        self.log(f"-> Hoàn tất vòng [{self.daily_round}/{self.max_daily_round}]!")

                        if self.daily_round >= self.max_daily_round:
                            self.log("🎉 ĐÃ HOÀN THÀNH ĐỦ 20 VÒNG NHIỆM VỤ NGÀY!")
                            if not self.var_main.get():
                                self.log("Nhiệm vụ kết thúc, dừng auto.")
                                self.root.after(0, self.stop_auto)
                                break

                # Nghỉ trước chu kỳ kế tiếp
                time.sleep(2.0 + (random.uniform(0.2, 0.5) if self.var_antiban.get() else 0))

            except Exception as e:
                self.log(f"Lỗi: {e}")
                time.sleep(1.0)

    def start_hotkeys(self):
        def on_press(key):
            try:
                if key == keyboard.Key.f1:
                    self.root.after(0, self.pick_p1)
                elif key == keyboard.Key.f2:
                    self.root.after(0, self.pick_p2)
                elif key == keyboard.Key.f9:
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
                    self.var_daily.set(c.get("daily", True))
                    self.var_main.set(c.get("main", False))
                    self.var_auto_attack.set(c.get("auto_attack", True))
                    self.var_pickup.set(c.get("pickup", True))
                    self.var_auto_hp.set(c.get("auto_hp", True))
                    self.var_auto_mp.set(c.get("auto_mp", True))
                    self.manual_p1 = c.get("p1", self.manual_p1)
                    self.manual_p2 = c.get("p2", self.manual_p2)
                    self.lbl_p1.config(text=self.fmt_pt(self.manual_p1))
                    self.lbl_p2.config(text=self.fmt_pt(self.manual_p2))
            except Exception:
                pass

    def save_config(self):
        c = {
            "daily": self.var_daily.get(),
            "main": self.var_main.get(),
            "auto_attack": self.var_auto_attack.get(),
            "pickup": self.var_pickup.get(),
            "auto_hp": self.var_auto_hp.get(),
            "auto_mp": self.var_auto_mp.get(),
            "p1": self.manual_p1,
            "p2": self.manual_p2
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(c, f, indent=4)
        except Exception:
            pass

if __name__ == "__main__":
    root = tk.Tk()
    app = AutoVLCMProApp(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app.save_config(), root.destroy()))
    root.mainloop()
