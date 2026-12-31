"""Which computer this is, and what that means for the setup. Plain Python 3.8+, no packages.

The user's answer to the first question ("Windows or Mac?") chooses the words and the steps. What is installed follows the real
computer. The two must agree before the setup goes on, because an agent can also run in the cloud, in WSL or on another computer.
"""
import ctypes, os, platform, re, shutil, subprocess, sys
from pathlib import Path

NAMES = {"windows": "a Windows computer", "mac": "a Mac", "linux": "a Linux computer"}
OPEN_THERE = "put this skill folder on that computer, open it there in an agent app such as Claude Code, Codex or Cursor, and write \"Set up my video studio\""


def here():
    """The real computer: windows, mac, linux, wsl (Linux inside Windows) or cygwin (a Unix-style Python inside Windows)."""
    system = platform.system()
    if system in ("Windows", "Darwin"):
        return {"Windows": "windows", "Darwin": "mac"}[system]
    if system.upper().startswith(("CYGWIN", "MSYS", "MINGW")):
        return "cygwin"
    return "wsl" if os.environ.get("WSL_DISTRO_NAME") or "microsoft" in platform.release().lower() else "linux"


def value():
    """The answer that fits this computer, None when the skill can't work in this kind of shell."""
    return {"wsl": "linux", "cygwin": None}.get(here(), here())


def understand(text):
    """windows, mac or linux from the user's own words. None when it is not clear: then it is asked again, never guessed."""
    t = text.strip().lower().strip("\"'.!() ")
    number = re.fullmatch(r"(?:option |number |the )?(1|2|3|first|second|third)(?: one| option)?", t)
    if number:
        picked = {"1": "windows", "first": "windows", "2": "mac", "second": "mac"}.get(number.group(1), "linux")
        return picked if picked != "linux" or value() == "linux" else None
    if re.search(r"\b(no|not|non|neither|without|never|unsure|maybe|iphone|ipad|ios|android|phone|tablet|chromebook|chromeos)\b|n't\b|\bdont\b", t):
        return None
    found = {name for name, words in (("windows", r"windows?|win ?(?:7|8|10|11)|microsoft|pc"), ("mac", r"mac ?books?|i?macs?|mac ?os(?: ?x)?|os ?x|mac ?mini|apple"),
                                      ("linux", r"linux|ubuntu|debian|fedora|wsl")) if re.search(r"\b(?:%s)\b" % words, t)}
    return found.pop() if len(found) == 1 else None


def mismatch(said):
    """What to tell the user when their answer and the real computer differ."""
    real, me = here(), NAMES.get(value(), "")
    if real == "cygwin":
        return ("This terminal is a Unix-style shell inside Windows, and its Python can't run the Windows tools.",
                "Open the folder in an agent that uses the normal Windows terminal (PowerShell or Command Prompt), then start again.")
    if real == "wsl" and said == "windows":
        return ("I'm running in Linux inside your Windows computer (WSL) right now. From here I can't install the Windows tools.",
                "Open this folder in an agent that runs in Windows itself, not in WSL, and write \"Set up my video studio\".")
    if real == "linux":
        return (f"I'm running on a Linux machine right now, probably in the cloud or in a container. I can't install anything on your {'Mac' if said == 'mac' else 'Windows computer'} from here.",
                f"To use your own computer: {OPEN_THERE}.")
    return f"I'm running on {me} right now, not on {NAMES[said]}.", f"Do you want to use this computer, or the other one? For the other one: {OPEN_THERE}."


def file_tip():
    """How the user hands over a file here."""
    return {"mac": "Drag the file into the chat. Or right-click it in Finder, hold the Option key, and choose \"Copy as Pathname\".",
            "windows": "Drag the file into the chat. Or hold Shift, right-click the file, and choose \"Copy as path\"."}.get(value(), "Drag the file into the chat, or copy its full path.")


def permission_tip():
    return {"mac": "Nothing here needs an administrator. If macOS asks for permission or a password, tell me what the window says before you agree. You can say no, and I use another way.",
            "windows": "Nothing here needs an administrator. If a blue or yellow Windows permission window appears, tell me what it says before you agree. You can say no, and I use the way without it."}.get(value(), "")


# ---------------------------------------------------------------- facts, without a question
def output(*args):
    try:
        return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20).stdout.decode("utf8", "replace").strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def apple_chip():
    return value() == "mac" and output("sysctl", "-n", "hw.optional.arm64") == "1"  # also right when Python itself runs in Intel mode


def can_clone():
    """The own-voice model needs PyTorch 2.6, which was never made for Intel Macs."""
    return value() != "mac" or apple_chip()


def memory_gb():
    try:
        if value() == "windows":
            class Status(ctypes.Structure):
                _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [(n, ctypes.c_uint64) for n in "total free page page_free virtual virtual_free extra".split()]
            s = Status()
            s.size = ctypes.sizeof(s)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return s.total / 2 ** 30
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
    except (AttributeError, OSError, ValueError):
        return 0


def free_gb(folder):
    folder = Path(folder)
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    return shutil.disk_usage(str(folder)).free / 1e9 if folder.exists() else 0


def facts():
    """The system, its version as numbers, the chip and the memory."""
    system, memory = value(), memory_gb()
    if system == "mac":
        name = output("sw_vers", "-productVersion") or platform.mac_ver()[0]
        version = tuple(int(x) for x in re.findall(r"\d+", name)[:2])
        return {"name": f"macOS {name}", "version": version, "chip": "Apple chip" if apple_chip() else "Intel chip", "memory": memory}
    if system == "windows":
        w = sys.getwindowsversion()
        arm = "ARM" in (os.environ.get("PROCESSOR_IDENTIFIER", "") + platform.machine()).upper()
        return {"name": f"Windows {'11' if w.build >= 22000 else w.major} (build {w.build})", "version": (w.major, w.build), "chip": "ARM chip" if arm else "Intel or AMD chip", "memory": memory}
    return {"name": "Linux", "version": (), "chip": platform.machine(), "memory": memory}


def describe(f, folder, card=0):
    parts = [f["name"], f["chip"]] + ([f"{f['memory']:.0f} GB memory"] if f["memory"] else []) + [f"{free_gb(folder):.0f} GB free"]
    return ", ".join(parts + ([f"NVIDIA card with {card:.0f} GB"] if card else []))


def advice(f, folder, need):
    """(what stops the install, what only makes it slower), each with what helps."""
    stop, slow, system = [], [], value()
    if system == "mac":
        oldest = 13 if f["chip"] == "Apple chip" else 14
        if f["version"] and f["version"][0] < oldest:
            stop.append(f"This Mac has {f['name']}. The picture tools need macOS {oldest} or newer. Update it in System Settings, General, Software Update. If no update is offered, this Mac is too old.")
    if system == "windows" and f["version"] < (10, 17763):
        stop.append(f"This PC has {f['name']}. The tools need Windows 11, or Windows 10 version 1809 or newer. Update it in Settings, Windows Update. If no update is offered, this PC is too old.")
    free = free_gb(folder)
    if free < need:
        stop.append(f"There is too little space: {free:.1f} GB free, about {need:.1f} GB needed. Free some space, for example by emptying the {'Bin' if system == 'mac' else 'Recycle Bin' if system == 'windows' else 'trash'} or moving large videos away.")
    if 0 < f["memory"] < 7.5:
        slow.append(f"This computer has {f['memory']:.0f} GB of memory, 8 GB is recommended. It can work, but renders are slow. Close other programs while a video is made, and choose the ready-made voice, not a copy of your own.")
    return stop, slow
