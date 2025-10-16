import tkinter as tk
from tkinter import messagebox, Listbox
from pynput import mouse, keyboard
import threading
import time
import sys

class MouseSimulatorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Mouse Simultane Simülatör")
        self.root.geometry("400x350")

        # Check for macOS permissions first
        if sys.platform == 'darwin':
            self._check_macos_permissions()

        # Data
        self.points = []
        self.max_points = 10
        self.fake_cursors = []

        # State
        self.mouse_listener = None
        self.keyboard_listener = None
        self.simulation_running = False
        self.is_simulating_action = False
        self.last_master_pos = None

        # Controllers
        self.mouse_controller = mouse.Controller()

        # UI Setup
        self._setup_ui()

    def _check_macos_permissions(self):
        messagebox.showinfo(
            "macOS Erişilebilirlik İzni Gerekli",
            "Bu uygulamanın fareyi kontrol edebilmesi için 'Erişilebilirlik' izni gerekiyor.\n\n"
            "Lütfen şu adımları izleyin:\n"
            "1. Sistem Ayarları > Gizlilik ve Güvenlik'e gidin.\n"
            "2. Soldaki listeden 'Erişilebilirlik'i bulun.\n"
            "3. Bu uygulamayı (veya çalıştırdığınız Terminal/IDE'yi) listede bulun ve yanındaki anahtarı açın.\n\n"
            "İzin verilmezse, simülasyon çalışmayacaktır."
        )

    def _setup_ui(self):
        self.control_frame = tk.Frame(self.root, padx=10, pady=10)
        self.control_frame.pack(fill=tk.X)

        self.add_button = tk.Button(self.control_frame, text="+ Nokta Ekle", command=self.add_point_mode)
        self.add_button.pack(side=tk.LEFT, padx=5)

        self.remove_button = tk.Button(self.control_frame, text="- Seçileni Sil", command=self.remove_selected_point)
        self.remove_button.pack(side=tk.LEFT, padx=5)

        self.start_button = tk.Button(self.control_frame, text="Başlat", command=self.start_simulation_prompt, bg="lightgreen")
        self.start_button.pack(side=tk.RIGHT, padx=5)

        self.list_frame = tk.Frame(self.root, padx=10, pady=5)
        self.list_frame.pack(fill=tk.BOTH, expand=True)

        self.list_label = tk.Label(self.list_frame, text="Kaydedilen Noktalar:")
        self.list_label.pack(anchor="w")

        self.points_listbox = Listbox(self.list_frame)
        self.points_listbox.pack(fill=tk.BOTH, expand=True)

        self.status_bar = tk.Label(self.root, text="Durum: Hazır.", bd=1, relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def add_point_mode(self):
        if self.simulation_running: return
        if len(self.points) >= self.max_points:
            messagebox.showerror("Hata", f"Maksimum nokta sayısına ulaşıldı ({self.max_points}).")
            return

        self.status_bar.config(text="Durum: Nokta eklemek için ekranda bir yere sol tıklayın...")
        self.root.withdraw()
        listener = mouse.Listener(on_click=self.on_add_point_click)
        listener.start()

    def on_add_point_click(self, x, y, button, pressed):
        if button == mouse.Button.left and pressed:
            if (x, y) not in self.points:
                self.points.append((x, y))
                self.update_points_listbox()
                self.status_bar.config(text=f"Durum: Nokta ({x}, {y}) eklendi.")
            else:
                self.status_bar.config(text=f"Durum: Bu nokta zaten ekli.")

            self.root.deiconify()
            return False

    def update_points_listbox(self):
        self.points_listbox.delete(0, tk.END)
        for i, (x, y) in enumerate(self.points):
            self.points_listbox.insert(tk.END, f"{i+1}: (X: {x}, Y: {y})")

    def remove_selected_point(self):
        if self.simulation_running: return
        selected_indices = self.points_listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("Uyarı", "Silmek için listeden bir nokta seçin.")
            return

        for index in reversed(selected_indices):
            del self.points[index]
        self.update_points_listbox()
        self.status_bar.config(text="Durum: Seçili noktalar silindi.")

    def toggle_controls(self, state):
        for widget in self.control_frame.winfo_children():
            widget.config(state=state)

    def start_simulation_prompt(self):
        if self.simulation_running: return
        if not self.points:
            messagebox.showerror("Hata", "Simülasyon için en az bir nokta eklemelisiniz.")
            return

        self.status_bar.config(text="Durum: Simülasyonu başlatmak için herhangi bir yere sol tıklayın...")
        self.root.withdraw()
        listener = mouse.Listener(on_click=self.start_simulation_on_click)
        listener.start()

    def start_simulation_on_click(self, x, y, button, pressed):
        if button == mouse.Button.left and pressed:
            self.last_master_pos = (x, y)
            self.simulation_running = True

            self.root.deiconify()
            self.toggle_controls('disabled')
            self.status_bar.config(text="Simülasyon çalışıyor... Durdurmak için ESC'ye basın.")

            self._create_fake_cursors()

            self.simulation_thread = threading.Thread(target=self._simulation_loop, daemon=True)
            self.simulation_thread.start()

            return False

    def _create_fake_cursors(self):
        for point in self.points:
            cursor_window = tk.Toplevel(self.root)
            cursor_window.overrideredirect(True)
            cursor_window.geometry(f"10x10+{int(point[0])}+{int(point[1])}")
            cursor_window.configure(bg='red')
            cursor_window.attributes('-topmost', True)
            self.fake_cursors.append(cursor_window)

    def _simulation_loop(self):
        self.keyboard_listener = keyboard.Listener(on_press=self.on_key_press)
        self.keyboard_listener.start()

        with mouse.Listener(on_move=self.on_simulation_move, on_click=self.on_simulation_click) as listener:
            self.mouse_listener = listener
            listener.join()

        if self.keyboard_listener:
            self.keyboard_listener.stop()

        self.root.after(0, self.reset_ui_after_simulation)

    def on_simulation_move(self, x, y):
        if not self.simulation_running or self.is_simulating_action:
            return

        dx = x - self.last_master_pos[0]
        dy = y - self.last_master_pos[1]
        self.last_master_pos = (x, y)

        # Update data and visual cursors
        new_points = []
        for i, point in enumerate(self.points):
            new_x, new_y = point[0] + dx, point[1] + dy
            new_points.append((new_x, new_y))
            self.fake_cursors[i].geometry(f"+{int(new_x)}+{int(new_y)}")
        self.points = new_points

    def on_simulation_click(self, x, y, button, pressed):
        if not self.simulation_running or self.is_simulating_action:
            return

        if button == mouse.Button.left:
            self.is_simulating_action = True
            original_pos = self.mouse_controller.position

            for point in self.points:
                self.mouse_controller.position = point
                time.sleep(0.01)
                if pressed:
                    self.mouse_controller.press(mouse.Button.left)
                else:
                    self.mouse_controller.release(mouse.Button.left)

            self.mouse_controller.position = original_pos
            self.is_simulating_action = False

    def on_key_press(self, key):
        if key == keyboard.Key.esc:
            self.stop_simulation()
            return False

    def stop_simulation(self):
        if self.simulation_running:
            self.simulation_running = False
            if self.mouse_listener:
                self.mouse_listener.stop()

    def reset_ui_after_simulation(self):
        self.toggle_controls('normal')
        self.status_bar.config(text="Durum: Simülasyon durduruldu.")
        self.last_master_pos = None
        self.is_simulating_action = False
        self.mouse_listener = None
        self.keyboard_listener = None

        for cursor in self.fake_cursors:
            cursor.destroy()
        self.fake_cursors = []

    def on_closing(self):
        self.stop_simulation()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = MouseSimulatorApp(root)
    root.mainloop()