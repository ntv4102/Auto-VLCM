import os
import sys
import time
import random
import threading
import json
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import numpy as np
import cv2
import mss
import pyautogui
from pynput import keyboard
from PIL import Image, ImageTk

# Thiết lập PyAutoGUI
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
NPC_DIR = os.path.join(TEMPLATES_DIR, "npc")
QUEST_MAIN_DIR = os.path.join(TEMPLATES_DIR, "quest_main")
QUEST_DAILY_DIR = os.path.join(TEMPLATES_DIR, "quest_daily")
TABS_DIR = os.path.join(TEMPLATES_DIR, "tabs")
CONFIG_FILE = os.path.join(BASE_DIR, "settings.json")

for d in [NPC_DIR, QUEST_MAIN_DIR, QUEST_DAILY_DIR, TABS_DIR]:
    os.makedirs(d, exist_ok=True)


class SnippingWidget:
    """Công cụ kéo chuột khoanh vùng để chụp mẫu ảnh nhận diện tức thì"""
    def __init__(self, parent, target_folder, prefix, callback):
        self.parent = parent
        self.target_folder = target_folder
        self.prefix = prefix
        self.callback = callback

        with mss.mss() as sct:
            monitor = sct.monitors[0]
            sct_img = sct.grab(monitor)
            self.full_img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")

        self.top = tk.Toplevel(parent)
        self.top.attributes("-fullscreen", True)
        self.top.attributes("-topmost", True)
        self.top.config(cursor="cross")

        self.canvas = tk.Canvas(self.top, cursor="cross")
        self.canvas.pack(fill="both", expand=True)

        self.tk_img = ImageTk.PhotoImage(self.full_img)
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)

        self.guide_text = self.canvas.create_text(
            self.full_img.width // 2, 40,
            text=f"KÉO CHUỘT KHOANH VÙNG CẦN LẤY LÀM MẪU [{prefix.upper()}] (Ấn ESC để hủy)",
            fill="#e11d48", font=("Segoe UI", 16, "bold")
        )

        self.start_x = None
        self.start_y = None
        self.rect = None

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.top.bind("<Escape>", lambda e: self.top.destroy())

    def on_press(self, event):
        self.start_x = event.x
        self.start_y = event.y
        self.rect = self.canvas.create_rectangle(self.start_x, self.start_y, self.start_x, self.start_y, outline="#22c55e", width=2)

    def on_drag(self, event):
        cur_x, cur_y = event.x, event.y
        self.canvas.coords(self.rect, self.start_x, self.start_y, cur_x, cur_y)

    def on_release(self, event):
        end_x, end_y = event.x, event.y
        x1 = min(self.start_x, end_x)
        y1 = min(self.start_y, end_y)
        x2 = max(self.start_x, end_x)
        y2 = max(self.start_y, end_y)

        if (x2 - x1) > 5 and (y2 - y1) > 5:
            cropped = self.full_img.crop((x1, y1, x2, y2))
            filename = f"{self.prefix}_{int(time.time())}.png"
            filepath = os.path.join(self.target_folder, filename)
            cropped.save(filepath)
            self.top.destroy()
            if self.callback:
                self.callback(filepath)
        else:
            self.top.destroy()


class AutoVLCMMasterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Nhiệm Vụ Tuần Hoàn - Mộng Kiếm Hiệp / VLCM")
        self.root.geometry("560x700")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        self.is_running = False
        self.worker_thread = None
        self.sct = mss.mss()

        # Biến đếm vòng tuần hoàn
        self.daily_rounds_done = 0
        self.max_daily_rounds = 20

        self.setup_ui()
        self.load_settings()
        self.start_hotkey_listener()
        self.refresh_sample_counts()

    def setup_ui(self):
        style = ttk.Style()
        style.theme_use("clam")

        # Header
        header = tk.Frame(self.root, bg="#0f172a", pady=10)
        header.pack(fill="x")

        tk.Label(
            header,
            text="HỆ THỐNG AUTO NHIỆM VỤ TUẦN HOÀN (AI VISION)",
            font=("Segoe UI", 12, "bold"),
            fg="#38bdf8",
            bg="#0f172a"
        ).pack()

        self.lbl_status = tk.Label(
            header,
            text="Trạng thái: ĐANG CHỜ (Bấm F9 để Bắt đầu)",
            font=("Segoe UI", 9, "bold"),
            fg="#f87171",
            bg="#0f172a"
        )
        self.lbl_status.pack(pady=2)

        # 1. BẢNG CHECKLIST NHIỆM VỤ
        task_group = tk.LabelFrame(
            self.root,
            text=" 1. Chọn Nhiệm Vụ Cần Chạy ",
            font=("Segoe UI", 10, "bold"),
            padx=10,
            pady=8
        )
        task_group.pack(fill="x", padx=10, pady=5)

        # Checkbox Nhiệm Vụ Ngày (Tuần hoàn)
        f_daily = tk.Frame(task_group)
        f_daily.pack(fill="x", pady=4)
        self.var_daily = tk.BooleanVar(value=True)
        chk_daily = ttk.Checkbutton(
            f_daily,
            text="Nhiệm Vụ Ngày (Tự nhận - làm - trả tuần hoàn 20 vòng)",
            variable=self.var_daily
        )
        chk_daily.pack(side="left")

        self.lbl_daily_counter = tk.Label(
            f_daily,
            text="[Đã xong: 0/20]",
            font=("Segoe UI", 9, "bold"),
            fg="#0284c7"
        )
        self.lbl_daily_counter.pack(side="right")

        # Checkbox Nhiệm Vụ Chính Tuyến
        f_main = tk.Frame(task_group)
        f_main.pack(fill="x", pady=4)
        self.var_main = tk.BooleanVar(value=False)
        chk_main = ttk.Checkbutton(
            f_main,
            text="Nhiệm Vụ Chính Tuyến (Chạy theo cốt truyện level)",
            variable=self.var_main
        )
        chk_main.pack(side="left")

        # 2. HỖ TRỢ CHIẾN ĐẤU & NHẶT ĐỒ
        combat_group = tk.LabelFrame(
            self.root,
            text=" 2. Hỗ Trợ Đánh Quái & Nhặt Đồ ",
            font=("Segoe UI", 10, "bold"),
            padx=10,
            pady=8
        )
        combat_group.pack(fill="x", padx=10, pady=5)

        f_combat = tk.Frame(combat_group)
        f_combat.pack(fill="x", pady=2)
        self.var_auto_attack = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_combat, text="Tự ấn phím [A] để bật tự động đánh quái", variable=self.var_auto_attack).pack(side="left")

        self.var_pickup = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_combat, text="Tự ấn [Space] để nhặt đồ", variable=self.var_pickup).pack(side="right")

        f_antiban = tk.Frame(combat_group)
        f_antiban.pack(fill="x", pady=2)
        self.var_antiban = tk.BooleanVar(value=True)
        ttk.Checkbutton(f_antiban, text="Chống phát hiện Bot (Độ lệch chuột ngẫu nhiên)", variable=self.var_antiban).pack(side="left")

        # 3. THƯ VIỆN NHẬN DIỆN MẪU ẢNH
        vision_group = tk.LabelFrame(
            self.root,
            text=" 3. Quản Lý Mẫu Nhận Diện (Bấm để khoanh vùng nút trong game) ",
            font=("Segoe UI", 10, "bold"),
            padx=10,
            pady=8
        )
        vision_group.pack(fill="x", padx=10, pady=5)

        # Mẫu NPC
        f_s1 = tk.Frame(vision_group)
        f_s1.pack(fill="x", pady=2)
        self.lbl_cnt_npc = tk.Label(f_s1, text="Nút NPC (Hoàn thành / Tiếp nhận): 0 mẫu", anchor="w")
        self.lbl_cnt_npc.pack(side="left", fill="x", expand=True)
        btn_snap_npc = ttk.Button(f_s1, text="📸 Chụp nút NPC [F6]", command=self.snap_npc)
        btn_snap_npc.pack(side="right")

        # Mẫu NV Ngày
        f_s2 = tk.Frame(vision_group)
        f_s2.pack(fill="x", pady=2)
        self.lbl_cnt_daily = tk.Label(f_s2, text="Tab hoặc Chữ [Nhiệm Vụ Ngày]: 0 mẫu", anchor="w")
        self.lbl_cnt_daily.pack(side="left", fill="x", expand=True)
        btn_snap_daily = ttk.Button(f_s2, text="📸 Chụp NV Ngày [F7]", command=self.snap_daily)
        btn_snap_daily.pack(side="right")

        # Mẫu NV Chính
        f_s3 = tk.Frame(vision_group)
        f_s3.pack(fill="x", pady=2)
        self.lbl_cnt_main = tk.Label(f_s3, text="Tab hoặc Chữ [Nhiệm Vụ Chính]: 0 mẫu", anchor="w")
        self.lbl_cnt_main.pack(side="left", fill="x", expand=True)
        btn_snap_main = ttk.Button(f_s3, text="📸 Chụp NV Chính [F8]", command=self.snap_main)
        btn_snap_main.pack(side="right")

        f_manage = tk.Frame(vision_group)
        f_manage.pack(fill="x", pady=4)
        ttk.Button(f_manage, text="📂 Mở thư mục ảnh mẫu", command=self.open_template_dir).pack(side="left", fill="x", expand=True, padx=2)
        ttk.Button(f_manage, text="🔄 Làm mới số lượng", command=self.refresh_sample_counts).pack(side="right", fill="x", expand=True, padx=2)

        # 4. NÚT ĐIỀU KHIỂN CHÍNH
        ctrl_frame = tk.Frame(self.root, pady=6)
        ctrl_frame.pack(fill="x", padx=10)

        self.btn_toggle = tk.Button(
            ctrl_frame,
            text="▶ BẮT ĐẦU AUTO NHIỆM VỤ [F9]",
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
            text=" 4. Tiến Trình Thực Hiện ",
            font=("Segoe UI", 10, "bold"),
            padx=10,
            pady=5
        )
        log_group.pack(fill="both", expand=True, padx=10, pady=5)

        self.txt_log = scrolledtext.ScrolledText(log_group, height=7, font=("Consolas", 8), bg="#0f172a", fg="#e2e8f0")
        self.txt_log.pack(fill="both", expand=True)

        self.log("Hệ thống đã sẵn sàng. Hãy tick chọn loại nhiệm vụ muốn chạy.")

    def log(self, message):
        t_str = time.strftime("%H:%M:%S")
        self.txt_log.insert(tk.END, f"[{t_str}] {message}\n")
        self.txt_log.see(tk.END)

    def refresh_sample_counts(self):
        c_npc = len([f for f in os.listdir(NPC_DIR) if f.lower().endswith(('.png', '.jpg'))])
        c_daily = len([f for f in os.listdir(QUEST_DAILY_DIR) if f.lower().endswith(('.png', '.jpg'))])
        c_main = len([f for f in os.listdir(QUEST_MAIN_DIR) if f.lower().endswith(('.png', '.jpg'))])

        self.lbl_cnt_npc.config(text=f"Nút NPC (Hoàn thành / Tiếp nhận): {c_npc} mẫu")
        self.lbl_cnt_daily.config(text=f"Tab hoặc Chữ [Nhiệm Vụ Ngày]: {c_daily} mẫu")
        self.lbl_cnt_main.config(text=f"Tab hoặc Chữ [Nhiệm Vụ Chính]: {c_main} mẫu")

    def snap_npc(self):
        self.log("Đang mở công cụ chụp nút NPC... Hãy kéo chuột khoanh nút Hoàn thành/Tiếp nhận!")
        SnippingWidget(self.root, NPC_DIR, "npc", self.on_sample_captured)

    def snap_daily(self):
        self.log("Đang mở công cụ chụp Nhiệm Vụ Ngày... Hãy khoanh dòng chữ hoặc tab [Ngày]!")
        SnippingWidget(self.root, QUEST_DAILY_DIR, "daily", self.on_sample_captured)

    def snap_main(self):
        self.log("Đang mở công cụ chụp Nhiệm Vụ Chính... Hãy khoanh dòng chữ hoặc tab [Chính]!")
        SnippingWidget(self.root, QUEST_MAIN_DIR, "main", self.on_sample_captured)

    def on_sample_captured(self, filepath):
        self.refresh_sample_counts()
        self.log(f"-> Đã lưu mẫu ảnh thành công: {os.path.basename(filepath)}")
        messagebox.showinfo("Thành công", f"Đã lưu mẫu ảnh nhận diện:\n{os.path.basename(filepath)}")

    def open_template_dir(self):
        os.startfile(TEMPLATES_DIR)

    def toggle_auto(self):
        if not self.is_running:
            self.start_auto()
        else:
            self.stop_auto()

    def start_auto(self):
        if not self.var_daily.get() and not self.var_main.get():
            messagebox.showwarning("Chưa chọn nhiệm vụ", "Bạn cần tick chọn ít nhất một loại nhiệm vụ (Nhiệm vụ ngày hoặc Chính tuyến)!")
            return

        self.is_running = True
        self.lbl_status.config(text="Trạng thái: ĐANG TỰ ĐỘNG CHẠY NHIỆM VỤ... (Bấm F10 để Dừng)", fg="#22c55e")
        self.btn_toggle.config(text="⏹ DỪNG AUTO [F10]", bg="#ef4444", activebackground="#dc2626")
        self.log(">>> BẮT ĐẦU CHU KỲ AUTO NHIỆM VỤ <<<")

        self.worker_thread = threading.Thread(target=self.run_task_pipeline, daemon=True)
        self.worker_thread.start()

    def stop_auto(self):
        self.is_running = False
        self.lbl_status.config(text="Trạng thái: ĐÃ DỪNG (Bấm F9 để Bắt đầu)", fg="#f87171")
        self.btn_toggle.config(text="▶ BẮT ĐẦU AUTO NHIỆM VỤ [F9]", bg="#16a34a", activebackground="#15803d")
        self.log(">>> ĐÃ DỪNG AUTO <<<")

    def find_template(self, screen_bgr, folder, threshold=0.75):
        if not os.path.exists(folder):
            return None, None

        files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(('.png', '.jpg'))]
        for fpath in files:
            tpl = cv2.imread(fpath, cv2.IMREAD_COLOR)
            if tpl is None:
                continue

            th, tw = tpl.shape[:2]
            sh, sw = screen_bgr.shape[:2]

            if th > sh or tw > sw:
                continue

            res = cv2.matchTemplate(screen_bgr, tpl, cv2.TM_CCOEFF_NORMED)
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)

            if max_val >= threshold:
                cx = max_loc[0] + tw // 2
                cy = max_loc[1] + th // 2
                return (cx, cy), os.path.basename(fpath)

        return None, None

    def run_task_pipeline(self):
        combat_timer = 0

        while self.is_running:
            try:
                # Chụp màn hình
                monitor = self.sct.monitors[0]
                sct_img = self.sct.grab(monitor)
                frame = np.array(sct_img)
                screen_bgr = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

                # BƯỚC 1: ƯU TIÊN SỐ 1 - Kiểm tra nút thoại NPC (Hoàn thành / Tiếp nhận)
                pt_npc, fname_npc = self.find_template(screen_bgr, NPC_DIR, threshold=0.74)
                if pt_npc is not None:
                    cx, cy = pt_npc
                    self.log(f"-> Thấy nút NPC thoại [{fname_npc}] tại ({cx}, {cy}) -> Click trả/nhận quest!")
                    self.click_point(cx, cy)

                    # Tăng biến đếm vòng nếu đang chạy nhiệm vụ ngày
                    if self.var_daily.get():
                        self.daily_rounds_done = min(self.max_daily_rounds, self.daily_rounds_done + 1)
                        self.root.after(0, lambda: self.lbl_daily_counter.config(text=f"[Đã xong: {self.daily_rounds_done}/{self.max_daily_rounds}]"))

                    time.sleep(1.2)
                    continue

                # BƯỚC 2: NẾU TICK NHIỆM VỤ NGÀY VÀ CHƯA HẾT 20 VÒNG
                if self.var_daily.get() and self.daily_rounds_done < self.max_daily_rounds:
                    pt_d, fname_d = self.find_template(screen_bgr, QUEST_DAILY_DIR, threshold=0.72)
                    if pt_d is not None:
                        cx, cy = pt_d
                        self.log(f"-> Thấy Nhiệm Vụ Ngày [{fname_d}] tại ({cx}, {cy}) -> Click tự tìm đường!")
                        self.click_point(cx, cy)

                        # Kích hoạt đánh quái (A) nếu có quái
                        if self.var_auto_attack.get():
                            time.sleep(1.0)
                            pyautogui.press("a")

                        time.sleep(3.5)
                        continue

                # BƯỚC 3: NẾU TICK NHIỆM VỤ CHÍNH TUYẾN
                if self.var_main.get():
                    pt_m, fname_m = self.find_template(screen_bgr, QUEST_MAIN_DIR, threshold=0.72)
                    if pt_m is not None:
                        cx, cy = pt_m
                        self.log(f"-> Thấy Nhiệm Vụ Chính Tuyến [{fname_m}] tại ({cx}, {cy}) -> Click chạy!")
                        self.click_point(cx, cy)

                        if self.var_auto_attack.get():
                            time.sleep(1.0)
                            pyautogui.press("a")

                        time.sleep(3.5)
                        continue

                # BƯỚC 4: HỖ TRỢ CHIẾN ĐẤU & NHẶT ĐỒ TRONG KHI CHỜ
                now = time.time()
                if now - combat_timer >= 2.0:
                    combat_timer = now
                    if self.var_pickup.get():
                        pyautogui.press("space")

                time.sleep(0.5)

            except Exception as e:
                self.log(f"Lỗi: {e}")
                time.sleep(1.0)

    def click_point(self, x, y):
        if not self.is_running:
            return

        if self.var_antiban.get():
            x += random.randint(-2, 2)
            y += random.randint(-2, 2)

        pyautogui.moveTo(x, y, duration=random.uniform(0.12, 0.22))
        pyautogui.click()

    def start_hotkey_listener(self):
        def on_press(key):
            try:
                if key == keyboard.Key.f6:
                    self.root.after(0, self.snap_npc)
                elif key == keyboard.Key.f7:
                    self.root.after(0, self.snap_daily)
                elif key == keyboard.Key.f8:
                    self.root.after(0, self.snap_main)
                elif key == keyboard.Key.f9:
                    self.root.after(0, self.start_auto)
                elif key == keyboard.Key.f10:
                    self.root.after(0, self.stop_auto)
            except Exception:
                pass

        listener = keyboard.Listener(on_press=on_press)
        listener.daemon = True
        listener.start()

    def load_settings(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    self.var_daily.set(cfg.get("daily", True))
                    self.var_main.set(cfg.get("main", False))
                    self.var_auto_attack.set(cfg.get("auto_attack", True))
                    self.var_pickup.set(cfg.get("pickup", True))
            except Exception:
                pass

    def save_settings(self):
        cfg = {
            "daily": self.var_daily.get(),
            "main": self.var_main.get(),
            "auto_attack": self.var_auto_attack.get(),
            "pickup": self.var_pickup.get()
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=4)
        except Exception:
            pass


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoVLCMMasterApp(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app.save_settings(), root.destroy()))
    root.mainloop()
