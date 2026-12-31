#!/usr/bin/env python3
"""Install the studio's tools into <studio>/Tools. Plain Python 3.8+, safe to run again: finished parts are skipped.

  install_tools.py plan                     what would be installed for this user, what each tool does and how it helps
  install_tools.py install [--with ID,ID]   install everything the setup answers need (plus extra IDs from tools/tools.json)
  install_tools.py check                    test every installed tool for real
FFmpeg and Node.js are reused when they are already on the computer. Otherwise they go into the Tools folder, without admin
rights. Every pinned download is checked against its SHA-256. Nothing outside the studio folder is changed, except that
a missing Google Chrome is replaced by a private copy of Chrome for Testing inside Tools.
"""
import argparse, ctypes, hashlib, json, os, platform, shutil, subprocess, sys, tarfile, tempfile, urllib.error, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import computer  # noqa: E402
from studio_config import find_studio, read_json, save_profile, skill_root, write_json  # noqa: E402
from studio_paths import chrome as find_chrome, replace_file, whisper  # noqa: E402

SKILL = skill_root()
V = read_json(SKILL / "tools" / "versions.json")
CATALOG = read_json(SKILL / "tools" / "tools.json")["tools"]
OS = {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")
ARCH = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
EXE = ".exe" if OS == "windows" else ""
NPM = "npm.cmd" if OS == "windows" else "npm"


def applies(tool, cfg):
    a = cfg.get("answers", {})
    have = {"mode": cfg.get("modes", []), "voiceKind": [a.get("voiceKind")]}
    return all(set(have.get(k, [])) & set(v) for k, v in tool.get("needs", {}).items())


def wanted(cfg, extra=()):
    return [t for t in CATALOG if applies(t, cfg) or t["id"] in extra]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url, dst, digest=None):
    dst = Path(dst)
    if dst.exists() and (digest is None or sha256(dst) == digest):
        return dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    part = dst.with_name(dst.name + ".part")
    if digest and part.exists() and sha256(part) == digest:  # complete, only the last step was interrupted
        replace_file(part, dst)
        return dst
    print("  downloading", url, flush=True)
    error = None
    for _ in range(5):  # resume after a dropped connection
        try:
            have = part.stat().st_size if part.exists() else 0
            req = urllib.request.Request(url, headers={"User-Agent": "reel-studio-installer", **({"Range": "bytes=%d-" % have} if have else {})})
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if have and r.status == 206 else "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            break
        except OSError as e:
            error = e
            if isinstance(e, urllib.error.HTTPError) and e.code == 416:  # the part file does not fit this download
                part.unlink()
            # A new Windows gets its root certificates only when a Windows program asks for them, so Python may trust nobody yet.
            if OS == "windows" and "CERTIFICATE" in str(e) and works("curl.exe", "-fsSL", "--retry", "3", "-o", part, url, timeout=3600):
                break
    else:
        raise SystemExit("could not download %s: %s\nCheck the internet connection and run the install again." % (url, error))
    if digest and sha256(part) != digest:
        part.unlink()
        raise SystemExit("%s: the checksum does not match, so the download was thrown away" % url)
    replace_file(part, dst)
    return dst


def run(*args, **kw):
    done = subprocess.run([str(a) for a in args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf8", errors="replace", **kw)
    if done.returncode:
        raise SystemExit("this step failed: %s\n%s" % (" ".join(str(a) for a in args[:4]), (done.stdout + done.stderr)[-1500:]))
    return done.stdout


def works(*args, timeout=60):
    try:
        return subprocess.run([str(a) for a in args], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def capable_ffmpeg():
    """The FFmpeg on this computer, if it can do everything a video needs. Some programs bring a cut-down or very old one."""
    exe = shutil.which("ffmpeg")
    if not (exe and shutil.which("ffprobe") and works("ffprobe", "-version")):
        return None
    try:
        has = run(exe, "-hide_banner", "-filters") + run(exe, "-hide_banner", "-encoders")
    except (SystemExit, OSError):
        return None
    return exe if all(" %s " % x in has for x in ("loudnorm", "sidechaincompress", "libx264", "aac")) else None


def node_ok(exe):
    try:
        return tuple(int(x) for x in run(exe, "-p", "process.versions.node").split(".")[:2]) >= (22, 12)
    except (OSError, ValueError, SystemExit):
        return False


def nvidia_gb():
    """Memory of the NVIDIA card in GB, 0 without one. Only used for the voice clone."""
    exe = shutil.which("nvidia-smi")
    try:
        return max(float(x) for x in run(exe, "--query-gpu=memory.total", "--format=csv,noheader,nounits").split()) / 1024 if exe else 0
    except (SystemExit, OSError, ValueError):
        return 0


def msvcp_version(path):
    """(14, 44) of a Microsoft C++ runtime file, (0, 0) when it is missing."""
    v, size = ctypes.WinDLL("version"), 0
    if Path(path).exists():
        size = v.GetFileVersionInfoSizeW(str(path), None)
    data, block, n = ctypes.create_string_buffer(size or 1), ctypes.c_void_p(), ctypes.c_uint()
    if not (size and v.GetFileVersionInfoW(str(path), 0, size, data) and v.VerQueryValueW(data, "\\", ctypes.byref(block), ctypes.byref(n))):
        return 0, 0
    high = ctypes.cast(block, ctypes.POINTER(ctypes.c_uint32))[2]
    return high >> 16, high & 0xffff


class Installer:
    def __init__(self, studio):
        self.studio, self.tools = studio, studio / "Tools"
        self.bin = self.tools / "bin"
        self.bin.mkdir(parents=True, exist_ok=True)
        self.paths = read_json(self.tools / "paths.json", {}) or {}
        if self.paths.get("os") != OS:  # a studio folder from another computer brings its own list
            self.paths = {"os": OS}
        os.environ["PATH"] = os.pathsep.join([str(self.bin), os.environ.get("PATH", "")] + ([] if OS == "windows" else ["/opt/homebrew/bin", "/usr/local/bin"]))
        if OS == "windows":  # hard links break in synced folders; and keep uv's own Python inside the studio
            os.environ["UV_LINK_MODE"] = "copy"
            os.environ["UV_PYTHON_INSTALL_DIR"] = str(self.tools / "python")

    def note(self, key, path):
        self.paths[key] = Path(path).as_posix()
        write_json(self.tools / "paths.json", self.paths)

    # ---- a private Python that can fetch command-line tools from PyPI, for computers without a package manager
    def pypi(self, key):
        venv = self.tools / "bootstrap"
        py = venv / ("Scripts/python.exe" if OS == "windows" else "bin/python")
        if not works(py, "-m", "pip", "--version"):
            run(sys.executable, "-m", "venv", "--clear", venv)
        run(py, "-m", "pip", "install", "--disable-pip-version-check", "-q", V["fallback"][key])
        return py

    def uv(self):
        found = shutil.which("uv")
        if found:
            return found
        py = self.pypi("uv")
        return py.parent / ("uv" + EXE)

    def cpp_runtime(self):
        """Windows: speech recognition, the voice and the face tools need Microsoft's C++ runtime, which a new PC doesn't have.
        Its installer needs admin rights, so the files go into Tools/msvc and are used from there."""
        if OS != "windows":
            return None
        folder = self.tools / "msvc"
        if not (folder / "msvcp140.dll").exists():
            system = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32"
            if ARCH == "x64" and all((system / n).exists() for n in ("vcomp140.dll", "concrt140.dll")) and msvcp_version(system / "msvcp140.dll") >= (14, 40):
                return None
            url, digest = V["msvc"]
            pack = fetch(url, self.tools / "downloads" / "msvc-runtime.zip", digest)
            folder.mkdir(exist_ok=True)
            with zipfile.ZipFile(pack) as z:
                for name in sorted(z.namelist(), key=lambda n: n.endswith("/msvcp140.dll")):  # that one last: it marks a complete folder
                    if "/Scripts/" in name and name.endswith(".dll"):
                        (folder / name.rsplit("/", 1)[1]).write_bytes(z.read(name))
        return folder

    # ---- one function per tool in tools.json
    def ffmpeg(self):
        if not capable_ffmpeg():
            py = self.pypi("ffmpeg")
            out = run(py, "-c", "from static_ffmpeg import run; print('|'.join(run.get_or_fetch_platform_executables_else_raise()))").strip().splitlines()[-1]
            for src in out.split("|"):
                dst = self.bin / Path(src).name
                shutil.copy2(src, dst)
                dst.chmod(0o755)
        self.note("ffmpeg", shutil.which("ffmpeg"))
        if " drawtext " not in run("ffmpeg", "-hide_banner", "-filters"):
            print("  note: this FFmpeg can't write text, so contact sheets have no times on them")

    def node(self):
        exe = shutil.which("node")
        if exe and node_ok(exe) and shutil.which(NPM):
            self.paths.pop("npm", None)
        else:
            py = self.pypi("node")
            root = Path(run(py, "-c", "import nodejs_wheel, pathlib; print(pathlib.Path(nodejs_wheel.__file__).parent)").strip())
            exe = root / ("node.exe" if OS == "windows" else "bin/node")
            if not node_ok(exe):
                raise SystemExit("Node.js 22.12 or newer is needed. Install it from https://nodejs.org and run the install again")
            self.paths["npm"] = next(p for p in root.rglob("npm-cli.js") if p.parent.parent.name == "npm").as_posix()  # there is a test copy too
        self.note("node", exe)

    def npm(self, *args):
        cli = self.paths.get("npm")
        env = {**os.environ, "PATH": os.pathsep.join([str(Path(self.paths["node"]).parent), os.environ["PATH"]])}
        run(*([self.paths["node"], cli] if cli else [shutil.which(NPM)]), *args, cwd=str(self.tools), env=env)

    def motion(self):
        for f in ("package.json", "package-lock.json"):
            shutil.copy2(SKILL / "tools" / f, self.tools / f)
        mods, want = self.tools / "node_modules", read_json(SKILL / "tools" / "package.json")["dependencies"]
        if (any((read_json(mods / n / "package.json", {}) or {}).get("version") != v for n, v in want.items())
                or not works(self.paths["node"], "-e", "require(process.argv[1]).transformSync('1')", mods / "esbuild")):  # made for another computer
            self.npm("ci", "--no-audit", "--no-fund")
        vendor = self.tools / "vendor"
        vendor.mkdir(exist_ok=True)
        shutil.copy2(mods / "gsap" / "dist" / "gsap.min.js", vendor / "gsap.min.js")
        if not (vendor / "three.js").exists():  # three.js ships as modules only: bundle it into one file for the 3D scenes
            entry = vendor / "three-entry.js"
            entry.write_text("export * from 'three';")
            script = "require(process.argv[1]).buildSync({entryPoints: [process.argv[2]], bundle: true, minify: true, format: 'iife', globalName: 'THREE', outfile: process.argv[3]})"
            run(self.paths["node"], "-e", script, mods / "esbuild", entry, vendor / "three.js")

    def chrome(self):
        exe = find_chrome(self.studio)
        start = "require(process.argv[1]).launch({executablePath: process.argv[2], headless: true}).then(b => b.close()).then(() => process.exit(0), () => process.exit(1))"
        if exe and not works(self.paths["node"], "-e", start, self.tools / "node_modules" / "puppeteer-core", exe, timeout=90):
            print("  the installed Chrome does not start for me, so the studio gets its own copy")
            exe = None
        if not exe:
            script = ("const b = require(process.argv[1]); (async () => { const id = await b.resolveBuildId('chrome', b.detectBrowserPlatform(), 'stable');"
                      "const r = await b.install({browser: 'chrome', buildId: id, cacheDir: process.argv[2]}); console.log(r.executablePath); })()"
                      ".catch(e => { console.error(e); process.exit(1); })")
            exe = run(self.paths["node"], "-e", script, self.tools / "node_modules" / "@puppeteer" / "browsers", self.tools / "chrome").strip().splitlines()[-1]
        self.note("chrome", exe)

    def whisper(self):
        home, dlls = self.tools / "whisper.cpp", self.cpp_runtime()

        def ready():
            for p in home.rglob("whisper-cli" + EXE):
                for d in dlls.glob("*.dll") if dlls else []:
                    if not (p.parent / d.name).exists():
                        shutil.copy2(d, p.parent / d.name)
                if works(p, "--help"):  # an interrupted unpack can leave the program without its parts
                    return p
            return None
        exe = shutil.which("whisper-cli")
        if not (exe and works(exe, "--help")):
            exe = ready()
        if not exe:
            key = "windows-x64" if OS == "windows" else "%s-%s" % (OS, ARCH)
            if key in V["whisper"]:
                name, digest = V["whisper"][key]
                pack = fetch(V["whisper"]["base"] + name, self.tools / "downloads" / name, digest)
                self.unpack(pack, home)
            elif shutil.which("brew"):
                run("brew", "install", "whisper-cpp")
            else:
                self.build_whisper(home)
            if OS != "windows":
                for p in home.rglob("whisper-cli"):
                    if p.is_file():
                        p.chmod(0o755)
            exe = shutil.which("whisper-cli") or ready()
            if not exe:
                raise SystemExit("whisper-cli does not start on this computer")
        self.note("whisper", exe)
        for name, (url, digest) in V["models"].items():
            fetch(url, self.tools / "models" / name, digest)

    def unpack(self, pack, home):
        home.mkdir(parents=True, exist_ok=True)
        if pack.suffix == ".zip":
            with zipfile.ZipFile(pack) as z:
                z.extractall(home)  # zipfile drops absolute and ".." paths itself
        else:
            with tarfile.open(pack) as t:
                root = home.resolve()
                for m in t.getmembers():
                    for p in [root / m.name] + ([root / Path(m.name).parent / m.linkname] if m.issym() else []):
                        if root not in p.resolve().parents and p.resolve() != root:
                            raise SystemExit("unsafe path in %s" % pack.name)
                t.extractall(home)

    def build_whisper(self, home):
        """macOS without Homebrew: build it with Apple's command line tools."""
        cmake = self.pypi("cmake").parent / "cmake"
        pack = fetch(V["whisper"]["source"], self.tools / "downloads" / "whisper-source.tar.gz")
        src = self.tools / "downloads" / "whisper-source"
        self.unpack(pack, src)
        root = next(p for p in src.iterdir() if p.is_dir())
        print("  building whisper.cpp, about 3 minutes", flush=True)
        run(cmake, "-S", root, "-B", home / "build", "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF")
        run(cmake, "--build", home / "build", "-j", "4", "--config", "Release", "--target", "whisper-cli")
        shutil.rmtree(src)

    def venv(self, name, version):
        folder = self.tools / name
        py = folder / ("Scripts/python.exe" if OS == "windows" else "bin/python")
        if not works(py, "-c", "pass"):
            if OS == "windows" and ARCH == "arm64":  # the picture and face libraries exist only for Intel/AMD, which these PCs can run too
                version = "cpython-%s-windows-x86_64" % version
            run(self.uv(), "venv", "--clear", folder, "--python", version)
        if self.cpp_runtime():  # load our copy of the C++ runtime first, every library then uses it
            (folder / "Lib" / "site-packages" / "reel_studio_runtime.pth").write_text(
                "import ctypes, os, sys; [ctypes.WinDLL(os.path.join(sys.prefix, '..', 'msvc', n)) for n in "
                "('vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll', 'msvcp140_1.dll', 'concrt140.dll', 'vcomp140.dll')]\n", encoding="utf8")
        return py

    def pip(self, py, *packages):
        run(self.uv(), "pip", "install", "--python", py, *packages)

    def python(self):
        py = self.venv("vision-venv", V["python"])
        self.pip(py, *V["packages"])
        self.note("python", py)

    def face(self):
        py = self.paths["python"]
        self.pip(py, *V["facePackages"])
        self.pip(py, "--no-deps", *V["faceNoDeps"])  # its own metadata asks for an older numpy, which it doesn't need

    def voice(self):
        self.pip(self.paths["python"], *V["voicePackages"])
        for name, (url, digest) in V["voice"].items():
            fetch(url, self.tools / "models" / name, digest)

    def voice_clone(self):
        py = self.venv("voice-venv", "3.11")  # its torch version clashes with the picture libraries, so it gets its own folder
        card = nvidia_gb() if OS == "windows" and ARCH == "x64" else 0
        if card >= 6 and not works(py, "-c", "import chatterbox.mtl_tts, torch; assert torch.cuda.is_available()"):
            try:  # the normal Windows build of PyTorch only uses the processor
                self.pip(py, "--torch-backend=auto", *V["clonePackages"])
            except SystemExit as e:
                print("  the version for your NVIDIA card did not install, so the voice uses the processor:", str(e)[-200:])
        self.pip(py, *V["clonePackages"])
        run(py, "-c", "import chatterbox.mtl_tts, torchaudio")
        self.note("voicePython", py)

    def ytdlp(self):
        name, digest = V["ytdlp"].get(OS) or V["ytdlp"]["linux-" + ARCH]
        exe = fetch(V["ytdlp"]["base"] + name, self.bin / ("yt-dlp" + EXE), digest)
        if OS != "windows":
            exe.chmod(0o755)
        self.note("ytdlp", exe)


ORDER = ["ffmpeg", "node", "motion", "chrome", "whisper", "python", "face", "voice", "voice-clone", "ytdlp"]


# ---------------------------------------------------------------- real tests, not only "is it there"
def checks(studio, cfg, extra=()):
    p = read_json(studio / "Tools" / "paths.json", {}) or {}
    tools, ids, out = studio / "Tools", {t["id"] for t in wanted(cfg, extra)}, []
    os.environ["PATH"] = os.pathsep.join([str(tools / "bin")] + [str(Path(p[k]).parent) for k in ("ffmpeg", "node") if p.get(k)] + [os.environ.get("PATH", "")])
    env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "PYTHONUTF8": "1", "REEL_STUDIO": str(studio)}

    def test(name, fn):
        try:
            out.append((name, True, fn()))
        except (SystemExit, Exception) as e:  # noqa: BLE001 - report every failure and keep going
            text = str(e)
            reason = next((line.strip() for line in text.splitlines() if "Error" in line), "")
            out.append((name, False, (reason[:300] + " ... " if reason and reason not in text[-300:] else "") + text[-300:]))
        print("%s  %-34s %s" % ("PASS" if out[-1][1] else "FAIL", name, out[-1][2]), flush=True)

    tmp = Path(tempfile.mkdtemp(prefix="reel-check-"))
    try:

        def encode():
            run("ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=1", "-f", "lavfi", "-i", "sine=duration=1", "-c:v", "libx264", "-pix_fmt",
                "yuv420p", "-c:a", "aac", "-shortest", tmp / "a.mp4")
            size = run("ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", tmp / "a.mp4").strip()
            assert size == "1080,1920", size
            return "made a 1080x1920 clip"

        def listen():
            text = whisper(studio, SKILL / "samples" / "speech-test.wav", "-l", "en", "-nt", "-np")
            assert "country" in text.lower(), text
            return "heard: " + " ".join(text.split())[:48] + "..."

        def picture():
            page = tmp / "shot.cjs"
            page.write_text("const p = require(%s); (async () => { const b = await p.launch({executablePath: %s, headless: true, args: ['--disable-gpu']}); const g = await b.newPage();"
                            "await g.setContent('<h1>ok</h1>'); await g.screenshot({path: %s}); await b.close(); })().catch(e => { console.error(e); process.exit(1); });"
                            % tuple(json.dumps(str(x)) for x in (tools / "node_modules" / "puppeteer-core", p["chrome"], tmp / "s.png")), encoding="utf8")
            run(p["node"], page)
            assert (tmp / "s.png").stat().st_size > 500
            return "photographed a page"

        def motion():
            assert (tools / "vendor" / "three.js").stat().st_size > 300000, "three.js bundle is missing"
            return "HyperFrames " + run(p["node"], tools / "node_modules" / "hyperframes" / "dist" / "cli.js", "--version", env=env).strip().splitlines()[-1]

        def libs():
            return run(p["python"], "-c", "import cv2, numpy, scipy, PIL; print('OpenCV', cv2.__version__)").strip()

        def face():
            return run(p["python"], "-c", "import mediapipe as m, numpy as n; f=m.solutions.face_detection.FaceDetection(); f.process(n.zeros((64,64,3),n.uint8));"
                       "s=m.solutions.selfie_segmentation.SelfieSegmentation(); assert s.process(n.zeros((64,64,3),n.uint8)).segmentation_mask.shape==(64,64);"
                       "print('MediaPipe', m.__version__)").strip().splitlines()[-1]

        def voice():
            code = ("import sys; sys.path.insert(0, sys.argv[1]); from local_voice import kokoro_voices, speak_line; v=kokoro_voices(sys.argv[2]);"
                    "speak_line(sys.argv[2], 'kokoro', 'af_heart', 'Your studio is ready.', sys.argv[3]); print(len(v), 'voices, spoke a test line')")
            out_ = run(p["python"], "-X", "utf8", "-c", code, SKILL / "scripts", studio, tmp / "v.wav").strip().splitlines()[-1]
            assert (tmp / "v.wav").stat().st_size > 20000
            return out_

        table = {"ffmpeg": ("FFmpeg", encode), "motion": ("motion graphics tools", motion), "chrome": ("Chrome", picture), "whisper": ("speech recognition", listen),
                 "python": ("picture libraries", libs), "face": ("face and background", face), "voice": ("AI voice", voice),
                 "voice-clone": ("own-voice model", lambda: run(p["voicePython"], "-c", "import chatterbox.mtl_tts; print('ready, the model downloads on first use')").strip().splitlines()[-1]),
                 "ytdlp": ("reference downloader", lambda: "yt-dlp " + run(p["ytdlp"], "--version").strip())}
        for tid in ORDER:
            if tid in ids and tid in table:
                test(*table[tid])
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)  # Windows can still hold a file of the browser
    return all(ok for _, ok, _ in out)


def present(studio):
    """The tools that are already here and work on this computer, by id."""
    tools = Path(studio) / "Tools" if studio else None
    paths = (read_json(tools / "paths.json", {}) or {}) if studio else {}
    if paths.get("os") != OS:
        paths = {}
    have = {k for k, v in paths.items() if k not in ("os", "npm") and Path(v).exists()}
    node = shutil.which("node")
    if "ffmpeg" not in have and capable_ffmpeg():
        have.add("ffmpeg")
    if "node" not in have and node and shutil.which(NPM) and node_ok(node):
        have.add("node")
    if find_chrome(studio):
        have.add("chrome")
    if "voicePython" in have:
        have.add("voice-clone")
    if paths:
        have |= {t for t, folder in (("motion", tools / "node_modules" / "hyperframes"), ("voice", tools / "models" / "kokoro" / "voices-v1.0.bin")) if folder.exists()}
        if any(True for lib in ("lib/python*/site-packages", "Lib/site-packages") for _ in (tools / "vision-venv").glob(lib + "/mediapipe")):
            have.add("face")
    return have


def need_gb(studio, cfg, extra=()):
    """Free space the install still needs, with 1 GB of room to unpack."""
    have = present(studio)
    todo = sum(t["mb"] for t in wanted(cfg, extra) if t["id"] not in have) / 1000
    return todo + 1 if todo else 0


def advice(studio, cfg, extra=()):
    """(what stops the install on this computer, what only makes it slower)."""
    return computer.advice(computer.facts(), studio, need_gb(studio, cfg, extra))


def plan(studio, cfg, extra=()):
    rows, have = wanted(cfg, extra), present(studio)
    card = nvidia_gb() if OS != "macos" else 0
    print("This computer: %s\n" % computer.describe(computer.facts(), studio, card))
    print("| Tool | What it does | How it helps you | Size | Now |\n| --- | --- | --- | --- | --- |")
    for t in rows:
        print("| %s | %s | %s | %s | %s |" % (t["name"], t["does"], t["benefit"], t["size"], "already here, reused" if t["id"] in have else "to install"))
    todo = sum(t["mb"] for t in rows if t["id"] not in have)
    if any(t["id"] == "voice-clone" for t in rows):
        if OS == "windows" and ARCH == "x64" and card >= 6:
            print("\nYour NVIDIA card can make the copied voice much faster. That needs about 3 GB more.")
        elif OS == "windows":
            print("\nWithout a large NVIDIA card the copied voice runs on the processor. It works, but it is slow: one short sentence can take over a minute, a whole script can take about an hour.")
    print("\nAbout %.1f GB in total. All free, no account and no paid key. Everything goes into the studio's own Tools folder." % (todo / 1000))


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8")
    if OS == "windows":
        ctypes.windll.kernel32.SetErrorMode(0x8003)  # a missing DLL gives an error to read, not a window that waits for a click
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["plan", "install", "check"])
    ap.add_argument("--with", dest="extra", default="")
    a = ap.parse_args()
    studio, extra = find_studio(), [x for x in a.extra.split(",") if x]
    unknown = set(extra) - {t["id"] for t in CATALOG}
    if unknown:
        raise SystemExit("unknown tool: %s. Known: %s" % (", ".join(unknown), ", ".join(t["id"] for t in CATALOG)))
    if not studio:
        raise SystemExit("answer the setup questions first (studio.py next)")
    cfg = read_json(studio / "studio.json")
    if a.command == "plan":
        return plan(studio, cfg, extra)
    if a.command == "check":
        sys.exit(0 if checks(studio, cfg, extra) else 1)
    if cfg["answers"].get("computer") != computer.value():
        raise SystemExit("first the question which computer this is: studio.py next")
    if not cfg.get("installApproved"):
        raise SystemExit("show the user the plan first and save their yes: studio.py answer install yes")
    stop, _ = advice(studio, cfg, extra)
    if stop:
        raise SystemExit("nothing was installed:\n- " + "\n- ".join(stop))
    inst, ids = Installer(studio), {t["id"] for t in wanted(cfg, extra)}
    steps = [s for s in ORDER if s in ids]
    for i, s in enumerate(steps, 1):
        print("[%d/%d] %s" % (i, len(steps), next(t["name"] for t in CATALOG if t["id"] == s)), flush=True)
        getattr(inst, s.replace("-", "_"))()
    print("\nTesting every tool:")
    ok = checks(studio, cfg, extra)
    cfg = read_json(studio / "studio.json")
    cfg["installed"] = ok
    save_profile(studio, cfg)
    if not ok:
        raise SystemExit("\nsomething does not work yet, see FAIL above. Fix it and run the install again (finished parts are skipped)")
    print("\nEverything works. Next: studio.py next")


if __name__ == "__main__":
    main()
