import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_NAME = "DroidBench Lite"
AVD_DEFAULT = "DroidBench_API_28"
SYSTEM_IMAGE = "system-images;android-28;default;x86_64"


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    folder = Path(base) / "DroidBenchLite"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def read_settings() -> dict:
    path = app_data_dir() / "settings.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data: dict) -> None:
    (app_data_dir() / "settings.json").write_text(
        json.dumps(data, indent=2), encoding="utf-8"
    )


def candidate_sdk_roots() -> list[Path]:
    roots = []
    for key in ("ANDROID_SDK_ROOT", "ANDROID_HOME"):
        value = os.environ.get(key)
        if value:
            roots.append(Path(value))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.append(Path(local) / "Android" / "Sdk")
    roots.extend([Path("C:/Android/Sdk"), Path.home() / "Android" / "Sdk"])
    settings = read_settings()
    if settings.get("sdk_path"):
        roots.insert(0, Path(settings["sdk_path"]))
    result = []
    seen = set()
    for root in roots:
        key = str(root).lower()
        if key not in seen:
            seen.add(key)
            result.append(root)
    return result


class DroidBenchApp:
    BG = "#F3F6FA"
    NAVY = "#152A43"
    TEAL = "#16A6A0"
    TEXT = "#263648"
    MUTED = "#68788B"
    WHITE = "#FFFFFF"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("1020x700")
        self.root.minsize(900, 620)
        self.root.configure(bg=self.BG)
        self.events: queue.Queue = queue.Queue()
        self.sdk_path: Path | None = None
        self.emulator_process = None
        self.busy = False

        self._configure_style()
        self._build_ui()
        self._detect_sdk()
        self.refresh_avds()
        self._poll_events()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=self.BG)
        style.configure("Card.TFrame", background=self.WHITE)
        style.configure("TLabel", background=self.BG, foreground=self.TEXT, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=self.WHITE, foreground=self.TEXT, font=("Segoe UI", 10))
        style.configure("Muted.Card.TLabel", background=self.WHITE, foreground=self.MUTED, font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=self.BG, foreground=self.NAVY, font=("Segoe UI Semibold", 22))
        style.configure("CardTitle.TLabel", background=self.WHITE, foreground=self.NAVY, font=("Segoe UI Semibold", 12))
        style.configure("Primary.TButton", font=("Segoe UI Semibold", 10), padding=(14, 9), background=self.TEAL, foreground="white")
        style.map("Primary.TButton", background=[("active", "#128D88"), ("disabled", "#A8C9C7")], foreground=[("disabled", "#F4F8F8")])
        style.configure("Secondary.TButton", font=("Segoe UI", 10), padding=(12, 8), background="#E8EEF5", foreground=self.NAVY)
        style.map("Secondary.TButton", background=[("active", "#DCE6F0")])
        style.configure("TCombobox", padding=7)
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 9))

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=22)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 16))
        mark = tk.Label(header, text="DB", bg=self.NAVY, fg="white", font=("Segoe UI Semibold", 16), width=4, height=2)
        mark.pack(side="left", padx=(0, 12))
        textbox = ttk.Frame(header)
        textbox.pack(side="left", fill="x", expand=True)
        ttk.Label(textbox, text=APP_NAME, style="Title.TLabel").pack(anchor="w")
        ttk.Label(textbox, text="Uji APK Android langsung di PC • Tanpa menyambungkan HP").pack(anchor="w", pady=(1, 0))
        self.status_label = tk.Label(header, text="● BELUM SIAP", bg="#FFF2D9", fg="#865B16", font=("Segoe UI Semibold", 9), padx=12, pady=8)
        self.status_label.pack(side="right", anchor="n")

        top = ttk.Frame(outer)
        top.pack(fill="x", pady=(0, 14))
        self._card_sdk(top)
        self._card_device(top)

        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)
        self._card_actions(body)
        self._card_log(body)

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(12, 0))
        ttk.Label(footer, text="Profil hemat: Android 9 • RAM virtual 1.5 GB • 2 core • satu emulator", foreground=self.MUTED).pack(side="left")
        ttk.Label(footer, text="Mesin Android resmi", foreground=self.MUTED).pack(side="right")

    def _card(self, parent, title, subtitle=None):
        frame = tk.Frame(parent, bg=self.WHITE, highlightbackground="#E2E9F0", highlightthickness=1, bd=0)
        tk.Label(frame, text=title, bg=self.WHITE, fg=self.NAVY, font=("Segoe UI Semibold", 11)).pack(anchor="w", padx=16, pady=(14, 2))
        if subtitle:
            tk.Label(frame, text=subtitle, bg=self.WHITE, fg=self.MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(0, 10))
        return frame

    def _card_sdk(self, parent):
        card = self._card(parent, "1. Android SDK", "Diperlukan untuk menjalankan sistem Android virtual.")
        card.pack(side="left", fill="both", expand=True, padx=(0, 7))
        row = tk.Frame(card, bg=self.WHITE)
        row.pack(fill="x", padx=16, pady=(0, 14))
        self.sdk_var = tk.StringVar(value="SDK belum ditemukan")
        tk.Label(row, textvariable=self.sdk_var, bg=self.WHITE, fg=self.TEXT, font=("Segoe UI", 9), anchor="w").pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Pilih folder", style="Secondary.TButton", command=self.choose_sdk).pack(side="right")

    def _card_device(self, parent):
        card = self._card(parent, "2. Perangkat virtual", "Buat satu perangkat Android ringan untuk pengujian APK.")
        card.pack(side="left", fill="both", expand=True, padx=(7, 0))
        row = tk.Frame(card, bg=self.WHITE)
        row.pack(fill="x", padx=16, pady=(0, 14))
        self.avd_var = tk.StringVar(value=AVD_DEFAULT)
        self.avd_combo = ttk.Combobox(row, textvariable=self.avd_var, state="readonly", width=27)
        self.avd_combo.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Muat ulang", style="Secondary.TButton", command=self.refresh_avds).pack(side="right", padx=(8, 0))

    def _card_actions(self, parent):
        card = self._card(parent, "Kontrol emulator", "Siapkan Android, nyalakan perangkat virtual, lalu masukkan APK.")
        card.pack(side="left", fill="y", padx=(0, 7))
        actions = tk.Frame(card, bg=self.WHITE)
        actions.pack(fill="x", padx=14, pady=(2, 14))
        self.setup_btn = ttk.Button(actions, text="⬇  Siapkan emulator Android 9", style="Primary.TButton", command=self.setup_emulator)
        self.setup_btn.pack(fill="x", pady=4)
        self.start_btn = ttk.Button(actions, text="▶  Jalankan emulator", style="Primary.TButton", command=self.start_emulator)
        self.start_btn.pack(fill="x", pady=4)
        self.stop_btn = ttk.Button(actions, text="■  Matikan emulator", style="Secondary.TButton", command=self.stop_emulator)
        self.stop_btn.pack(fill="x", pady=4)
        ttk.Separator(actions).pack(fill="x", pady=10)
        ttk.Button(actions, text="Pilih & pasang APK", style="Secondary.TButton", command=self.install_apk).pack(fill="x", pady=4)
        ttk.Button(actions, text="Simpan screenshot", style="Secondary.TButton", command=self.take_screenshot).pack(fill="x", pady=4)
        ttk.Button(actions, text="Ekspor log Android", style="Secondary.TButton", command=self.export_log).pack(fill="x", pady=4)
        ttk.Separator(actions).pack(fill="x", pady=10)
        ttk.Button(actions, text="Bantuan / cek akselerasi", style="Secondary.TButton", command=self.check_acceleration).pack(fill="x", pady=4)
        tk.Label(actions, text="Catatan: APK berjalan di Android virtual, bukan di jendela simulasi palsu.", bg=self.WHITE, fg=self.MUTED, justify="left", wraplength=220, font=("Segoe UI", 8)).pack(anchor="w", pady=(10, 0))

    def _card_log(self, parent):
        card = self._card(parent, "Aktivitas", "Pesan proses dan hasil perintah ditampilkan di sini.")
        card.pack(side="left", fill="both", expand=True, padx=(7, 0))
        holder = tk.Frame(card, bg=self.WHITE)
        holder.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.log_text = tk.Text(holder, height=22, wrap="word", bg="#F7F9FC", fg="#33465B", relief="flat", font=("Consolas", 9), padx=10, pady=10, state="disabled")
        scroll = ttk.Scrollbar(holder, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.log("DroidBench Lite siap. Pilih lokasi Android SDK untuk memulai.")
        self.log("Proyek ini membuat aplikasi Windows .EXE melalui GitHub Actions, bukan APK.")

    def log(self, message: str):
        self.log_text.configure(state="normal")
        stamp = time.strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{stamp}] {message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_status(self, good: bool, text: str):
        self.status_label.configure(text=("● " if good else "● ") + text,
                                    bg="#DDF4ED" if good else "#FFF2D9",
                                    fg="#176B53" if good else "#865B16")

    def _detect_sdk(self):
        for root in candidate_sdk_roots():
            if (root / "emulator" / "emulator.exe").exists() or (root / "cmdline-tools").exists():
                self.sdk_path = root
                break
        if self.sdk_path:
            self.sdk_var.set(str(self.sdk_path))
            self._set_status(True, "SDK TERDETEKSI")
            self.log(f"Android SDK ditemukan: {self.sdk_path}")
        else:
            self.sdk_var.set("SDK belum ditemukan — klik Pilih folder")
            self._set_status(False, "SDK BELUM SIAP")

    def choose_sdk(self):
        chosen = filedialog.askdirectory(title="Pilih folder Android SDK")
        if not chosen:
            return
        path = Path(chosen)
        if not ((path / "emulator").exists() or (path / "cmdline-tools").exists() or (path / "platform-tools").exists()):
            messagebox.showerror("Folder tidak cocok", "Folder ini tidak terlihat seperti folder Android SDK. Pilih folder SDK utama yang berisi emulator, platform-tools, atau cmdline-tools.")
            return
        self.sdk_path = path
        save_settings({"sdk_path": str(path)})
        self.sdk_var.set(str(path))
        self._set_status(True, "SDK TERPILIH")
        self.log(f"Lokasi SDK disimpan: {path}")
        self.refresh_avds()

    def _tool(self, relative: str, exe: str):
        if not self.sdk_path:
            return None
        direct = self.sdk_path / relative / exe
        if direct.exists():
            return direct
        if relative == "cmdline-tools":
            for candidate in sorted((self.sdk_path / "cmdline-tools").glob("*/" + exe), reverse=True):
                if candidate.exists():
                    return candidate
        return None

    def _sdkmanager(self):
        return self._tool("cmdline-tools/latest/bin", "sdkmanager.bat") or self._tool("cmdline-tools/latest/bin", "sdkmanager") or self._tool("cmdline-tools", "sdkmanager.bat")

    def _avdmanager(self):
        return self._tool("cmdline-tools/latest/bin", "avdmanager.bat") or self._tool("cmdline-tools", "avdmanager.bat")

    def _emulator(self):
        return self._tool("emulator", "emulator.exe") or self._tool("emulator", "emulator")

    def _adb(self):
        return self._tool("platform-tools", "adb.exe") or self._tool("platform-tools", "adb")

    def _run_worker(self, label, target):
        if self.busy:
            messagebox.showinfo(APP_NAME, "Masih ada proses yang berjalan. Tunggu proses tersebut selesai.")
            return
        self.busy = True
        for button in (self.setup_btn, self.start_btn):
            button.configure(state="disabled")
        self.log(label)
        threading.Thread(target=self._worker_wrapper, args=(target,), daemon=True).start()

    def _worker_wrapper(self, target):
        try:
            target()
        except Exception as exc:
            self.events.put(("log", f"Gagal: {exc}"))
            self.events.put(("status", False, "PERLU DICEK"))
        finally:
            self.events.put(("busy", False))

    def _poll_events(self):
        try:
            while True:
                item = self.events.get_nowait()
                kind = item[0]
                if kind == "log":
                    self.log(item[1])
                elif kind == "status":
                    self._set_status(item[1], item[2])
                elif kind == "busy":
                    self.busy = item[1]
                    state = "normal" if not self.busy else "disabled"
                    self.setup_btn.configure(state=state)
                    self.start_btn.configure(state=state)
                elif kind == "avds":
                    names = item[1]
                    self.avd_combo["values"] = names
                    if names and self.avd_var.get() not in names:
                        self.avd_var.set(names[0])
                elif kind == "refresh":
                    self.refresh_avds()
        except queue.Empty:
            pass
        self.root.after(150, self._poll_events)

    def _execute(self, command, input_text=None, timeout=None):
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        command_args = [str(x) for x in command]
        # sdkmanager/avdmanager are Windows batch files; invoke them through cmd.exe.
        if os.name == "nt" and Path(command_args[0]).suffix.lower() == ".bat":
            result = subprocess.run(subprocess.list2cmdline(command_args), shell=True,
                                    input=input_text, text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, timeout=timeout,
                                    creationflags=creationflags)
        else:
            result = subprocess.run(command_args, input=input_text, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=timeout, creationflags=creationflags)
        output = result.stdout or ""
        for line in output.splitlines()[-100:]:
            self.events.put(("log", line))
        if result.returncode != 0:
            raise RuntimeError(f"Perintah gagal (kode {result.returncode}). Periksa log di atas.")
        return output

    def setup_emulator(self):
        if not self.sdk_path:
            messagebox.showwarning("SDK belum dipilih", "Pilih folder Android SDK terlebih dahulu. Unduh Android SDK Command-line Tools dari situs resmi Android, atau pasang melalui Android Studio.")
            return
        sdkmanager = self._sdkmanager()
        if not sdkmanager:
            messagebox.showerror("SDK Manager tidak ditemukan", "Folder SDK belum berisi cmdline-tools/latest/bin/sdkmanager.bat. Pasang Android SDK Command-line Tools (latest), lalu pilih ulang folder SDK.")
            return
        if not messagebox.askyesno("Siapkan emulator Android 9", "Aksi ini mengunduh Android Emulator dan image Android 9 x86_64. Ukurannya cukup besar dan membutuhkan ruang disk. Lanjutkan?"):
            return
        self._run_worker("Menyiapkan Android Emulator dan image Android 9...", self._setup_worker)

    def _setup_worker(self):
        sdkmanager = self._sdkmanager()
        avdmanager = self._avdmanager()
        if not avdmanager:
            raise RuntimeError("avdmanager.bat tidak ditemukan. Pastikan Android SDK Command-line Tools terpasang.")
        self.events.put(("log", "Menerima lisensi SDK (bila diminta)..."))
        self._execute([sdkmanager, "--sdk_root=" + str(self.sdk_path), "--licenses"], input_text=("y\n" * 80), timeout=900)
        self.events.put(("log", "Mengunduh emulator, ADB, dan image Android 9..."))
        self._execute([sdkmanager, "--sdk_root=" + str(self.sdk_path), "--install", "platform-tools", "emulator", SYSTEM_IMAGE], timeout=2400)
        names = self._get_avd_names()
        if AVD_DEFAULT not in names:
            self.events.put(("log", "Membuat perangkat virtual DroidBench_API_28..."))
            self._execute([avdmanager, "create", "avd", "-n", AVD_DEFAULT, "-k", SYSTEM_IMAGE, "-d", "pixel_2", "--force"], input_text="no\n", timeout=300)
        self._tune_avd(AVD_DEFAULT)
        self.events.put(("log", "Selesai. Profil virtual: RAM 1536 MB, 2 core, layar 720×1280."))
        self.events.put(("status", True, "EMULATOR SIAP"))
        self.events.put(("refresh",))

    def _avd_dir(self, name):
        home = Path(os.environ.get("ANDROID_AVD_HOME", Path.home() / ".android" / "avd"))
        return home / f"{name}.avd"

    def _tune_avd(self, name):
        config = self._avd_dir(name) / "config.ini"
        if not config.exists():
            self.events.put(("log", "Peringatan: config AVD tidak ditemukan; pengaturan bawaan dipakai."))
            return
        values = {
            "hw.ramSize": "1536",
            "hw.cpu.ncore": "2",
            "hw.lcd.width": "720",
            "hw.lcd.height": "1280",
            "hw.lcd.density": "320",
            "vm.heapSize": "256",
            "showDeviceFrame": "no",
            "hw.keyboard": "yes",
            "disk.dataPartition.size": "2G",
        }
        lines = config.read_text(encoding="utf-8", errors="ignore").splitlines()
        keys = set(values)
        lines = [line for line in lines if not any(line.startswith(key + "=") for key in keys)]
        lines.extend(f"{key}={value}" for key, value in values.items())
        config.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _get_avd_names(self):
        emulator = self._emulator()
        if not emulator:
            return []
        output = self._execute([emulator, "-list-avds"], timeout=30)
        return [line.strip() for line in output.splitlines() if line.strip()]

    def refresh_avds(self):
        if not self.sdk_path:
            self.avd_combo["values"] = []
            return
        def work():
            try:
                names = self._get_avd_names()
                self.events.put(("avds", names))
                self.events.put(("log", f"Ditemukan {len(names)} perangkat virtual."))
            except Exception as exc:
                self.events.put(("log", f"Belum bisa membaca daftar AVD: {exc}"))
        threading.Thread(target=work, daemon=True).start()

    def start_emulator(self):
        if not self.sdk_path or not self._emulator():
            messagebox.showwarning("Emulator belum siap", "Pilih SDK dan tekan Siapkan emulator Android 9 terlebih dahulu.")
            return
        avd = self.avd_var.get().strip()
        if not avd:
            messagebox.showwarning("Belum ada perangkat", "Buat perangkat virtual terlebih dahulu.")
            return
        self._run_worker("Menyalakan perangkat virtual...", lambda: self._start_worker(avd))

    def _start_worker(self, avd):
        names = self._get_avd_names()
        if avd not in names:
            raise RuntimeError("Nama AVD tidak ditemukan. Tekan Muat ulang atau siapkan emulator terlebih dahulu.")
        emulator = self._emulator()
        cmd = [emulator, "-avd", avd, "-memory", "1536", "-cores", "2", "-no-snapshot", "-no-boot-anim", "-gpu", "auto"]
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        self.emulator_process = subprocess.Popen([str(x) for x in cmd], stdout=subprocess.DEVNULL,
                                                 stderr=subprocess.DEVNULL, creationflags=creationflags)
        self.events.put(("log", "Emulator dibuka. Menunggu Android selesai boot..."))
        adb = self._adb()
        if not adb:
            raise RuntimeError("ADB tidak ditemukan. Pastikan platform-tools terpasang.")
        deadline = time.time() + 240
        booted = False
        while time.time() < deadline:
            try:
                state = subprocess.run([str(adb), "-e", "get-state"], capture_output=True, text=True,
                                       timeout=5, creationflags=creationflags)
                if state.returncode == 0 and "device" in state.stdout:
                    boot = subprocess.run([str(adb), "-e", "shell", "getprop", "sys.boot_completed"], capture_output=True,
                                          text=True, timeout=5, creationflags=creationflags)
                    if boot.returncode == 0 and boot.stdout.strip() == "1":
                        booted = True
                        break
            except Exception:
                pass
            time.sleep(3)
        if not booted:
            self.events.put(("log", "Boot belum terkonfirmasi dalam 4 menit. Periksa akselerasi virtualisasi dan log emulator."))
            self.events.put(("status", False, "BOOT BELUM SELESAI"))
        else:
            self.events.put(("log", "Android virtual siap. Kamu bisa memasang APK sekarang."))
            self.events.put(("status", True, "ANDROID BERJALAN"))

    def stop_emulator(self):
        adb = self._adb()
        if not adb:
            messagebox.showwarning(APP_NAME, "ADB belum ditemukan.")
            return
        def work():
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            result = subprocess.run([str(adb), "-e", "emu", "kill"], capture_output=True, text=True,
                                    timeout=20, creationflags=creationflags)
            if result.returncode == 0:
                self.events.put(("log", "Perintah matikan emulator dikirim."))
                self.events.put(("status", False, "EMULATOR MATI"))
            else:
                self.events.put(("log", "Emulator tidak sedang berjalan atau gagal dimatikan."))
        self._run_worker("Mematikan Android virtual...", work)

    def _connected(self):
        adb = self._adb()
        if not adb:
            raise RuntimeError("ADB tidak ditemukan. Siapkan Android SDK terlebih dahulu.")
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        result = subprocess.run([str(adb), "-e", "get-state"], capture_output=True, text=True,
                               timeout=10, creationflags=creationflags)
        if result.returncode != 0 or "device" not in result.stdout:
            raise RuntimeError("Android virtual belum berjalan. Tekan Jalankan emulator dan tunggu sampai boot selesai.")
        return adb

    def install_apk(self):
        apk = filedialog.askopenfilename(title="Pilih APK Android", filetypes=[("Android APK", "*.apk"), ("Semua file", "*.*")])
        if not apk:
            return
        apk_path = Path(apk)
        if apk_path.suffix.lower() != ".apk":
            messagebox.showerror("File tidak cocok", "Pilih file dengan ekstensi .apk")
            return
        self._run_worker(f"Memasang {apk_path.name}...", lambda: self._install_worker(apk_path))

    def _install_worker(self, apk_path):
        adb = self._connected()
        self._execute([adb, "-e", "install", "-r", str(apk_path)], timeout=600)
        self.events.put(("log", f"APK berhasil dipasang: {apk_path.name}"))

    def take_screenshot(self):
        try:
            adb = self._connected()
        except Exception as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            return
        target = filedialog.asksaveasfilename(title="Simpan screenshot", defaultextension=".png", filetypes=[("PNG image", "*.png")], initialfile="droidbench-screenshot.png")
        if not target:
            return
        def work():
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            with open(target, "wb") as handle:
                result = subprocess.run([str(adb), "-e", "exec-out", "screencap", "-p"], stdout=handle,
                                        stderr=subprocess.PIPE, timeout=30, creationflags=creationflags)
            if result.returncode != 0:
                raise RuntimeError(result.stderr.decode("utf-8", errors="ignore"))
            self.events.put(("log", f"Screenshot disimpan: {target}"))
        self._run_worker("Mengambil screenshot...", work)

    def export_log(self):
        try:
            adb = self._connected()
        except Exception as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            return
        target = filedialog.asksaveasfilename(title="Ekspor Android logcat", defaultextension=".txt", filetypes=[("Text file", "*.txt")], initialfile="android-logcat.txt")
        if not target:
            return
        def work():
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            result = subprocess.run([str(adb), "-e", "logcat", "-d", "-t", "1500"], capture_output=True,
                                    text=True, timeout=60, creationflags=creationflags)
            if result.returncode != 0:
                raise RuntimeError(result.stderr or "Gagal membaca logcat.")
            Path(target).write_text(result.stdout, encoding="utf-8", errors="replace")
            self.events.put(("log", f"Log Android disimpan: {target}"))
        self._run_worker("Mengambil log Android...", work)

    def check_acceleration(self):
        emulator = self._emulator()
        if not emulator:
            messagebox.showinfo("Akselerasi", "Pilih Android SDK yang berisi folder emulator terlebih dahulu.")
            return
        def work():
            output = self._execute([emulator, "-accel-check"], timeout=30)
            if "usable" in output.lower() or "working" in output.lower():
                self.events.put(("status", True, "AKSELERASI SIAP"))
            else:
                self.events.put(("status", False, "CEK AKSELERASI"))
        self._run_worker("Memeriksa akselerasi hardware Windows...", work)

    def _on_close(self):
        # Do not kill the emulator automatically: users may want it to keep running.
        self.root.destroy()


def main():
    root = tk.Tk()
    DroidBenchApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
