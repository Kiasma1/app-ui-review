"""Read one PNG from an explicitly authorized, running local test simulator."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(*args):
    # Do not inherit a remote adb server, simulator device set or target override.
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("ADB_", "ANDROID_ADB_", "SIMULATOR_"))}
    try:
        return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                              check=True, timeout=20, env=env,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except subprocess.CalledProcessError as error:
        raise ValueError(f"{Path(args[0]).name} 调用失败，退出码 {error.returncode}") from error


def android(device, app):
    require(re.fullmatch(r"emulator-[0-9]{1,5}", device), "仅接受本机 Android 模拟器序列号")
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+", app), "包名无效")
    adb = shutil.which("adb")
    require(adb, "请使用已配置 Android SDK 的隔离测试环境")
    # Avoid invoking adb when the local daemon is absent. Never use a remote host.
    with socket.create_connection(("127.0.0.1", 5037), timeout=2):
        pass
    base = [adb, "-H", "127.0.0.1", "-P", "5037"]
    rows = run(*base, "devices").decode().splitlines()
    require([device, "device"] in [row.split() for row in rows], "指定模拟器不在线或未获授权")
    base += ["-s", device]
    require(any(run(*base, "shell", "getprop", prop).strip() == b"1"
                for prop in ("ro.kernel.qemu", "ro.boot.qemu")), "未确认模拟器身份")
    require(run(*base, "shell", "pm", "path", app).startswith(b"package:"), "未确认应用已安装")

    def check_focus():
        data = run(*base, "shell", "dumpsys", "window").decode(errors="replace")
        lines = [s.strip() for s in data.splitlines() if s.strip().startswith("mCurrentFocus=")]
        require(len(lines) == 1 and re.match(r"mCurrentFocus=Window\{[^}\n]*\s" +
                re.escape(app) + r"/", lines[0]), "前台应用不符或无法唯一确认，停止采集")

    check_focus()
    raw = run(*base, "exec-out", "screencap", "-p")
    check_focus()
    return raw


def ios(device, app):
    require(sys.platform == "darwin", "iOS Simulator 采集需要本机 macOS")
    require(re.fullmatch(r"[A-Fa-f0-9]{8}(-[A-Fa-f0-9]{4}){3}-[A-Fa-f0-9]{12}", device), "需指定完整 UDID")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*(\.[A-Za-z0-9-]+)+", app), "Bundle ID 无效")
    cmd = ["/usr/bin/xcrun", "simctl"]
    devices = json.loads(run(*cmd, "list", "devices", "--json"))["devices"]
    require(any(".iOS-" in runtime and row.get("udid", "").lower() == device.lower()
                and row.get("isAvailable") is True and row.get("state") == "Booted"
                for runtime, group in devices.items() for row in group), "未确认指定 iOS 模拟器已启动")
    require(run(*cmd, "get_app_container", device, app, "app").strip().endswith(b".app"),
            "未确认应用已安装")
    print("只能确认安装状态，前台应用待核。使用项目状态断言和原图核实后再纳入评审。", file=sys.stderr)
    with tempfile.TemporaryDirectory() as folder:
        shot = Path(folder) / "frame.png"
        run(*cmd, "io", device, "screenshot", "--type=png", str(shot))
        return shot.read_bytes()


def dimensions(raw):
    from PIL import Image
    require(len(raw) <= 6 * 1024**2, "原图超过 HTML Canvas 的单图上限")
    require(raw.endswith(bytes.fromhex("0000000049454e44ae426082")), "PNG 末尾无效")
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as image:
        require(image.width * image.height <= 24_000_000 and not image.is_animated, "需单帧，最多 2400 万像素")
        image.verify()
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as image:
        image.load()
        require(image.getexif().get(274, 1) == 1, "请提供屏幕原方向的 PNG")
        return image.size


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("platform", choices=["android", "ios"])
    p.add_argument("--device", required=True, help="emulator-5554 或 iOS Simulator 完整 UDID")
    p.add_argument("--app", required=True, help="目标包名或 Bundle ID")
    p.add_argument("--isolated", required=True, action="store_true", help="已确认专用隔离环境及采集授权")
    p.add_argument("--allow-unverified-foreground", action="store_true", help="仅 iOS，允许暂存需要人工核实前台的截图")
    p.add_argument("--out", type=Path, required=True, help="已存在的本地证据目录下的新 .png 文件")
    args = p.parse_args()
    path = args.out.absolute()
    require(not str(path).startswith(("//", "\\\\")) and path.suffix.lower() == ".png"
            and ":" not in str(path)[len(path.drive):], "需要本地 PNG 路径")
    require(path.parent.is_dir() and not path.exists() and not path.is_symlink(), "目录不存在或文件已占用")
    require(not any(d.is_symlink() or getattr(d, "is_junction", lambda: False)()
                    for d in path.parents), "证据路径含链接")
    apple = args.platform == "ios"
    require(apple == args.allow_unverified_foreground,
            "仅 iOS 必须指定 --allow-unverified-foreground，前台待核")
    raw = (ios if apple else android)(args.device, args.app)
    width, height = dimensions(raw)
    with path.open("xb") as output:
        output.write(raw)
    print(json.dumps(dict(platform="iOS" if apple else "Android", device=args.device,
                          app=args.app, foreground="unverified" if apple else "matched",
                          width=width, height=height, source=str(path),
                          sha256=hashlib.sha256(raw).hexdigest()), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, ImportError, subprocess.TimeoutExpired, SyntaxError) as exc:
        print(f"采集失败。{exc}", file=sys.stderr)
        sys.exit(1)
