"""Recheck explicit visual findings on a new, revision-bound FrameTack working copy."""
import json
from pathlib import Path
import re
import tempfile

from attachments import local_bytes
from dashboard import render
from review import canvas, digest, extract, filename, findings, label, plan_inputs, read, require, save


def feedback(path):
    return json.loads(canvas('feedback', path, '--json'))


def index(snapshot):
    notes = {(x['frame'], x['id']): x for x in snapshot['issues']}
    require(len(notes) == len(snapshot['issues']), '同一画框的批注编号重复')
    return notes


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


def snapshot(root, dest, evidence, online):
    """Copy exactly the original images and FrameTack state, never unlisted files."""
    board = root / filename(evidence['boardName'])
    require(board.is_dir() and not board.is_symlink(), '工作画布目录无效')
    live = {f['id']: f for f in online['frames']}
    require(set(live) == {f['frame'] for f in evidence['frames']}, '工作画布与台账不匹配')
    dest.mkdir()
    for row in evidence['frames']:
        frame = row['frame']
        require(frame == filename(row['group']) + '/' + row['id'] + '.html' and
                re.fullmatch(r'[\w][\w .@-]*', row['id']), '原画框路径无效')
        data = local_bytes(board, frame)
        require(digest(data) == row['hash'], '原画面已变化，重新取证 · ' + row['id'])
        require(all(live[frame][k] == row[k] for k in ('platform', 'version', 'width', 'height', 'state'))
                and live[frame]['scale'] == (row['scale'] or 1), '原画框条件变化')
        target = dest / frame
        target.parent.mkdir(exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)
        row['imageHash'] = extract(data)[1]
    state = '.html-canvas/state.json'
    if (board / state).exists():
        (dest / state).parent.mkdir()
        (dest / state).write_bytes(local_bytes(board, state))
    require(feedback(dest) == online, '封存时画布发生变化，请重新读取反馈')


def offline_copy(path, plan, original):
    """Compare the returned board as data only. An offline editor can retain the old revision."""
    data = local_bytes(path.parent, path.name, 128 * 1024 * 1024)
    require(digest(data) == plan.get('offlineSha256'), '离线文件摘要不符')
    returned = feedback(path)
    require(digest(path.read_bytes()) == digest(data), '回读时离线副本发生变化')
    tag = b'<script id="canvas-data" type="application/json">'
    payload = data.partition(tag)[2].partition(b'</script>')[0]
    require(payload, '离线画布缺少数据')
    frames = json.loads(payload)['frames']
    require(len(frames) == len(original) and
            {f['id']: digest(f['html'].encode()) for f in frames} == {f['frame']: f['hash'] for f in original},
            '离线副本不属于这批原图')
    return returned


def append_frames(board, items, frames, old, revision):
    # Keep unlike images available for inspection without enabling a direct overlay.
    from PIL import Image
    require(len(items) == len(frames), '每张原图必须对应一个复验帧')
    for item, frame in zip(items, frames):
        before = old[frame['parent']]
        with Image.open(item['source']) as image:
            w, h = image.size
        ratio = frame['scale'] or 1
        frame.update(width=int(w / ratio + .5), height=int(h / ratio + .5))
        if reason := comparison(before, frame):
            frame.update(requestedParent=frame['parent'], parent='', comparisonGap=reason)
            del item['parent']
    with tempfile.TemporaryDirectory() as folder:
        job = Path(folder) / 'next.json'
        save(job, dict(items=items))
        require(feedback(board)['revision'] == revision, '追加前修订冲突')
        canvas('capture', job, '--append', board)
    after = feedback(board)
    listed = {x['id']: x for x in after['frames']}
    for row in frames:
        meta = listed[row['frame']]
        parents = [old[row['parent']]['frame']] if row['parent'] else []
        require(meta['parents'] == parents and
                all(meta[k] == row[k] for k in ('platform', 'version', 'state', 'width', 'height')) and
                meta['scale'] == (row['scale'] or 1), '追加画框与计划不符')
        raw = local_bytes(board, row['frame'])
        require(extract(raw)[1] == row['sourceHash'], '复验原图在采集时变化')
        row.update(width=meta['width'], height=meta['height'], hash=digest(raw), imageHash=row['sourceHash'])
    return json.loads(canvas('audit', board, '--revision', after['revision'], '--scan'))


def track(board, current, changes):
    if not changes:
        return current
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'changes.json'
        save(path, changes)
        latest = feedback(board)
        require(latest['revision'] == current['revision'], '提交复验前修订冲突')
        return json.loads(canvas('track', board, '--revision', latest['revision'], '--changes', path))


def offline_acceptance(base, online, offline):
    if not base or base != online or not offline or base['stage'] != 'open' or offline['stage'] != 'accepted':
        return False
    if any(base[k] != offline[k] for k in ('frame', 'id', 'text', 'x', 'y')):
        return False
    history = offline.get('issue', {}).get('history', [])
    return history[:-1] == base.get('issue', {}).get('history', [{'stage': 'open'}])


def decisions(plan, old, new, base, online, offline, current, apply):
    """A user decision on one channel never overrides a different decision on the other."""
    previous, now = index(base), index(online)
    returned = index(offline) if offline else previous
    def statuses(snapshot):
        return {f['id']: f['status'] for f in snapshot['frames']}
    source_status, live_status = statuses(base), statuses(online)
    offline_status = statuses(offline) if offline else source_status
    disputed = {frame for frame, original in source_status.items()
                if len({original, live_status.get(frame), offline_status.get(frame)}) == 3}
    conflicts = {key for key in set(previous) | set(now) | set(returned)
                 if returned.get(key) != previous.get(key) and returned.get(key) != now.get(key)}
    alerts = {note['frame'] for note in current['issues'] if note.get('issue', {}).get('source') == 'scan'}
    reviewed = set(plan.get('reviewed', []))
    require(reviewed <= new.keys(), '复验审图清单含未知新帧')
    rows, changes, seen = [], [], set()
    for event in plan.get('events', []):
        frame, uid = old[event['frame']]['frame'], label(event['id'])
        key = (frame, uid)
        require(key in now and key not in seen, '批注不存在或复验事件重复')
        seen.add(key)
        note = now[key]
        stage = note['stage']
        verdict = event['result']
        require(verdict in ('pass', 'fail', 'pending'), '复验结果应为 pass、fail 或 pending')
        comment = label(event['comment'])
        require(len(comment) <= 1500, '复验说明过长')
        after = new.get(event.get('after'))
        row = dict(frame=frame, id=uid, before=stage, stage=stage, result=verdict,
                   comment=comment, after=after['frame'] if after else '')
        rows.append(row)
        if frame in disputed:
            row['reason'] = '画框方案决定冲突，请核对两份反馈'
            continue
        if (apply and key in conflicts and event.get('useOfflineDecision') is True
                and offline_acceptance(previous.get(key), note, returned.get(key))):
            changes.append(dict(frame=frame, id=uid, stage='accepted', comment='核对用户离线副本中的采纳决定'))
            stage = row['stage'] = 'accepted'
            conflicts.remove(key)
        if key in conflicts:
            row['reason'] = '离线决定与工作画布不一致，请核对两份反馈后再提交'
        elif note.get('stale') or stage == 'stale':
            row['reason'] = '证据已过期，请重新取证'
        elif stage not in ('accepted', 'ready'):
            row['reason'] = '未处于已采纳或待复核状态'
        elif after and after.get('requestedParent') == event['frame']:
            row['reason'] = after['comparisonGap']
        elif not after or after['parent'] != event['frame']:
            row['reason'] = '缺少与原批注配对的新画框'
        elif not apply:
            row['reason'] = '仅预览，未授权记录复验'
        else:
            if stage == 'accepted':
                changes.append(dict(frame=frame, id=uid, stage='ready', comment='已取得新构建，等待复验'))
                row['stage'] = 'ready'
            if verdict == 'pending' or after['id'] not in reviewed:
                row['reason'] = '尚未完成实图复验'
            elif verdict == 'pass' and (after['frame'] in alerts or
                                        after['imageHash'] == old[event['frame']]['imageHash']):
                row['reason'] = '新画框存在采集告警或原图重复，需补充独立证据'
            else:
                row['stage'] = 'verified' if verdict == 'pass' else 'open'
                changes.append(dict(frame=frame, id=uid, stage=row['stage'], evidence=after['frame'], comment=comment))
    for frame, uid in sorted(conflicts):
        if (frame, uid) not in seen:
            rows.append(dict(frame=frame, id=uid, reason='离线反馈需单独核对'))
    for row in rows:
        key = row['frame'], row['id']
        row['online'] = now.get(key, {}).get('stage')
        if offline:
            row['offline'] = returned.get(key, {}).get('stage')
    for frame in sorted(disputed):
        rows.append(dict(frame=frame, id='画框方案', reason='画框方案决定冲突，请核对两份反馈',
                         online=live_status.get(frame), offline=offline_status.get(frame)))
    return rows, changes


def recheck(args):
    root, out = args.folder.resolve(), args.out.resolve()
    require(root != out and root not in out.parents and not out.exists(), '使用原评审目录之外的全新目录')
    plan = read(args.request)
    evidence = read(root / 'evidence.json')
    base = read(root / 'feedback.json')
    source = root / filename(evidence['boardName'])
    online = feedback(source)
    require(online['revision'] == plan['revision'], '画布修订已变化，先重新读取反馈')
    old = {f['id']: f for f in evidence['frames']}
    offline = offline_copy(args.offline, plan, old.values()) if args.offline else None
    require(offline or not plan.get('offlineSha256'), '请提供对应的离线副本')
    items, frames, gaps = [], [], []
    if plan.get('cases'):
        _, items, frames, gaps, _ = plan_inputs(args.request, previous=old)
    require(len(old) + len(frames) <= 256, '画框数量超过限制')
    require(not ({k.casefold() for k in old} & {f['id'].casefold() for f in frames}), '新旧场景 ID 重复')
    out.mkdir()
    board = out / source.name
    snapshot(root, board, evidence, online)
    save(out / 'online.json', online)
    if offline:
        save(out / 'offline.json', offline)
    current = append_frames(board, items, frames, old, online['revision']) if items else online
    rows, changes = decisions(plan, old, {r['id']: r for r in frames}, base, online, offline, current, args.apply)
    result = track(board, current, changes)
    require(feedback(source)['revision'] == online['revision'], '原画布在复验时发生变化，请重新核对')
    live = index(result)
    for row in rows:
        note = live.get((row['frame'], row['id']))
        if 'stage' in row:
            require(note and row['stage'] == note['stage'], '复验后状态不符')
    canvas('export', board, '--out', out / 'canvas.html')
    back = feedback(out / 'canvas.html')
    require(all(back[k] == result[k] for k in ('revision', 'issues', 'frames')), '复验画布回读不一致')
    save(out / 'feedback.json', back)
    all_frames = [*old.values(), *frames]
    ids = {f['frame']: f['id'] for f in all_frames}
    issues, alerts = findings(result, ids, {})
    pairs, seen = [], {}
    for frame in all_frames:
        h = frame['imageHash']
        if h in seen:
            pairs.append([seen[h], frame['id']])
        seen[h] = frame['id']
    audit = dict(sourceRevision=online['revision'], revision=result['revision'], rows=rows,
                 offlineSha256=plan.get('offlineSha256'),
                 builds={f['id']: f.get('build') for f in all_frames})
    save(out / 'recheck.json', audit)
    save(out / 'evidence.json', dict(title=evidence['title'], boardName=board.name, frames=all_frames,
         gaps=evidence['gaps'] + gaps, duplicates=pairs, revision=result['revision'],
         alerts=[n for n in result['issues'] if n.get('issue', {}).get('source') == 'scan']))
    for f in all_frames:
        data = local_bytes(board, f['frame'])
        require(digest(data) == f['hash'], '复验画框摘要变化')
        f.update(image=extract(data)[0], reviewed=f['id'] in plan.get('reviewed', []))
    render(dict(title=evidence['title'], summary='视觉复验快照。功能结果需对新构建另行验证。',
                frames=all_frames, issues=issues, alerts=alerts, recheck=audit, checks=[],
                duplicates=[dict(pair=pair, status='pending') for pair in pairs], gaps=evidence['gaps'] + gaps),
           out / 'report.html')
    return dict(report=str(out / 'report.html'), revision=result['revision'], events=len(changes),
                pending=sum('reason' in row for row in rows))
