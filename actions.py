"""PC actions for NAssistant Phase 1. Windows-first, graceful elsewhere.

Dry-run mode (JARVIS_DRY_RUN=1 or ActionExecutor(dry_run=True)) never
actually opens apps, changes volume, locks, shuts down, etc.
"""
import ctypes
import os
import platform
import shlex
import shutil
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

IS_WINDOWS = sys.platform.startswith("win")

BLOCKED_NAME_PARTS = [
    ".env", "password", "passwd", "keystore", ".ssh", "credential",
    "secret", "token", "id_rsa", ".pem", ".key",
]


def is_blocked_path(path):
    low = str(path).lower().replace("\\", "/")
    return any(part in low for part in BLOCKED_NAME_PARTS)


class ActionExecutor:
    def __init__(self, config, dry_run=False, base_dir=None):
        self.config = config
        self.dry_run = dry_run or os.environ.get("JARVIS_DRY_RUN") == "1"
        # NAssistant folder (config.json/data/certs live here) for backup.
        self.base_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parent

    # -- helpers ---------------------------------------------------------
    def _dry(self, what):
        return f"[Dry-run] আসলে করা হয়নি: {what}"

    def _not_windows(self, what):
        return f"এই কাজটা ({what}) Windows PC-তে চলবে, এই system-এ চলবে না।"

    # -- apps / websites -------------------------------------------------
    def open_app(self, app_key):
        app = self.config["apps"][app_key]
        label, command = app["label"], app["command"]
        if self.dry_run:
            return self._dry(f"{label} খোলা ({command})")
        if not IS_WINDOWS:
            return self._not_windows(f"{label} খোলা")
        try:
            # Protocol-style commands (whatsapp:, ms-settings:) and paths.
            if command.endswith(":") or os.path.isabs(command):
                os.startfile(command)  # noqa: S606 - user-configured local command
            else:
                exe = shutil.which(command)
                if not exe:
                    # Common install locations, for apps not on PATH (Chrome etc.)
                    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
                    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
                    local = os.environ.get("LOCALAPPDATA", "")
                    candidates = {
                        "chrome": [rf"{pf}\Google\Chrome\Application\chrome.exe",
                                   rf"{pf86}\Google\Chrome\Application\chrome.exe"],
                        "brave": [rf"{pf}\BraveSoftware\Brave-Browser\Application\brave.exe",
                                  rf"{local}\BraveSoftware\Brave-Browser\Application\brave.exe"],
                        "vscode": [rf"{local}\Programs\Microsoft VS Code\Code.exe",
                                   rf"{pf}\Microsoft VS Code\Code.exe"],
                        "obs": [rf"{pf}\obs-studio\bin\64bit\obs64.exe"],
                    }.get(app_key, [])
                    exe = next((c for c in candidates if os.path.exists(c)), command)
                subprocess.Popen([exe], shell=False)
            return f"{label} খুলে দিলাম।"
        except Exception as exc:  # keep NAssistant alive, report in Bangla
            return (
                f"{label} খুলতে পারলাম না ({exc})। config.json-এ "
                f'"{app_key}"-এর command ঠিক করে দাও।'
            )

    def close_app(self, app_key):
        app = self.config["apps"][app_key]
        label, process = app["label"], app.get("process", "")
        if self.dry_run:
            return self._dry(f"{label} বন্ধ করা ({process})")
        if not IS_WINDOWS:
            return self._not_windows(f"{label} বন্ধ করা")
        if not process:
            return f"{label}-এর process নাম config.json-এ দেওয়া নেই।"
        try:
            result = subprocess.run(
                ["taskkill", "/IM", process], capture_output=True, text=True, timeout=15
            )
            if result.returncode == 0:
                return f"{label} বন্ধ করে দিলাম।"
            return f"{label} বন্ধ করা গেল না, হয়তো চালুই ছিল না।"
        except Exception as exc:
            return f"{label} বন্ধ করতে গিয়ে সমস্যা হলো ({exc})।"

    def open_website(self, url, label):
        if self.dry_run:
            return self._dry(f"{label} website খোলা ({url})")
        webbrowser.open(url)
        return f"{label} browser-এ খুলে দিলাম।"

    # -- volume / screenshot / lock / power ------------------------------
    def _media_key(self, vk_code, what):
        if self.dry_run:
            return self._dry(what)
        if not IS_WINDOWS:
            return self._not_windows(what)
        user32 = ctypes.windll.user32
        user32.keybd_event(vk_code, 0, 0, 0)
        user32.keybd_event(vk_code, 0, 2, 0)  # KEYEVENTF_KEYUP
        return f"{what} হয়ে গেছে।"

    def volume_up(self):
        return self._media_key(0xAF, "Volume বাড়ানো")  # VK_VOLUME_UP

    def volume_down(self):
        return self._media_key(0xAE, "Volume কমানো")  # VK_VOLUME_DOWN

    def volume_mute(self):
        return self._media_key(0xAD, "Mute on/off")  # VK_VOLUME_MUTE

    def screenshot(self):
        folder = Path.home() / "Pictures" / "NAssistant"
        filename = "jarvis-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".png"
        target = folder / filename
        if self.dry_run:
            return self._dry(f"Screenshot নেওয়া ({target})")
        if not IS_WINDOWS:
            return self._not_windows("Screenshot নেওয়া")
        folder.mkdir(parents=True, exist_ok=True)
        script = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
            "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen; "
            "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height; "
            "$g=[System.Drawing.Graphics]::FromImage($bmp); "
            "$g.CopyFromScreen($b.X,$b.Y,0,0,$bmp.Size); "
            # Path via env var, never inside the script (injection-safe).
            "$bmp.Save($env:JARVIS_SHOT_PATH); $g.Dispose(); $bmp.Dispose()"
        )
        env = dict(os.environ, JARVIS_SHOT_PATH=str(target))
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                capture_output=True, text=True, timeout=30, env=env,
            )
            if result.returncode == 0 and target.exists():
                return f"Screenshot save হলো: {target}"
            return "Screenshot নেওয়া গেল না। আবার চেষ্টা করে দেখো।"
        except Exception as exc:
            return f"Screenshot নিতে গিয়ে সমস্যা হলো ({exc})।"

    def lock_pc(self):
        if self.dry_run:
            return self._dry("PC lock করা")
        if not IS_WINDOWS:
            return self._not_windows("PC lock করা")
        ctypes.windll.user32.LockWorkStation()
        return "PC lock করে দিলাম।"

    def power(self, kind):
        labels = {"shutdown": "PC shutdown", "restart": "PC restart", "sleep": "PC sleep"}
        label = labels[kind]
        if self.dry_run:
            return self._dry(label)
        if not IS_WINDOWS:
            return self._not_windows(label)
        try:
            if kind == "shutdown":
                subprocess.Popen(["shutdown", "/s", "/t", "10"])
            elif kind == "restart":
                subprocess.Popen(["shutdown", "/r", "/t", "10"])
            else:
                subprocess.Popen(
                    ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]
                )
            return f"{label} শুরু হচ্ছে।"
        except Exception as exc:
            return f"{label} করতে গিয়ে সমস্যা হলো ({exc})।"

    # -- terminal command (allowlist only, checked by core) --------------
    def run_command(self, command):
        folders = [Path(p).expanduser() for p in self.config.get("project_folders", [])]
        cwd = next((str(p) for p in folders if p.is_dir()), None)
        if self.dry_run:
            return self._dry(f"Command চালানো: {command} (folder: {cwd or 'NAssistant folder'})")
        if not IS_WINDOWS:
            return self._not_windows("Terminal command চালানো")
        try:
            # Allowlisted exact string from config, split to argv — no shell.
            argv = shlex.split(command)
            argv[0] = shutil.which(argv[0]) or argv[0]
            subprocess.Popen(argv, shell=False, cwd=cwd)
            where = cwd or "NAssistant folder"
            return f"Command চালু করলাম: {command} ({where})"
        except Exception as exc:
            return f"Command চালানো গেল না ({exc})।"

    # -- file search ------------------------------------------------------
    def search_files(self, query, limit=50):
        query_low = query.lower()
        results = []
        folders = self.config.get("allowed_search_folders", ["~"])
        seen_roots = []
        for raw in folders:
            root = Path(raw).expanduser()
            if not root.is_dir():
                continue
            # Skip a root already covered by an earlier root (e.g. ~ covers ~/Documents).
            if any(root == r or r in root.parents for r in seen_roots):
                continue
            seen_roots.append(root)
            for dirpath, dirnames, filenames in os.walk(root):
                # Never descend into blocked or heavy folders.
                dirnames[:] = [
                    d for d in dirnames
                    if not is_blocked_path(d)
                    and d not in {"node_modules", ".git", "__pycache__", "AppData"}
                ]
                for name in filenames:
                    if query_low in name.lower() and not is_blocked_path(
                        os.path.join(dirpath, name)
                    ):
                        results.append(os.path.join(dirpath, name))
                        if len(results) >= limit:
                            return results
        return results

    # -- system info ------------------------------------------------------
    def _processor_name(self):
        if IS_WINDOWS:
            try:
                import winreg

                key = winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                )
                with key:
                    name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                return " ".join(str(name).split())
            except Exception:
                pass
        return platform.processor() or platform.machine()

    def system_info(self):
        lines = [f"System: {platform.system()} {platform.release()}"]
        processor = self._processor_name()
        if processor:
            lines.append(f"Processor: {processor}")
        lines.append(f"Processor core: {os.cpu_count()}")
        total = free = None
        if IS_WINDOWS:
            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(MemoryStatus)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                total = status.ullTotalPhys
                free = status.ullAvailPhys
        else:
            try:
                info = {}
                for line in Path("/proc/meminfo").read_text().splitlines():
                    key, _, rest = line.partition(":")
                    info[key.strip()] = int(rest.split()[0]) * 1024
                total = info.get("MemTotal")
                free = info.get("MemAvailable")
            except Exception:
                pass
        if total:
            lines.append(f"RAM মোট: {total / (1024 ** 3):.1f} GB")
        if free:
            lines.append(f"RAM ফাঁকা: {free / (1024 ** 3):.1f} GB")
        return "\n".join(lines)

    # -- Phase 4: projects / folders / files -----------------------------
    def _vscode_exe(self):
        exe = shutil.which("code")
        if exe:
            return exe
        local = os.environ.get("LOCALAPPDATA", "")
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        for cand in (rf"{local}\Programs\Microsoft VS Code\Code.exe",
                     rf"{pf}\Microsoft VS Code\Code.exe"):
            if os.path.exists(cand):
                return cand
        return None

    def open_project_vscode(self, path, label):
        if not Path(path).is_dir():
            return (f"{label} project folder পেলাম না: {path}\n"
                    "config.json-এ projects-এ ঠিক folder-এর ঠিকানা বসিয়ে দাও।")
        if self.dry_run:
            return self._dry(f"VS Code-এ {label} project খোলা ({path})")
        if not IS_WINDOWS:
            return self._not_windows(f"{label} project খোলা")
        exe = self._vscode_exe()
        if not exe:
            return "VS Code পেলাম না। VS Code install আছে কিনা দেখো।"
        try:
            subprocess.Popen([exe, str(path)], shell=False)
            return f"VS Code-এ {label} project খুলে দিলাম।"
        except Exception as exc:
            return f"{label} project খুলতে পারলাম না ({exc})।"

    def open_folder(self, path, label):
        if not Path(path).exists():
            return f"{label} পেলাম না: {path}"
        if self.dry_run:
            return self._dry(f"Explorer-এ {label} খোলা ({path})")
        if not IS_WINDOWS:
            return self._not_windows(f"{label} খোলা")
        try:
            subprocess.Popen(["explorer.exe", str(path)], shell=False)
            return f"{label} খুলে দিলাম।"
        except Exception as exc:
            return f"{label} খুলতে পারলাম না ({exc})।"

    def run_project_dev(self, path, label, dev_command="npm run dev"):
        if not Path(path).is_dir():
            return (f"{label} project folder পেলাম না: {path}\n"
                    "config.json-এ projects-এ ঠিক folder-এর ঠিকানা বসিয়ে দাও।")
        if self.dry_run:
            return self._dry(f"{label}-এ {dev_command} চালানো ({path})")
        if not IS_WINDOWS:
            return self._not_windows(f"{label} run করা")
        try:
            # New terminal window; command split to argv, never a shell string.
            argv = shlex.split(dev_command)
            subprocess.Popen(
                ["cmd.exe", "/c", "start", f"NAssistant - {label}",
                 "cmd.exe", "/k"] + argv,
                shell=False, cwd=str(path),
            )
            return (f"{label}-এর dev server নতুন terminal-এ চালু করলাম "
                    f"({dev_command})। বন্ধ করতে ওই terminal-এ Ctrl+C চাপো।")
        except Exception as exc:
            return f"{label} run করতে পারলাম না ({exc})।"

    def open_file(self, path):
        if is_blocked_path(path):
            return "এই file-টা নিরাপত্তার জন্য খুলবো না (গোপন file মনে হচ্ছে)।"
        if not Path(path).is_file():
            return f"File-টা পেলাম না: {path}"
        if self.dry_run:
            return self._dry(f"File খোলা ({path})")
        if not IS_WINDOWS:
            return self._not_windows("File খোলা")
        try:
            os.startfile(str(path))  # noqa: S606 - user-searched local file
            return f"File খুলে দিলাম: {path}"
        except Exception as exc:
            return f"File খুলতে পারলাম না ({exc})।"

    # -- Phase 4: volume set / query --------------------------------------
    def _endpoint_volume(self):
        """IAudioEndpointVolume COM pointer via ctypes, or None.

        Stdlib-only: manual vtable calls. Any failure returns None and
        callers fall back to media keys / an honest 'জানি না'.
        """
        if not IS_WINDOWS:
            return None
        try:
            ole32 = ctypes.windll.ole32
            ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED

            class GUID(ctypes.Structure):
                _fields_ = [("d1", ctypes.c_ulong), ("d2", ctypes.c_ushort),
                            ("d3", ctypes.c_ushort),
                            ("d4", ctypes.c_ubyte * 8)]

            def guid(text):
                parts = text.strip("{}").split("-")
                g = GUID()
                g.d1 = int(parts[0], 16); g.d2 = int(parts[1], 16)
                g.d3 = int(parts[2], 16)
                raw = bytes.fromhex(parts[3] + parts[4])
                for i, b in enumerate(raw):
                    g.d4[i] = b
                return g

            clsid = guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")   # MMDeviceEnumerator
            iid_enum = guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
            iid_vol = guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")  # IAudioEndpointVolume
            enumerator = ctypes.c_void_p()
            hr = ole32.CoCreateInstance(
                ctypes.byref(clsid), None, 0x17,  # CLSCTX_ALL
                ctypes.byref(iid_enum), ctypes.byref(enumerator))
            if hr != 0 or not enumerator:
                return None

            def vcall(ptr, index, restype, *argtypes):
                vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p))[0]
                fn_addr = ctypes.cast(vtable, ctypes.POINTER(ctypes.c_void_p))[index]
                proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
                return proto(fn_addr)

            device = ctypes.c_void_p()
            get_default = vcall(enumerator, 4, ctypes.c_long,
                                ctypes.c_int, ctypes.c_int,
                                ctypes.POINTER(ctypes.c_void_p))
            # eRender=0, eMultimedia=1
            if get_default(enumerator, 0, 1, ctypes.byref(device)) != 0 or not device:
                return None
            volume = ctypes.c_void_p()
            activate = vcall(device, 3, ctypes.c_long,
                             ctypes.POINTER(GUID), ctypes.c_ulong,
                             ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
            if activate(device, ctypes.byref(iid_vol), 0x17, None,
                        ctypes.byref(volume)) != 0 or not volume:
                return None
            return volume, vcall
        except Exception:
            return None

    def volume_set(self, percent):
        percent = max(0, min(100, int(percent)))
        if self.dry_run:
            return self._dry(f"Volume {percent}% করা")
        if not IS_WINDOWS:
            return self._not_windows("Volume বসানো")
        got = self._endpoint_volume()
        if got:
            volume, vcall = got
            try:
                setter = vcall(volume, 7, ctypes.c_long,
                               ctypes.c_float, ctypes.c_void_p)
                if setter(volume, percent / 100.0, None) == 0:
                    return f"Volume {percent}% করে দিলাম।"
            except Exception:
                pass
        # Fallback: media keys step 2% each — down to 0, then up.
        user32 = ctypes.windll.user32
        for vk, times in ((0xAE, 50), (0xAF, percent // 2)):
            for _ in range(times):
                user32.keybd_event(vk, 0, 0, 0)
                user32.keybd_event(vk, 0, 2, 0)
        return f"Volume প্রায় {percent}% করে দিলাম।"

    def volume_query(self):
        if self.dry_run:
            return "[Dry-run] Volume এখন কত জানা যাবে আসল PC-তে।"
        if not IS_WINDOWS:
            return self._not_windows("Volume জানা")
        got = self._endpoint_volume()
        if got:
            volume, vcall = got
            try:
                level = ctypes.c_float()
                getter = vcall(volume, 9, ctypes.c_long,
                               ctypes.POINTER(ctypes.c_float))
                if getter(volume, ctypes.byref(level)) == 0:
                    return f"Volume এখন {round(level.value * 100)}% আছে।"
            except Exception:
                pass
        return "Volume ঠিক কত আছে জানতে পারলাম না। Taskbar-এর speaker icon-এ দেখো।"

    # -- Phase 4: shutdown timer ------------------------------------------
    def shutdown_timer(self, seconds):
        minutes = max(1, round(seconds / 60))
        if self.dry_run:
            return self._dry(f"{minutes} মিনিট পর PC shutdown-এর timer বসানো")
        if not IS_WINDOWS:
            return self._not_windows("Shutdown timer")
        try:
            subprocess.Popen(["shutdown", "/s", "/t", str(int(seconds))])
            return (f"ঠিক আছে, {minutes} মিনিট পর PC off হয়ে যাবে। "
                    "বাতিল করতে বলো: shutdown batil koro")
        except Exception as exc:
            return f"Shutdown timer বসাতে পারলাম না ({exc})।"

    def shutdown_cancel(self):
        if self.dry_run:
            return self._dry("Shutdown timer বাতিল করা")
        if not IS_WINDOWS:
            return self._not_windows("Shutdown বাতিল")
        try:
            result = subprocess.run(["shutdown", "/a"],
                                    capture_output=True, text=True, timeout=15)
            if result.returncode == 0:
                return "Shutdown timer বাতিল করে দিলাম। PC চালু থাকবে।"
            return "বাতিল করার মতো কোনো shutdown timer ছিল না।"
        except Exception as exc:
            return f"Shutdown বাতিল করতে পারলাম না ({exc})।"

    # -- Phase 4: clipboard (text via env var, never shell-injected) ------
    def clipboard_read(self):
        if self.dry_run:
            return "[Dry-run] Clipboard-এর লেখা আসল PC-তে দেখাবো।"
        if not IS_WINDOWS:
            return self._not_windows("Clipboard পড়া")
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                capture_output=True, text=True, timeout=15)
            text = (result.stdout or "").strip()
            if not text:
                return "Clipboard-এ কোনো লেখা নেই।"
            if len(text) > 500:
                text = text[:500] + "… (আরও আছে)"
            return f"Clipboard-এ আছে:\n{text}"
        except Exception as exc:
            return f"Clipboard পড়তে পারলাম না ({exc})।"

    def clipboard_write(self, text):
        if self.dry_run:
            return self._dry("Clipboard-এ লেখা রাখা")
        if not IS_WINDOWS:
            return self._not_windows("Clipboard-এ রাখা")
        env = dict(os.environ, JARVIS_CLIP_TEXT=text)
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Set-Clipboard -Value $env:JARVIS_CLIP_TEXT"],
                capture_output=True, text=True, timeout=15, env=env)
            if result.returncode == 0:
                return "Clipboard-এ রেখে দিলাম। যেখানে খুশি paste করো।"
            return "Clipboard-এ রাখতে পারলাম না।"
        except Exception as exc:
            return f"Clipboard-এ রাখতে পারলাম না ({exc})।"

    # -- Phase 4: PC status ------------------------------------------------
    def _memory_bytes(self):
        total = free = None
        if IS_WINDOWS:
            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(MemoryStatus)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                total, free = status.ullTotalPhys, status.ullAvailPhys
        else:
            try:
                info = {}
                for line in Path("/proc/meminfo").read_text().splitlines():
                    key, _, rest = line.partition(":")
                    info[key.strip()] = int(rest.split()[0]) * 1024
                total, free = info.get("MemTotal"), info.get("MemAvailable")
            except Exception:
                pass
        return total, free

    def _top_processes(self, limit=5):
        if not IS_WINDOWS:
            return []
        script = (
            "Get-Process | Sort-Object WorkingSet64 -Descending | "
            f"Select-Object -First {int(limit)} | ForEach-Object "
            "{ $_.ProcessName + '|' + [math]::Round($_.WorkingSet64/1MB) }"
        )
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                capture_output=True, text=True, timeout=20)
            rows = []
            for line in (result.stdout or "").splitlines():
                name, sep, mb = line.partition("|")
                if sep and name.strip():
                    rows.append((name.strip(), int(float(mb.strip() or 0))))
            return rows
        except Exception:
            return []

    def pc_status(self):
        lines = []
        total, free = self._memory_bytes()
        if total and free:
            used = total - free
            lines.append(
                f"RAM: মোট {total / 1024**3:.1f} GB, ফাঁকা {free / 1024**3:.1f} GB, "
                f"ব্যবহার হচ্ছে {used / 1024**3:.1f} GB।")
        for drive in ("C:\\", "G:\\"):
            try:
                if Path(drive).exists():
                    usage = shutil.disk_usage(drive)
                    lines.append(
                        f"{drive[0]} drive: ফাঁকা {usage.free / 1024**3:.1f} GB "
                        f"(মোট {usage.total / 1024**3:.0f} GB)।")
            except Exception:
                pass
        top = self._top_processes()
        if top:
            lines.append("সবচেয়ে বেশি RAM খাচ্ছে: " +
                         ", ".join(f"{n} ({mb} MB)" for n, mb in top) + "।")
        return "\n".join(lines) if lines else "PC-র অবস্থা জানতে পারলাম না।"

    # -- Phase 5: backup ----------------------------------------------------
    def backup(self, now=None):
        """Copy config + DB + certs to Documents/NAssistantBackup/<date>/.

        Local copy on the owner's own PC only. The backup holds the PIN and
        certificate key, so it must never be shared or uploaded.
        """
        stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H%M%S")
        root = Path((self.config.get("backup") or {}).get(
            "folder", "~/Documents/NAssistantBackup")).expanduser()
        dest = root / stamp
        if self.dry_run:
            return self._dry(f"Backup নেওয়া ({dest})")
        try:
            dest.mkdir(parents=True, exist_ok=True)
            copied = []
            config_file = self.base_dir / "config.json"
            if config_file.is_file():
                shutil.copy2(config_file, dest / "config.json")
                copied.append("config.json (PIN সহ)")
            db_file = self.base_dir / "data" / "jarvis.db"
            if db_file.is_file():
                shutil.copy2(db_file, dest / "jarvis.db")
                copied.append("note/reminder/log (jarvis.db)")
            certs_dir = self.base_dir / "certs"
            if certs_dir.is_dir():
                shutil.copytree(certs_dir, dest / "certs")
                copied.append("phone-এর certificate (certs)")
            (dest / "BACKUP-NOTE.txt").write_text(
                "NAssistant backup — শুধু নিজের PC-র জন্য।\n"
                "এতে PIN আর certificate-এর গোপন key আছে; "
                "কাউকে পাঠিও না, GitHub/cloud-এ তুলো না।\n"
                "ফিরিয়ে আনতে: config.json আর jarvis.db (data folder-এ) "
                "আর certs folder NAssistant folder-এ বসিয়ে NAssistant আবার চালাও।\n",
                encoding="utf-8")
            if not copied:
                return "Backup নেওয়ার মতো কিছু পেলাম না।"
            return (f"Backup হয়ে গেছে: {dest}\n"
                    "যা যা আছে: " + ", ".join(copied) + "।\n"
                    "সাবধান: এতে তোমার PIN আর গোপন key আছে — "
                    "কাউকে পাঠিও না, GitHub-এ তুলো না।")
        except Exception as exc:
            return f"Backup নিতে পারলাম না ({exc})।"
