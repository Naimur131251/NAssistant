"""PC actions for Jarvis Phase 1. Windows-first, graceful elsewhere.

Dry-run mode (JARVIS_DRY_RUN=1 or ActionExecutor(dry_run=True)) never
actually opens apps, changes volume, locks, shuts down, etc.
"""
import ctypes
import os
import platform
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
    def __init__(self, config, dry_run=False):
        self.config = config
        self.dry_run = dry_run or os.environ.get("JARVIS_DRY_RUN") == "1"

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
        except Exception as exc:  # keep Jarvis alive, report in Bangla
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
        folder = Path.home() / "Pictures" / "Jarvis"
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
            f"$bmp.Save('{target}'); $g.Dispose(); $bmp.Dispose()"
        )
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                capture_output=True, text=True, timeout=30,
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
            return self._dry(f"Command চালানো: {command} (folder: {cwd or 'Jarvis folder'})")
        if not IS_WINDOWS:
            return self._not_windows("Terminal command চালানো")
        try:
            subprocess.Popen(command, shell=True, cwd=cwd)  # allowlisted exact string only
            where = cwd or "Jarvis folder"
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
