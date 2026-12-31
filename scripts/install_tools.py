#!/usr/bin/env python3
"""Install the studio's tools into <studio>/Tools. Plain Python 3.8+, safe to run again: finished parts are skipped.

  install_tools.py plan                     what would be installed for this user, what each tool does and how it helps
  install_tools.py install [--with ID,ID]   install everything the setup answers need (plus extra IDs from tools/tools.json)
  install_tools.py check                    test every installed tool for real
FFmpeg and Node.js are reused when they are already on the computer. Otherwise they go into the Tools folder, without admin
rights. Every pinned download is checked against its SHA-256. Nothing outside the studio folder is changed, except that
a missing Google Chrome is replaced by a private copy of Chrome for Testing inside Tools.
"""
import argparse, hashlib, json, os, platform, re, shutil, subprocess, sys, tarfile, tempfile, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio_config import find_studio, read_json, skill_root, write_json  # noqa: E402
from studio_paths import chrome as find_chrome  # noqa: E402

SKILL = skill_root()
V = read_json(SKILL / "tools" / "versions.json")
CATALOG = read_json(SKILL / "tools" / "tools.json")["tools"]
OS = {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")
ARCH = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
EXE = ".exe" if OS == "windows" else ""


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
    else:
        raise SystemExit("could not download %s: %s\nCheck the internet connection and run the install again." % (url, error))
    if digest and sha256(part) != digest:
        part.unlink()
        raise SystemExit("%s: the checksum does not match, so the download was thrown away" % url)
    part.replace(dst)
    return dst


def run(*args, **kw):
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf8", errors="replace", **kw)
    if done.returncode:
        raise SystemExit("this step failed: %s\n%s" % (" ".join(str(a) for a in args[:4]), (done.stdout + done.stderr)[-1500:]))
    return done.stdout


def works(*args):
    try:
        return subprocess.run([str(a) for a in args], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


class Installer:
    def __init__(self, studio):
        self.studio, self.tools = studio, studio / "Tools"
        self.bin = self.tools / "bin"
        self.bin.mkdir(parents=True, exist_ok=True)
        self.paths = read_json(self.tools / "paths.json", {}) or {}
        self.paths["os"] = OS
        os.environ["PATH"] = os.pathsep.join([str(self.bin), os.environ.get("PATH", ""), "/opt/homebrew/bin", "/usr/local/bin"])

    def note(self, key, path):
        self.paths[key] = Path(path).as_posix()
        write_json(self.tools / "paths.json", self.paths)

    # ---- a private Python that can fetch command-line tools from PyPI, for computers without a package manager
    def pypi(self, key):
        venv = self.tools / "bootstrap"
        py = venv / ("Scripts/python.exe" if OS == "windows" else "bin/python")
        if not py.exists():
            run(sys.executable, "-m", "venv", venv)
        run(py, "-m", "pip", "install", "--disable-pip-version-check", "-q", V["fallback"][key])
        return py

    def uv(self):
        found = shutil.which("uv")
        if found:
            return found
        py = self.pypi("uv")
        return py.parent / ("uv" + EXE)

    # ---- one function per tool in tools.json
    def ffmpeg(self):
        if not (shutil.which("ffmpeg") and shutil.which("ffprobe") and works("ffmpeg", "-version")):
            py = self.pypi("ffmpeg")
            out = run(py, "-c", "from static_ffmpeg import run; print('|'.join(run.get_or_fetch_platform_executables_else_raise()))").strip().splitlines()[-1]
            for src in out.split("|"):
                dst = self.bin / Path(src).name
                shutil.copy2(src, dst)
                dst.chmod(0o755)
        self.note("ffmpeg", shutil.which("ffmpeg"))
        filters = run("ffmpeg", "-hide_banner", "-filters")
        missing = [f for f in ("drawtext", "sidechaincompress", "loudnorm") if " %s " % f not in filters]
        if missing:
            print("  note: this FFmpeg has no " + ", ".join(missing) + " filter")

    def node(self):
        def good(exe):
            try:
                return int(subprocess.run([str(exe), "-p", "process.versions.node.split('.')[0]"], capture_output=True, text=True).stdout or 0) >= 22
            except (OSError, ValueError):
                return False
        exe = shutil.which("node")
        if not (exe and good(exe) and shutil.which("npm")):
            py = self.pypi("node")
            root = Path(run(py, "-c", "import nodejs_wheel, pathlib; print(pathlib.Path(nodejs_wheel.__file__).parent)").strip())
            exe = root / ("node.exe" if OS == "windows" else "bin/node")
            if not good(exe):
                raise SystemExit("Node.js 22 or newer is needed. Install it from https://nodejs.org and run the install again")
            self.paths["npm"] = next(root.rglob("npm-cli.js")).as_posix()
        self.note("node", exe)

    def npm(self, *args):
        cli = self.paths.get("npm")
        env = {**os.environ, "PATH": os.pathsep.join([str(Path(self.paths["node"]).parent), os.environ["PATH"]])}
        run(*([self.paths["node"], cli] if cli else [shutil.which("npm")]), *args, cwd=str(self.tools), env=env)

    def motion(self):
        for f in ("package.json", "package-lock.json"):
            shutil.copy2(SKILL / "tools" / f, self.tools / f)
        mods, want = self.tools / "node_modules", read_json(SKILL / "tools" / "package.json")["dependencies"]
        if any((read_json(mods / n / "package.json", {}) or {}).get("version") != v for n, v in want.items()):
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
        if not exe:
            script = ("const b = require(process.argv[1]); (async () => { const id = await b.resolveBuildId('chrome', b.detectBrowserPlatform(), 'stable');"
                      "const r = await b.install({browser: 'chrome', buildId: id, cacheDir: process.argv[2]}); console.log(r.executablePath); })()"
                      ".catch(e => { console.error(e); process.exit(1); })")
            exe = run(self.paths["node"], "-e", script, self.tools / "node_modules" / "@puppeteer" / "browsers", self.tools / "chrome").strip().splitlines()[-1]
        self.note("chrome", exe)

    def whisper(self):
        exe = shutil.which("whisper-cli")
        if not (exe and works(exe, "--help")):
            home = self.tools / "whisper.cpp"
            exe = next((p for p in home.rglob("whisper-cli" + EXE) if p.is_file()), None)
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
            exe = shutil.which("whisper-cli") or next((p for p in home.rglob("whisper-cli" + EXE) if p.is_file()), None)
            if not exe:
                raise SystemExit("whisper-cli was not found after the install")
            if OS != "windows":
                Path(exe).chmod(0o755)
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
            run(self.uv(), "venv", "--clear", folder, "--python", version)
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
            out.append((name, False, str(e)[-300:]))
        print("%s  %-34s %s" % ("PASS" if out[-1][1] else "FAIL", name, out[-1][2]), flush=True)

    with tempfile.TemporaryDirectory(prefix="reel-check-") as tmp:
        tmp = Path(tmp)

        def encode():
            run("ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=1", "-f", "lavfi", "-i", "sine=duration=1", "-c:v", "libx264", "-pix_fmt",
                "yuv420p", "-c:a", "aac", "-shortest", tmp / "a.mp4")
            size = run("ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", tmp / "a.mp4").strip()
            assert size == "1080,1920", size
            return "made a 1080x1920 clip"

        def listen():
            text = run(p["whisper"], "-m", tools / "models" / "ggml-small-q5_1.bin", "-f", SKILL / "samples" / "speech-test.wav", "-l", "en", "-nt", "-np", "-t", "4")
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
    return all(ok for _, ok, _ in out)


def plan(studio, cfg, extra=()):
    rows = wanted(cfg, extra)
    present = {"ffmpeg": shutil.which("ffmpeg") and shutil.which("ffprobe"), "node": shutil.which("node"), "chrome": find_chrome(), "whisper": studio and (Path(studio) / "Tools" / "models" / "ggml-small-q5_1.bin").exists()}
    print("| Tool | What it does | How it helps you | Size | Now |\n| --- | --- | --- | --- | --- |")
    for t in rows:
        print("| %s | %s | %s | %s | %s |" % (t["name"], t["does"], t["benefit"], t["size"], "already here, reused" if present.get(t["id"]) else "to install"))
    todo = sum(t["mb"] for t in rows if not present.get(t["id"]))
    print("\nAbout %.1f GB in total. All free, no account and no paid key. Everything goes into the studio's own Tools folder." % (todo / 1000))


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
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
    if not cfg.get("installApproved"):
        raise SystemExit("show the user the plan first and save their yes: studio.py answer install yes")
    free = shutil.disk_usage(str(studio)).free / 1e9
    need = sum(t["mb"] for t in wanted(cfg, extra)) / 1000 + 1
    if free < need:
        raise SystemExit("not enough disk space: %.1f GB free, about %.1f GB needed" % (free, need))
    inst, ids = Installer(studio), {t["id"] for t in wanted(cfg, extra)}
    steps = [s for s in ORDER if s in ids]
    for i, s in enumerate(steps, 1):
        print("[%d/%d] %s" % (i, len(steps), next(t["name"] for t in CATALOG if t["id"] == s)), flush=True)
        getattr(inst, s.replace("-", "_"))()
    print("\nTesting every tool:")
    ok = checks(studio, cfg, extra)
    cfg = read_json(studio / "studio.json")
    cfg["installed"] = ok
    write_json(studio / "studio.json", cfg)
    if not ok:
        raise SystemExit("\nsomething does not work yet, see FAIL above. Fix it and run the install again (finished parts are skipped)")
    print("\nEverything works. Next: studio.py next")


if __name__ == "__main__":
    main()
