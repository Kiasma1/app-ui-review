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

# Resolve installed sibling modules even under python -I.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from attachments import inspect_file
from dashboard import render

MODES = {"guest": "专属来宾桌面", "hidden": "隐藏桌面", "offscreen": "离屏渲染", "emulator": "隔离模拟器",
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


def comparison(before, after):
    fields = ('platform', 'device', 'theme', 'font', 'input', 'state', 'mode', 'width', 'height', 'scale')
    different = [k for k in fields if not before.get(k) or before[k] != after.get(k)]
    if different:
        return '条件缺失或不符 · ' + '、'.join(different)
    if not all(re.fullmatch('[0-9a-f]{64}', f.get('build', '')) for f in (before, after)):
        return '缺构建 SHA-256'
    if before['build'] == after['build']:
        return '构建未变化'
    return ''


def plan_inputs(plan, previous=None):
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
        modes = {"Windows": {"guest", "hidden", "offscreen"}, "iOS": {"device", "emulator", "offscreen"},
                 "Android": {"device", "emulator", "offscreen"}, "Web": {"guest", "web"}}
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
                    variants.append((name, v.get("scale", scale), s["name"]))
        else:
            require(not set(case) & {"viewports", "states", "steps"}, "原生截图不执行网页步骤")
            variants = [(key, scale, state)]
        sha = digest(source.read_bytes())
        if "sha256" in case:
            require(sha == case["sha256"].lower(), f"输入摘要变化 {key}")
        for name, ratio, step in variants:
            require(name.casefold() not in specs, f"画框重名 {name}")
            spec = dict(id=name, caseId=key, title=title, group=group, state=step, device=device, version=version,
                        platform=platform, scale=ratio, mode=MODES[mode], sourceHash=sha,
                        frame=f"{group}/{name}.html", parent=case.get("parent", ""), web=web)
            if "project" in config:
                spec["project"] = label(config["project"])
            for field in ("build", "theme", "font", "input"):
                if field in case or field in target:
                    spec[field] = label(case.get(field, target.get(field)))
            if previous is not None:
                require(not web and spec["parent"] in previous, "复验需要对应旧帧的原图")
                base["parent"] = previous[spec["parent"]]["frame"]
            elif spec["parent"]:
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
            row["comparisonGap"] = comparison(parent, row)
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


def check_record(root, check, frames=()):
    """A missing proof must never promote a pass or erase a reported failure."""
    reported = check["status"]
    require(reported in ("pass", "fail", "blocked", "untested", "pending"), "无效测试状态")
    source = check.get("source", "manual")
    require(source in ("manual", "ui-qa"), "行为记录来源仅支持 manual 或 ui-qa")
    record = dict(title=label(check["title"]), status=reported, reportedStatus=reported,
                  detail=label(check["detail"]), source=source)
    for k in ("caseId", "evidenceId", "expected", "actual", "project", "build", "runId", "frameId"):
        if k in check:
            record[k] = filename(check[k]) if k in ("caseId", "evidenceId", "frameId") else label(check[k])
    if reported in ("pass", "fail"):
        try:
            if source == "ui-qa":
                require(all(k in record for k in ("project", "build", "runId")), "缺少项目、构建或轮次")
                require(check.get("sha256"), "缺少交接时的附件摘要")
                targets = {(f.get("project"), f.get("build", f.get("version"))) for f in frames
                           if "frameId" not in record or f["id"] == record["frameId"]}
                require(targets == {(record["project"], record["build"])},
                        "项目、构建或画面不符或不唯一，保留原报，当前版本待核")
            sha = inspect_file(root, check.get("evidence"), check.get("sha256"))
            record["sha256"] = sha
            record.setdefault("evidenceId", sha[:16])
            if not all(k in record for k in ("caseId", "expected", "actual")):
                raise ValueError("缺少用例编号、预期或实际观察")
        except ValueError as error:
            record["proofGap"] = str(error)
            if reported == "pass":
                record["status"] = "pending"
    return record


def comparison_gaps(checks, frames):
    """Compare all proven observations, including manual-only pairs, without changing verdicts."""
    by_frame = {f["id"]: f for f in frames}
    by_case = {}
    for row in checks:
        if row.get("caseId"):
            by_case.setdefault(row["caseId"], []).append(row)

    for cid, rows in by_case.items():
        outcomes = set()
        contexts = {}
        for row in rows:
            if row.get("proofGap") or row["status"] not in ("pass", "fail"):
                continue
            outcomes.add(row["status"])
            frame = by_frame.get(row.get("frameId"))
            if (not frame or not frame.get("state") or not row.get("project")
                    or frame.get("project", row["project"]) != row["project"] or not row.get("build")
                    or row["build"] != frame.get("build", frame.get("version"))):
                continue
            key = (row["project"], row["build"], frame["id"])
            contexts.setdefault(key, set()).add(row["status"])
        if any(r.get("proofGap") or r["status"] in ("pending", "untested", "blocked", "flaky")
               for r in rows if r["source"] in ("ui-qa", "manual")):
            yield dict(id=cid, title="行为证据不足", reason="保留原报，待核、缺证、未测或受阻记录不参与结果比较")
        if len(outcomes) == 2:
            if any(len(statuses) == 2 for statuses in contexts.values()):
                yield dict(id=cid, title="行为结果不一致", reason="同一项目、构建和画面出现通过与失败，需按原条件补测")
            else:
                yield dict(id=cid, title="行为条件待核", reason="项目、构建或关联画面不同或缺失，请先核对测试条件")


def duplicate_reviews(review, evidence):
    pairs = {tuple(pair): dict(pair=pair, status="pending") for pair in evidence["duplicates"]}
    seen = set()
    for row in review.get("duplicates", []):
        pair = tuple(row["pair"])
        require(pair in pairs and pair not in seen, "重复对未知或已标注")
        seen.add(pair)
        status = row["status"]
        require(status in ("pending", "expected", "wrong"), "无效重复对状态")
        pairs[pair]["status"] = status
        if status != "pending" or "reason" in row:
            pairs[pair]["reason"] = label(row["reason"])
    return list(pairs.values())


def pins(review, by_id, reviewed, alerts):
    notes, used, links = [], set(), {}
    scans = {(r["frame"], r["id"]) for r in alerts}
    for f in review["issues"]:
        item, key = f["frame"], filename(f["id"])
        require(item in reviewed, f"批注未审 {key}")
        frame = by_id[item]["frame"]
        require((frame, key) not in used | scans, f"编号重复 {key}")
        used.add((frame, key))
        if "alertId" in f:
            alert = filename(f["alertId"])
            require((frame, alert) in scans, "采集告警与画框不符")
            links[frame, key] = alert
        require(f["severity"] in {"major", "minor", "info"}, "无效级别")
        require(all(type(f[c]) in {int, float} and math.isfinite(f[c]) and 0 <= f[c] <= 1
                    for c in ("x", "y")), "坐标须是 0–1 的比例")
        notes.append(dict(id=key, frame=by_id[item]["frame"], x=f["x"], y=f["y"],
                          severity=f["severity"], text=label(f["text"])))
    return notes, links


def findings(result, ids, links):
    # FrameTack includes scan notes in feedback. Read each note once per board and frame.
    issues, alerts, seen = [], [], set()
    for note in result["issues"]:
        key = (note["frame"], note["id"])
        if key in seen:
            continue
        seen.add(key)
        meta = note.get("issue", {})
        source = meta.get("source", "human")
        row = dict(frame=ids[note["frame"]], id=note["id"], text=note["text"], x=note["x"], y=note["y"],
                   source=source, severity=meta.get("severity", "minor"), stage=note["stage"])
        if key in links:
            row["alertId"] = links[key]
        if source == "scan":
            alerts.append(row)
        else:
            issues.append(row)
    return issues, alerts


OUTPUTS = ("canvas.html", "report.html", "feedback.json")


def move_exclusive(src, dest):
    # Windows rename refuses existing paths, including on volumes without hard links.
    if os.name == "nt":
        os.rename(src, dest)
    else:
        os.link(src, dest)
        src.unlink()


def deliver(root, staged, pending, marker):
    """Publish complete files exclusively. A retry must reproduce the same bytes."""
    outputs = {name: digest((staged / name).read_bytes()) for name in OUTPUTS}
    marker = dict(marker, outputs=outputs)
    if pending.exists():
        require(read(pending) == marker, "待交付版本已变化，保留上次输出")
    else:
        save(staged / pending.name, marker)
        move_exclusive(staged / pending.name, pending)
    missing = []
    for name in OUTPUTS:
        dest = root / name
        if os.path.lexists(dest):
            require(not dest.is_symlink() and dest.is_file() and digest(dest.read_bytes()) == outputs[name],
                    f"已交付文件已变化，保留原件 {name}")
        else:
            missing.append(name)
    for name in missing:
        move_exclusive(staged / name, root / name)
    pending.unlink()


def publish(args):
    root, raw_review = args.folder, args.review.read_bytes()
    review = json.loads(raw_review.decode("utf-8-sig"))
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
    duplicates = duplicate_reviews(review, evidence)
    gaps = list(evidence["gaps"])
    for d in duplicates:
        if d["status"] == "wrong":
            target = d["pair"][1]
            gaps.append(dict(id=target, title=by_id[target]["title"], reason="误采，需重采 · " + d["reason"]))
    qa_dir, project, build = [getattr(args, name, None) for name in ("qa_dir", "project", "build")]
    foreground_dir = getattr(args, "foreground_dir", None)
    include_text = getattr(args, "foreground_text", False)
    has_foreground = "foreground" in review or foreground_dir is not None or include_text
    wrong = {d["pair"][1] for d in duplicates if d["status"] == "wrong"}
    eligible = [f for f in frames if f["id"] not in wrong]

    checks = [check_record(args.review.parent, c, eligible) for c in review.get("checks", [])]

    handoff = getattr(args, "ui_qa", None)
    if handoff:
        raw_handoff = handoff.read_bytes()
        packet = json.loads(raw_handoff.decode("utf-8-sig"))
        rows = packet.get("checks") if isinstance(packet, dict) else None
        require(isinstance(rows, list) and rows and all(isinstance(r, dict) and r.get("source") == "ui-qa"
                                                        for r in rows), "需要已复核的 UI QA 交接记录")
        checks.extend(check_record(handoff.parent, c, eligible) for c in rows)

    def append_run(run):
        gaps.extend(run["gaps"])
        checks.extend(run["checks"])

    if "qa" in review or qa_dir is not None or (not has_foreground and (project or build)):
        from import_qa import import_run
        append_run(import_run(qa_dir, project, build, review.get("qa"), eligible))
    foreground_notes = None
    if has_foreground:
        from import_foreground import import_run as import_foreground
        foreground = import_foreground(foreground_dir, project, build, review.get("foreground"), eligible, include_text)
        append_run(foreground)
        foreground_notes = foreground.get("notes")
    gaps.extend(comparison_gaps(checks, eligible))
    notes, links = pins(review, by_id, reviewed, evidence["alerts"])
    pending = root / ".publish-pending.json"
    resume = os.path.lexists(pending)
    if resume:
        require(pending.is_file() and not pending.is_symlink(), "待交付回执无效")
    else:
        require(not any(os.path.lexists(root / name) for name in OUTPUTS),
                "保留旧评审。后续反馈用 frametack feedback、track、export")
    current = json.loads(canvas("feedback", board, "--json"))
    # If export was interrupted, only resume the identical annotated revision.
    receipt = root / "annotation-receipt.json"
    marker = dict(revision=current["revision"], review=digest(raw_review))
    if handoff:
        marker["uiQa"] = digest(raw_handoff)
    if resume:
        prior = read(pending)
        require(isinstance(prior, dict) and prior.get("uiQa") == marker.get("uiQa")
                and all(prior.get(k) == v for k, v in marker.items()),
                "待交付的修订或评审已变化，保留原件")
    if current["revision"] != evidence["revision"]:
        require(receipt.is_file() and read(receipt) == marker, "画布已有外部更改，先核对新反馈")
    with tempfile.TemporaryDirectory() as tmp:
        job = Path(tmp) / "findings.json"
        save(job, notes)
        if current["revision"] == evidence["revision"] and not resume:
            result = json.loads(canvas("audit", board, "--revision", current["revision"], "--findings", job))
            if result["revision"] != evidence["revision"]:
                save(receipt, dict(marker, revision=result["revision"]))
        else:
            result = current
    issues, alerts = findings(result, ids, links)
    model = dict(title=evidence["title"], summary=summary, frames=frames, issues=issues,
                 boardName=board.name, revision=result["revision"], alerts=alerts,
                 gaps=gaps, checks=checks, duplicates=duplicates)
    if foreground_notes is not None:
        model["foregroundNotes"] = foreground_notes
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        page = Path(tmp) / "canvas.html"
        canvas("export", board, "--out", page)
        back = json.loads(canvas("feedback", page, "--json"))
        require(all(result[k] == back[k] for k in ["revision", "issues", "frames"]), "离线回读不一致")
        render(model, Path(tmp) / "report.html")
        save(Path(tmp) / "feedback.json", back)
        deliver(root, Path(tmp), pending, dict(marker, revision=result["revision"]))
    return dict(captured=len(frames), reviewed=len(reviewed), gaps=len(model["gaps"]),
                alerts=len(alerts), findings=len(issues), duplicates=len(duplicates),
                counts=result["counts"], report=str(root / "report.html"), board=str(board))


def run_recheck(args):
    from recheck import recheck
    return recheck(args)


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
    p.add_argument("--ui-qa", type=Path, help="导入 ui-qa 的已复核 checks，附件相对交接文件")
    p.add_argument("--qa-dir", type=Path, help="仅导入历史 regression-v1 项目回归包，新的 ui-qa 记录用 --ui-qa")
    p.add_argument("--foreground-dir", type=Path, help="仅导入历史 review-v1 前台会话，填写已结束的本机目录绝对路径")
    p.add_argument("--foreground-text", action="store_true", help="仅在已脱敏后附上前台预期和观察短文本")
    p.add_argument("--project", help="本次评审预期项目")
    p.add_argument("--build", help="本次评审预期构建指纹")
    p.set_defaults(run=publish)
    p = subs.add_parser("recheck", help="在新目录复验工作画布与离线反馈，保留原版本")
    p.add_argument("folder", type=Path)
    p.add_argument("request", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--offline", type=Path, help="用户另存的离线反馈文件")
    p.add_argument("--apply", action="store_true", help="已核对修复授权和实测结果，在新画布记录复验事件")
    p.set_defaults(run=run_recheck)
    args = parser.parse_args()
    try:
        print(json.dumps(args.run(args), ensure_ascii=False))
    except (KeyError, TypeError, ValueError, OSError, ImportError, subprocess.SubprocessError) as e:
        sys.exit(f"界面审核未完成 · {e}")


if __name__ == "__main__":
    main()
