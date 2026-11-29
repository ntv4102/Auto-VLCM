import sys
import os
import time
import json
import random
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import pyautogui
from pynput import keyboard

# Tắt PyAutoGUI fail-safe tự động crash khi chuột ở góc màn hình (để an toàn hơn)
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

class AutoVLCMApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Nhiệm Vụ - Mộng Kiếm Hiệp / VLCM")
        self.root.geometry("450x520")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)  # Luôn nổi trên cửa sổ game

        # Trạng thái
        self.is_running = False
        self.auto_thread = None

        # Tọa độ mặc định
        self.point1 = {"x": None, "y": None}  # Nút Nhiệm Vụ
        self.point2 = {"x": None, "y": None}  # Nút Trả NV / Đối thoại NPC
        self.point3 = {"x": None, "y": None}  # Nút phụ (tùy chọn)

        self.load_config()
        self.setup_ui()
        self.start_hotkey_listener()
        self.update_mouse_pos_loop()

    def setup_ui(self):
        style = ttk.Style()
        style.theme_use("clam")

        # Khung Tiêu đề & Trạng thái
        header_frame = tk.Frame(self.root, bg="#1e293b", pady=10)
        header_frame.pack(fill="x")

        tk.Label(
            header_frame,
            text="AUTO NHIỆM VỤ VLCM / MỘNG KIẾM HIỆP",
            font=("Segoe UI", 12, "bold"),
            fg="#38bdf8",
            bg="#1e293b"
        ).pack()

        self.lbl_status = tk.Label(
            header_frame,
            text="Trạng thái: ĐANG DỪNG (F9 để Chạy, F10 để Dừng)",
            font=("Segoe UI", 9, "bold"),
            fg="#f87171",
            bg="#1e293b"
        )
        self.lbl_status.pack(pady=4)

        # Khung Tọa độ chuột realtime
        pos_frame = tk.Frame(self.root, bg="#f1f5f9", pady=5)
        pos_frame.pack(fill="x", padx=10, pady=5)

        self.lbl_mouse_pos = tk.Label(
            pos_frame,
            text="Chuột hiện tại: X=0, Y=0",
            font=("Segoe UI", 9),
            bg="#f1f5f9",
            fg="#334155"
        )
        self.lbl_mouse_pos.pack()

        # Khung cài đặt tọa độ
        coords_group = tk.LabelFrame(
            self.root,
            text=" 1. Thiết lập vị trí Click ",
            font=("Segoe UI", 10, "bold"),
            padx=10,
            pady=8
        )
        coords_group.pack(fill="x", padx=10, pady=5)

        # Điểm 1: Nhiệm vụ
        p1_frame = tk.Frame(coords_group)
        p1_frame.pack(fill="x", pady=3)
        tk.Label(p1_frame, text="Điểm 1 (Nhiệm vụ):", width=18, anchor="w", font=("Segoe UI", 9, "bold")).pack(side="left")
        self.lbl_p1 = tk.Label(p1_frame, text=self.format_point(self.point1), width=16, fg="#0284c7")
        self.lbl_p1.pack(side="left")
        btn_set_p1 = ttk.Button(p1_frame, text="Lấy vị trí [F1]", command=self.set_point1_from_mouse)
        btn_set_p1.pack(side="right")

        # Điểm 2: Trả nhiệm vụ / Đối thoại
        p2_frame = tk.Frame(coords_group)
        p2_frame.pack(fill="x", pady=3)
        tk.Label(p2_frame, text="Điểm 2 (Trả NV/NPC):", width=18, anchor="w", font=("Segoe UI", 9, "bold")).pack(side="left")
        self.lbl_p2 = tk.Label(p2_frame, text=self.format_point(self.point2), width=16, fg="#0284c7")
        self.lbl_p2.pack(side="left")
        btn_set_p2 = ttk.Button(p2_frame, text="Lấy vị trí [F2]", command=self.set_point2_from_mouse)
        btn_set_p2.pack(side="right")

        # Điểm 3: Tùy chọn (Nút phụ / Nhận)
        p3_frame = tk.Frame(coords_group)
        p3_frame.pack(fill="x", pady=3)
        tk.Label(p3_frame, text="Điểm 3 (Nút phụ - Tùy chọn):", width=18, anchor="w", font=("Segoe UI", 9)).pack(side="left")
        self.lbl_p3 = tk.Label(p3_frame, text=self.format_point(self.point3), width=16, fg="#64748b")
        self.lbl_p3.pack(side="left")
        btn_set_p3 = ttk.Button(p3_frame, text="Lấy vị trí [F3]", command=self.set_point3_from_mouse)
        btn_set_p3.pack(side="right")

        # Khung cài đặt thời gian
        time_group = tk.LabelFrame(
            self.root,
            text=" 2. Cài đặt thời gian trễ ",
            font=("Segoe UI", 10, "bold"),
            padx=10,
            pady=8
        )
        time_group.pack(fill="x", padx=10, pady=5)

        t1_frame = tk.Frame(time_group)
        t1_frame.pack(fill="x", pady=3)
        tk.Label(t1_frame, text="Chờ giữa Điểm 1 & 2 (giây):", width=25, anchor="w").pack(side="left")
        self.ent_delay_p1_p2 = ttk.Entry(t1_frame, width=8)
        self.ent_delay_p1_p2.insert(0, "2.0")
        self.ent_delay_p1_p2.pack(side="left")

        t2_frame = tk.Frame(time_group)
        t2_frame.pack(fill="x", pady=3)
        tk.Label(t2_frame, text="Chu kỳ lặp lại cả chuỗi (giây):", width=25, anchor="w").pack(side="left")
        self.ent_loop_interval = ttk.Entry(t2_frame, width=8)
        self.ent_loop_interval.insert(0, "4.0")
        self.ent_loop_interval.pack(side="left")

        # Tùy chọn chống ban và nhặt đồ
        opt_frame = tk.Frame(time_group)
        opt_frame.pack(fill="x", pady=3)
        self.var_jitter = tk.BooleanVar(value=True)
        chk_jitter = ttk.Checkbutton(opt_frame, text="Độ lệch ngẫu nhiên (chống phát hiện bot)", variable=self.var_jitter)
        chk_jitter.pack(side="left")

        self.var_pickup = tk.BooleanVar(value=True)
        chk_pickup = ttk.Checkbutton(opt_frame, text="Tự ấn Space (nhặt đồ)", variable=self.var_pickup)
        chk_pickup.pack(side="right")

        # Khung Nút điều khiển
        ctrl_frame = tk.Frame(self.root, pady=10)
        ctrl_frame.pack(fill="x", padx=10)

        self.btn_toggle = tk.Button(
            ctrl_frame,
            text="BẮT ĐẦU AUTO [F9]",
            font=("Segoe UI", 10, "bold"),
            bg="#22c55e",
            fg="white",
            activebackground="#16a34a",
            height=2,
            command=self.toggle_auto
        )
        self.btn_toggle.pack(fill="x", pady=3)

        btn_save = ttk.Button(ctrl_frame, text="Lưu cấu hình", command=self.save_config)
        btn_save.pack(side="left", expand=True, fill="x", padx=2)

        btn_help = ttk.Button(ctrl_frame, text="Hướng dẫn sử dụng", command=self.show_help)
        btn_help.pack(side="right", expand=True, fill="x", padx=2)

    def format_point(self, pt):
        if pt["x"] is not None and pt["y"] is not None:
            return f"({pt['x']}, {pt['y']})"
        return "(Chưa chọn)"

    def update_mouse_pos_loop(self):
        try:
            x, y = pyautogui.position()
            self.lbl_mouse_pos.config(text=f"Chuột hiện tại: X = {x}, Y = {y}")
        except Exception:
            pass
        self.root.after(100, self.update_mouse_pos_loop)

    def set_point1_from_mouse(self):
        x, y = pyautogui.position()
        self.point1 = {"x": x, "y": y}
        self.lbl_p1.config(text=self.format_point(self.point1), fg="#16a34a")
        self.save_config()

    def set_point2_from_mouse(self):
        x, y = pyautogui.position()
        self.point2 = {"x": x, "y": y}
        self.lbl_p2.config(text=self.format_point(self.point2), fg="#16a34a")
        self.save_config()

    def set_point3_from_mouse(self):
        x, y = pyautogui.position()
        self.point3 = {"x": x, "y": y}
        self.lbl_p3.config(text=self.format_point(self.point3), fg="#16a34a")
        self.save_config()

    def toggle_auto(self):
        if not self.is_running:
            self.start_auto()
        else:
            self.stop_auto()

    def start_auto(self):
        if self.point1["x"] is None or self.point2["x"] is None:
            messagebox.showwarning(
                "Chưa cài tọa độ",
                "Vui lòng rê chuột vào game và ấn F1 (lấy điểm Nhiệm vụ) và F2 (lấy điểm Trả NV/Đối thoại) trước khi bắt đầu!"
            )
            return

        self.is_running = True
        self.lbl_status.config(text="Trạng thái: ĐANG CHẠY (Bấm F10 để Dừng)", fg="#22c55e")
        self.btn_toggle.config(text="DỪNG AUTO [F10]", bg="#ef4444", activebackground="#dc2626")

        self.auto_thread = threading.Thread(target=self.run_loop, daemon=True)
        self.auto_thread.start()

    def stop_auto(self):
        self.is_running = False
        self.lbl_status.config(text="Trạng thái: ĐÃ DỪNG (Bấm F9 để Chạy)", fg="#f87171")
        self.btn_toggle.config(text="BẮT ĐẦU AUTO [F9]", bg="#22c55e", activebackground="#16a34a")

    def click_point(self, pt):
        if pt["x"] is None or pt["y"] is None or not self.is_running:
            return

        x = pt["x"]
        y = pt["y"]

        if self.var_jitter.get():
            x += random.randint(-2, 2)
            y += random.randint(-2, 2)

        pyautogui.moveTo(x, y, duration=random.uniform(0.1, 0.25))
        pyautogui.click()

    def run_loop(self):
        try:
            delay_p1_p2 = float(self.ent_delay_p1_p2.get())
        except ValueError:
            delay_p1_p2 = 2.0

        try:
            loop_interval = float(self.ent_loop_interval.get())
        except ValueError:
            loop_interval = 4.0

        step_counter = 0

        while self.is_running:
            # 1. Click Điểm 1 (Nhiệm vụ để tự chạy đến mục tiêu)
            self.click_point(self.point1)

            # Chờ để nhân vật bắt đầu chạy hoặc mở dialog
            time.sleep(delay_p1_p2 + (random.uniform(0.1, 0.4) if self.var_jitter.get() else 0))
            if not self.is_running:
                break

            # 2. Click Điểm 2 (Trả nhiệm vụ / Đối thoại NPC / Tiếp tục)
            self.click_point(self.point2)

            # 3. Click Điểm 3 (nếu có thiết lập)
            if self.point3["x"] is not None:
                time.sleep(0.8)
                self.click_point(self.point3)

            # 4. Tùy chọn nhặt đồ (Space)
            if self.var_pickup.get():
                pyautogui.press("space")

            # Chờ trước khi lặp lại
            time.sleep(loop_interval + (random.uniform(0.2, 0.8) if self.var_jitter.get() else 0))
            step_counter += 1

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.point1 = data.get("point1", self.point1)
                    self.point2 = data.get("point2", self.point2)
                    self.point3 = data.get("point3", self.point3)
            except Exception:
                pass

    def save_config(self):
        data = {
            "point1": self.point1,
            "point2": self.point2,
            "point3": self.point3
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception:
            pass

    def show_help(self):
        msg = (
            "HƯỚNG DẪN SỬ DỤNG AUTO NHIỆM VỤ:\n\n"
            "1. Mở game Mộng Kiếm Hiệp lên.\n"
            "2. Rê chuột vào vị trí chữ NHIỆM VỤ (khung bên phải) -> Bấm phím F1.\n"
            "3. Rê chuột vào vị trí nút HOÀN THÀNH / TRẢ NV (khi nói chuyện NPC) -> Bấm phím F2.\n"
            "4. (Tùy chọn) Bấm F3 nếu có nút bấm phụ cần click thêm.\n"
            "5. Bấm F9 để BẮT ĐẦU chạy Auto.\n"
            "6. Bấm F10 để DỪNG Auto bất kỳ lúc nào.\n\n"
            "Cơ chế: Auto sẽ luân phiên click vào nhiệm vụ để nhân vật tự tìm đường, sau đó tự click trả nhiệm vụ khi tới nơi."
        )
        messagebox.showinfo("Hướng dẫn", msg)

    def start_hotkey_listener(self):
        def on_press(key):
            try:
                if key == keyboard.Key.f1:
                    self.root.after(0, self.set_point1_from_mouse)
                elif key == keyboard.Key.f2:
                    self.root.after(0, self.set_point2_from_mouse)
                elif key == keyboard.Key.f3:
                    self.root.after(0, self.set_point3_from_mouse)
                elif key == keyboard.Key.f9:
                    self.root.after(0, self.start_auto)
                elif key == keyboard.Key.f10:
                    self.root.after(0, self.stop_auto)
            except Exception:
                pass

        listener = keyboard.Listener(on_press=on_press)
        listener.daemon = True
        listener.start()

if __name__ == "__main__":
    root = tk.Tk()
    app = AutoVLCMApp(root)
    root.mainloop()
