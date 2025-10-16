import tkinter as tk
from tkinter import messagebox, Listbox
from pynput import mouse, keyboard
import threading
import time
import sys

# =====================================================================================
# Ana Uygulama Sınıfı
# =====================================================================================
class MouseSimulatorApp:
    """
    Fare hareketlerini ve tıklamalarını birden çok ekran noktasında
    eşzamanlı olarak simüle eden masaüstü uygulaması.
    """
    def __init__(self, root):
        self.root = root
        self.root.title("Mouse Simultane Simülatör")
        self.root.geometry("400x350")

        # Uygulama başlangıcında, eğer işletim sistemi macOS ise,
        # gerekli olan Erişilebilirlik izinleri hakkında kullanıcıyı bilgilendir.
        if sys.platform == 'darwin':
            self._check_macos_permissions()

        # --- Veri Yönetimi ---
        # Kullanıcının eklediği simülasyon noktalarının (x, y) koordinatlarını tutan liste.
        self.points = []
        # Eklenebilecek maksimum nokta sayısı.
        self.max_points = 10
        # Simülasyon sırasında her bir noktayı temsil eden kırmızı, küçük pencerelerin (sanal imleçler) listesi.
        self.fake_cursors = []

        # --- Durum Yönetimi ---
        # pynput kütüphanesinden gelen fare ve klavye dinleyici nesneleri.
        self.mouse_listener = None
        self.keyboard_listener = None
        # Simülasyonun aktif olup olmadığını belirten bayrak. True ise simülasyon çalışıyor demektir.
        self.simulation_running = False
        # Programın kendisi bir fare eylemi gerçekleştirirken (tıklama gibi),
        # bu eylemin dinleyici tarafından tekrar yakalanıp sonsuz bir döngüye yol açmasını önleyen bayrak.
        self.is_simulating_action = False
        # Simülasyon sırasında ana fare imlecinin son bilinen konumunu saklar.
        # Göreceli hareketi (delta) hesaplamak için kullanılır.
        self.last_master_pos = None

        # --- Kontrolcüler ---
        # Fareyi programatik olarak hareket ettirmek ve tıklama yaptırmak için kullanılan pynput kontrolcüsü.
        self.mouse_controller = mouse.Controller()

        # --- Arayüz Kurulumu ---
        # Tüm arayüz bileşenlerini (butonlar, listeler vb.) oluşturan ve yerleştiren metot.
        self._setup_ui()

    def _check_macos_permissions(self):
        """
        macOS kullanıcılarına, uygulamanın fareyi kontrol edebilmesi için 'Erişilebilirlik'
        izninin manuel olarak verilmesi gerektiğini bildiren bir bilgi kutusu gösterir.
        """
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
        """Tüm Tkinter arayüz bileşenlerini oluşturur ve ana pencereye yerleştirir."""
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

        # Pencere kapatma butonuna basıldığında `on_closing` metodunun çağrılmasını sağlar.
        # Bu, uygulamanın düzgün bir şekilde (dinleyicileri durdurarak) kapanmasını garantiler.
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def add_point_mode(self):
        """Nokta ekleme modunu başlatır. Kullanıcının ekranda bir yere tıklaması beklenir."""
        if self.simulation_running: return
        if len(self.points) >= self.max_points:
            messagebox.showerror("Hata", f"Maksimum nokta sayısına ulaşıldı ({self.max_points}).")
            return

        self.status_bar.config(text="Durum: Nokta eklemek için ekranda bir yere sol tıklayın...")
        # Ana pencereyi gizleyerek kullanıcının ekranın herhangi bir yerine tıklamasına izin ver.
        self.root.withdraw()
        # Geçici bir fare dinleyicisi başlat. Bu dinleyici sadece tek bir tıklama yakalar.
        listener = mouse.Listener(on_click=self.on_add_point_click)
        listener.start()

    def on_add_point_click(self, x, y, button, pressed):
        """`add_point_mode` tarafından başlatılan geçici dinleyicinin geri çağırma (callback) fonksiyonu."""
        if button == mouse.Button.left and pressed:
            if (x, y) not in self.points:
                self.points.append((x, y))
                self.update_points_listbox()
                self.status_bar.config(text=f"Durum: Nokta ({x}, {y}) eklendi.")
            else:
                self.status_bar.config(text=f"Durum: Bu nokta zaten ekli.")

            # Ana pencereyi tekrar göster.
            self.root.deiconify()
            # `False` döndürmek, dinleyicinin kendini durdurmasını sağlar.
            return False

    def update_points_listbox(self):
        """Arayüzdeki nokta listesini `self.points` verisine göre günceller."""
        self.points_listbox.delete(0, tk.END)
        for i, (x, y) in enumerate(self.points):
            self.points_listbox.insert(tk.END, f"{i+1}: (X: {x}, Y: {y})")

    def remove_selected_point(self):
        """Arayüzdeki listeden seçili olan noktayı siler."""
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
        """Arayüzdeki kontrol butonlarını (ekle, sil, başlat) aktif veya pasif hale getirir."""
        for widget in self.control_frame.winfo_children():
            widget.config(state=state)

    def start_simulation_prompt(self):
        """Simülasyonu başlatmak için ilk adımı atar. Kullanıcıdan bir başlangıç tıklaması bekler."""
        if self.simulation_running: return
        if not self.points:
            messagebox.showerror("Hata", "Simülasyon için en az bir nokta eklemelisiniz.")
            return

        self.status_bar.config(text="Durum: Simülasyonu başlatmak için herhangi bir yere sol tıklayın...")
        self.root.withdraw()
        # Ana simülasyonu başlatacak olan tek tıklamalık geçici bir dinleyici başlat.
        listener = mouse.Listener(on_click=self.start_simulation_on_click)
        listener.start()

    def start_simulation_on_click(self, x, y, button, pressed):
        """Simülasyonu başlatan tıklamayı yakalayan geri çağırma (callback) fonksiyonu."""
        if button == mouse.Button.left and pressed:
            # Ana farenin başlangıç pozisyonunu kaydet.
            self.last_master_pos = (x, y)
            self.simulation_running = True

            self.root.deiconify()
            self.toggle_controls('disabled')
            self.status_bar.config(text="Simülasyon çalışıyor... Durdurmak için ESC'ye basın.")

            # Görsel geri bildirim için sanal imleçleri oluştur.
            self._create_fake_cursors()

            # Simülasyon dinleyicilerini (fare ve klavye) arayüzü dondurmayacak ayrı bir thread'de başlat.
            self.simulation_thread = threading.Thread(target=self._simulation_loop, daemon=True)
            self.simulation_thread.start()

            return False # Geçici dinleyiciyi durdur.

    def _create_fake_cursors(self):
        """Her bir simülasyon noktası için ekranda kırmızı bir kare (sanal imleç) oluşturur."""
        for point in self.points:
            cursor_window = tk.Toplevel(self.root)
            # Pencerenin başlık çubuğu, kenarlıkları vb. olmamasını sağlar.
            cursor_window.overrideredirect(True)
            # Pencerenin boyutunu ve konumunu ayarla. float gelen koordinatlar int'e çevrilir.
            cursor_window.geometry(f"10x10+{int(point[0])}+{int(point[1])}")
            cursor_window.configure(bg='red')
            # Pencerenin her zaman diğer pencerelerin üzerinde kalmasını sağlar.
            cursor_window.attributes('-topmost', True)
            self.fake_cursors.append(cursor_window)

    def _simulation_loop(self):
        """
        Ana simülasyon döngüsü. Ayrı bir thread'de çalışır.
        Hem klavyeden 'ESC' tuşunu hem de fare hareket ve tıklamalarını dinler.
        """
        self.keyboard_listener = keyboard.Listener(on_press=self.on_key_press)
        self.keyboard_listener.start()

        with mouse.Listener(on_move=self.on_simulation_move, on_click=self.on_simulation_click) as listener:
            self.mouse_listener = listener
            # Bu satır, `listener.stop()` çağrılana kadar thread'i bloklar.
            listener.join()

        # Fare dinleyicisi durduğunda (genellikle 'ESC' ile), klavye dinleyicisini de durdur.
        if self.keyboard_listener:
            self.keyboard_listener.stop()

        # Simülasyon bittikten sonra arayüzü sıfırlamak için ana thread'e bir görev gönder.
        self.root.after(0, self.reset_ui_after_simulation)

    def on_simulation_move(self, x, y):
        """Simülasyon sırasında gerçekleşen her fare hareketini yakalar."""
        if not self.simulation_running or self.is_simulating_action:
            return

        # Son bilinen pozisyona göre ne kadar hareket edildiğini (delta) hesapla.
        dx = x - self.last_master_pos[0]
        dy = y - self.last_master_pos[1]
        # Son pozisyonu güncelle.
        self.last_master_pos = (x, y)

        # Hem veri listesindeki noktaları hem de ekrandaki sanal imleçleri güncelle.
        new_points = []
        for i, point in enumerate(self.points):
            new_x, new_y = point[0] + dx, point[1] + dy
            new_points.append((new_x, new_y))
            # Sanal imlecin pozisyonunu güncelle. float gelen koordinatlar int'e çevrilir.
            self.fake_cursors[i].geometry(f"+{int(new_x)}+{int(new_y)}")
        self.points = new_points

    def on_simulation_click(self, x, y, button, pressed):
        """Simülasyon sırasında gerçekleşen her fare tıklamasını yakalar."""
        if not self.simulation_running or self.is_simulating_action:
            return

        if button == mouse.Button.left:
            # Kendi simülasyonumuzun yeni bir olay tetiklemesini önlemek için bayrağı ayarla.
            self.is_simulating_action = True
            original_pos = self.mouse_controller.position

            # Her bir hedef noktada tıklama eylemini gerçekleştir.
            # Noktaların pozisyonu `on_simulation_move` tarafından zaten güncellenmiştir.
            for point in self.points:
                self.mouse_controller.position = point
                time.sleep(0.01) # İşletim sisteminin imleç hareketini algılaması için küçük bir bekleme.
                if pressed:
                    self.mouse_controller.press(mouse.Button.left)
                else:
                    self.mouse_controller.release(mouse.Button.left)

            # Ana imleci orijinal konumuna geri getir.
            self.mouse_controller.position = original_pos
            # Bayrağı sıfırla.
            self.is_simulating_action = False

    def on_key_press(self, key):
        """Simülasyon sırasında klavye tuş basımlarını dinler."""
        # Eğer basılan tuş 'Escape' ise, simülasyonu durdur.
        if key == keyboard.Key.esc:
            self.stop_simulation()
            return False # Dinleyiciyi durdur.

    def stop_simulation(self):
        """Simülasyonu güvenli bir şekilde durdurur."""
        if self.simulation_running:
            self.simulation_running = False
            # Fare dinleyicisini durdurur. Bu, `_simulation_loop` içindeki `join()`'i serbest bırakır.
            if self.mouse_listener:
                self.mouse_listener.stop()

    def reset_ui_after_simulation(self):
        """Simülasyon durduktan sonra arayüzü ve durum değişkenlerini başlangıç haline getirir."""
        self.toggle_controls('normal')
        self.status_bar.config(text="Durum: Simülasyon durduruldu.")
        self.last_master_pos = None
        self.is_simulating_action = False
        self.mouse_listener = None
        self.keyboard_listener = None

        # Ekranda oluşturulan tüm sanal imleçleri yok et.
        for cursor in self.fake_cursors:
            cursor.destroy()
        self.fake_cursors = []

    def on_closing(self):
        """Ana pencere kapatıldığında çağrılır. Uygulamanın düzgün kapanmasını sağlar."""
        self.stop_simulation()
        self.root.destroy()

# =====================================================================================
# Uygulama Başlatma Noktası
# =====================================================================================
if __name__ == "__main__":
    # Tkinter ana penceresini oluştur.
    root = tk.Tk()
    # Uygulama sınıfından bir nesne oluştur.
    app = MouseSimulatorApp(root)
    # Tkinter olay döngüsünü başlat. Bu, arayüzün görünür ve etkileşimli kalmasını sağlar.
    root.mainloop()