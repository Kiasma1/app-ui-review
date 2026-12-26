"""Prepare an evidence-backed review using the installed FrameTack CLI."""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

MODES = {"hidden": "隐藏桌面", "offscreen": "离屏渲染", "emulator": "隔离模拟器",
         "device": "真机测试产物", "screenshot": "仅截图", "web": "无头浏览器"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def label(text):
    require(isinstance(text, str) and text.strip() and len(text) <= 2000, "需要非空短文本")
    return text


def filename(text):
    require(re.fullmatch(r"[\w][\w .@-]{0,95}", label(text)) and text[-1] not in ". "
            and not re.fullmatch(r"(?i)(?:con|nul|prn|aux|com\d|lpt\d)(?:\..*)?", text),
            f"无效文件名 {text!r}")
    return text


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canvas_command():
    """Use a trusted checkout, a global FrameTack install, or the legacy enhanced CLI."""
    override = os.environ.get("FRAMETACK_CLI")
    if override:
        entry = Path(override)
        require(entry.is_absolute() and entry.is_file() and entry.suffix == ".mjs",
                "FRAMETACK_CLI 需要指向可信的 bin/frametack.mjs 绝对路径")
        return ["node", str(entry)]

    if os.name == "nt":
        # Use the npm entry directly. A .cmd shim would route file paths through cmd.exe.
        roots = [Path(os.environ["APPDATA"]) / "npm"] if os.environ.get("APPDATA") else []
        roots.extend(Path(p) for p in os.get_exec_path() if Path(p).is_absolute() and Path(p) != Path.cwd())
        for package in ("frametack/bin/frametack.mjs", "@tt-a1i/html-canvas/bin/html-canvas.mjs"):
            for prefix in dict.fromkeys(roots):
                entry = prefix / "node_modules" / package
                if entry.is_file():
                    return ["node", str(entry)]
    else:
        for name in ("frametack", "html-canvas"):
            executable = shutil.which(name)
            if executable and Path(executable).is_absolute():
                return [executable]
    raise ValueError("请安装 FrameTack · https://github.com/Kiasma1/frametack")


def canvas(*args):
    command = canvas_command()
    run = subprocess.run([*command, *map(str, args)], check=True, stdout=subprocess.PIPE,
                         encoding="utf-8", timeout=600)
    return run.stdout


def plan_inputs(plan):
    config = read(plan)
    label(config["title"])
    specs, items, gaps, ids = {}, [], [], set()
    for case in config["cases"]:
        key = filename(case["id"])
        require(key.casefold() not in ids, f"场景重名 {key}")
        ids.add(key.casefold())
        title = label(case["title"])
        if "gap" in case:
            require("source" not in case, "未测项不得同时标记已采集")
            gaps.append(dict(id=key, title=title, reason=label(case["gap"])))
            continue
        target = config["targets"][case["target"]]
        platform, mode = target["platform"], target["mode"]
        modes = {"Windows": {"hidden", "offscreen"}, "iOS": {"device", "emulator", "offscreen"},
                 "Android": {"device", "emulator", "offscreen"}, "Web": {"web"}}
        require(platform in modes and mode in modes[platform] | {"screenshot"}, "平台和证据来源不匹配")
        device = label(target["device"])
        raw = label(case["source"])
        require(not raw.startswith(("//", "\\\\")) and "://" not in raw, "仅允许本地文件")
        source = (plan.parent / raw).absolute()
        require(source.is_file() and not source.is_symlink(), f"缺少原文件 {source}")
        web = source.suffix.lower() in (".html", ".htm")
        require(not web or (mode == "web" and case.get("offline") is True), "仅允许已审阅的自包含网页 offline=true")
        require(web or source.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"), "只接受图片或离线 HTML")
        scale = case.get("scale", target.get("scale"))
        require(scale is None or type(scale) in (int, float) and .25 <= scale <= 8, "缩放比例无效")
        group = filename(case["group"])
        state = label(case["state"])
        version = label(target["version"])
        base = dict(name=key, title=title, group=group, platform=platform, version=version,
                    state=state, source=str(source), scale=scale or 1,
                    description=f"{device} · {MODES[mode]} · {case.get('stepsText', state)}")
        if web:
            require("parent" not in case, "网页操作序列配对请先导出成同状态截图")
            base.update(viewports=case["viewports"], states=case["states"])
            require(case["viewports"] and case["states"], "网页需要视口与状态")
            variants = []
            for v in case["viewports"]:
                w, h, ratio = v["width"], v["height"], v.get("scale", scale or 1)
                for s in case["states"]:
                    name = f"{key}-{w}x{h}@{ratio:g}x-{filename(s['name'])}"
                    variants.append((name, ratio, s["name"]))
        else:
            require(not set(case) & {"viewports", "states", "steps"}, "原生截图不执行网页步骤")
            variants = [(key, scale, state)]
        sha = digest(source.read_bytes())
        if "sha256" in case:
            require(sha == case["sha256"].lower(), f"输入摘要变化 {key}")
        for name, ratio, step in variants:
            require(name.casefold() not in specs, f"画框重名 {name}")
            spec = dict(id=name, title=title, group=group, state=step, device=device, version=version,
                        platform=platform, scale=ratio, mode=MODES[mode], sourceHash=sha,
                        frame=f"{group}/{name}.html", parent=case.get("parent", ""), web=web)
            if spec["parent"]:
                old = specs[spec["parent"].casefold()]
                require(old["id"] == spec["parent"] and ratio is not None and
                        all(old[k] == spec[k] for k in ("platform", "device", "state", "scale", "mode")),
                        f"配对条件不同或缩放未知 {name}")
                base["parent"] = old["frame"]
            specs[name.casefold()] = spec
        items.append(base)
    require(0 < len(specs) <= 256, "每卷需 1–256 帧，分卷时保留每组配对")
    return config["title"], items, list(specs.values()), gaps, filename(config.get("boardName", "board"))


def collect(args):
    title, items, frames, gaps, board_name = plan_inputs(args.plan)
    dest = args.out
    require(board_name.lower() not in {"feedback.json", "evidence.json", "report.html", "canvas.html"}, "画布名与交付文件重名")
    dest.mkdir()
    board = dest / board_name
    with tempfile.TemporaryDirectory() as tmp:
        job = Path(tmp) / "capture.json"
        save(job, dict(items=items))
        canvas("capture", job, "--out", board)
    scan = json.loads(canvas("audit", board, "--scan"))
    lookup = {f["id"]: f for f in scan["frames"]}
    require(set(lookup) == {f["frame"] for f in frames}, "采集清单与实际帧不符")
    indexed, seen, duplicates = {}, {}, []
    for row in frames:
        frame = lookup[row["frame"]]
        for k in ("version", "platform", "state"):
            require(frame[k] == row[k], f"采集元数据不一致 {row['id']} {k}")
        require(frame["scale"] == (row["scale"] or 1), "缩放与清单不符")
        row.update(width=frame["width"], height=frame["height"])
        if row["parent"]:
            parent = indexed[row["parent"]]
            require(frame["parents"] == [parent["frame"]] and
                    (parent["width"], parent["height"]) == (row["width"], row["height"]),
                    f"尺寸不匹配 {row['id']}")
        data = (board / row["frame"]).read_bytes()
        row["hash"] = digest(data)
        _, image_hash = extract(data)
        require(row["web"] or image_hash == row["sourceHash"], f"原图已变化 {row['id']}")
        if image_hash in seen:
            duplicates.append([seen[image_hash], row["id"]])
        seen[image_hash] = row["id"]
        indexed[row["id"]] = row
    save(dest / "evidence.json", dict(title=title, boardName=board_name, frames=frames, gaps=gaps,
         duplicates=duplicates, revision=scan["revision"], alerts=scan["issues"]))
    return dict(captured=len(frames), gaps=len(gaps), duplicates=duplicates, alerts=len(scan["issues"]),
                evidence=str(dest / "evidence.json"))


def extract(data):
    hit = re.search(rb'src="(data:image/(?:png|jpeg|webp);base64,([A-Za-z0-9+/=]+))"', data)
    require(hit, "缺少截图原始数据")
    return hit[1].decode("ascii"), digest(base64.b64decode(hit[2], validate=True))


def pins(review, by_id, reviewed):
    notes, used = [], set()
    for f in review["issues"]:
        item, key = f["frame"], filename(f["id"])
        require(item in reviewed and key not in used, f"批注未审或编号重复 {key}")
        used.add(key)
        require(f["severity"] in {"major", "minor", "info"}, "无效级别")
        require(all(type(f[c]) in {int, float} and math.isfinite(f[c]) and 0 <= f[c] <= 1
                    for c in ("x", "y")), "坐标须是 0–1 的比例")
        notes.append(dict(id=key, frame=by_id[item]["frame"], x=f["x"], y=f["y"],
                          severity=f["severity"], text=label(f["text"])))
    return notes


def publish(args):
    root, review = args.folder, read(args.review)
    evidence = read(root / "evidence.json")
    board = root / filename(evidence.get("boardName", "board"))
    frames = evidence["frames"]
    by_id = {f["id"]: f for f in frames}
    ids = {f["frame"]: f["id"] for f in frames}
    reviewed = set(review["reviewed"])
    require(reviewed <= by_id.keys() and len(reviewed) == len(review["reviewed"]), "审图清单有重复或未知编号")
    summary = label(review["summary"])
    for f in frames:
        require(f["frame"] == filename(f["group"]) + "/" + f["id"] + ".html"
                and re.fullmatch(r"[\w][\w .@-]*", f["id"]), "异常画框路径")
        data = (board / f["frame"]).read_bytes()
        require(digest(data) == f["hash"], f"审图后画面已改变 {f['id']}")
        f["image"], _ = extract(data)
        f["reviewed"] = f["id"] in reviewed
    checks = []
    for c in review.get("checks", []):
        require(c["status"] in ("pass", "fail", "blocked", "untested"), "无效测试状态")
        if c["status"] in ("pass", "fail"):
            proof = args.review.parent / label(c["evidence"])
            require(proof.is_file() and proof.stat().st_size, f"缺少操作证据 {proof.name}")
        checks.append(dict(title=label(c["title"]), status=c["status"], detail=label(c["detail"])))
    notes = pins(review, by_id, reviewed)
    require(not (root / "report.html").exists() and not (root / "canvas.html").exists(),
            "保留旧评审。后续反馈用 frametack feedback、track、export")
    current = json.loads(canvas("feedback", board, "--json"))
    # If export was interrupted, only resume the identical annotated revision.
    receipt = root / "annotation-receipt.json"
    marker = dict(revision=current["revision"], review=digest(args.review.read_bytes()))
    if current["revision"] != evidence["revision"]:
        require(receipt.is_file() and read(receipt) == marker, "画布已有外部更改，先核对新反馈")
    with tempfile.TemporaryDirectory() as tmp:
        job = Path(tmp) / "findings.json"
        save(job, notes)
        if current["revision"] == evidence["revision"]:
            result = json.loads(canvas("audit", board, "--revision", current["revision"], "--findings", job))
            if result["revision"] != evidence["revision"]:
                save(receipt, dict(marker, revision=result["revision"]))
        else:
            result = current
    issues = [dict(frame=ids[n["frame"]], id=n["id"], text=n["text"], x=n["x"], y=n["y"],
                   severity=n["issue"]["severity"], stage=n["stage"]) for n in result["issues"]]
    model = dict(title=evidence["title"], summary=summary, frames=frames, issues=issues,
                 gaps=evidence["gaps"], checks=checks)
    # Import the sibling renderer only from this installed skill, even with python -I.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from dashboard import render
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        page = Path(tmp) / "canvas.html"
        canvas("export", board, "--out", page)
        back = json.loads(canvas("feedback", page, "--json"))
        require(all(result[k] == back[k] for k in ["issues", "frames"]), "离线回读不一致")
        render(model, Path(tmp) / "report.html")
        for name in ["canvas.html", "report.html"]:
            with (root / name).open("xb") as dest:
                dest.write((Path(tmp) / name).read_bytes())
    save(root / "feedback.json", back)
    return dict(captured=len(frames), reviewed=len(reviewed), gaps=len(model["gaps"]),
                counts=result["counts"], report=str(root / "report.html"), board=str(board))


def main():
    parser = argparse.ArgumentParser(description="本机应用界面审核 · 采集、覆盖检查与画布交付",
          epilog="示例  review.py collect plan.json run-01   /   review.py publish run-01 review.json")
    subs = parser.add_subparsers(required=True)
    p = subs.add_parser("collect", help="采集已审阅的本地计划，写入全新目录")
    p.add_argument("plan", type=Path)
    p.add_argument("out", type=Path)
    p.set_defaults(run=collect)
    p = subs.add_parser("publish", help="整理已审画面和测试证据，离线生成评审报告与画布")
    p.add_argument("folder", type=Path)
    p.add_argument("review", type=Path)
    p.set_defaults(run=publish)
    args = parser.parse_args()
    try:
        print(json.dumps(args.run(args), ensure_ascii=False))
    except (KeyError, TypeError, ValueError, OSError, ImportError, subprocess.SubprocessError) as e:
        sys.exit(f"界面审核未完成 · {e}")


if __name__ == "__main__":
    main()
