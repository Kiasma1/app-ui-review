"""Read one explicitly selected, closed foreground session. Never invoke a capture tool."""
from hashlib import sha256
import json
from pathlib import Path
import re

if __package__:
    from .attachments import inspect_file, local_bytes
    from .import_qa import frame_bindings, keyed, load, matches, require, summary, text
else:
    from attachments import inspect_file, local_bytes
    from import_qa import frame_bindings, keyed, load, matches, require, summary, text

SOURCE = 'foreground-qa/review-v1'
STATUSES = ('pass', 'fail', 'flaky', 'blocked', 'untested')
CONTROL = {'session.json', 'end.json', 'checks.json', 'events.jsonl', 'review-index.json',
           'knowledge-start.json', 'knowledge-summary.json'}


def displayable(value):
    return text(value) and summary(value) == value and not re.search(r'[\ud800-\udfff\u202a-\u202e\u2066-\u2069]', value)


def identifier(value):
    # Unlike project/build (given explicitly by the operator), these come from run files.
    return text(value) and re.fullmatch(r'\w[\w.-]{0,127}', value)


def package(root, project, build, request):
    require(root and displayable(project) and displayable(build), '请显式指定 --foreground-dir、--project 和 --build')
    require(matches(request, source=SOURCE) and identifier(request.get('runId')), '前台来源或轮次无效')
    root = Path(root)
    require(root.is_absolute() and not str(root).startswith(('//', '\\\\')) and root.is_dir()
            and not root.is_symlink() and root.resolve(strict=True) == root, '请指定未重定向的本机运行目录绝对路径')
    header = dict(project=project, build=build, runId=request['runId'])
    index, digest = load(root, 'review-index.json')
    require(root.name == header['runId'] and digest == request.get('sha256')
            and matches(index, source=SOURCE, **header), '前台索引摘要、项目、构建或轮次不符')
    files = index.get('files')
    require(isinstance(files, dict), '前台索引缺少文件摘要')

    def verified(name):
        doc, actual = load(root, name)
        require(actual == files.get(name), '前台会话、停止回执或检查清单已变化')
        return doc

    start, end, checks = (verified(name) for name in ('session.json', 'end.json', 'checks.json'))
    count = start.get('registered')
    require(matches(checks, **header) and type(count) is int and 1 <= count <= 8 and
            matches(start, run=root.name, synthetic=False) and end.get('camera_closed') is True and
            matches(end.get('state'), state='stopped', run=root.name, synthetic=False, registered=count),
            '未核实前台目标、构建、轮次、停止状态或采集关闭')
    rows, proofs = keyed(checks.get('checks'), '前台检查'), keyed(index.get('entries'), '前台索引')
    require(rows and rows.keys() == proofs.keys() and all(identifier(key) for key in rows),
            '前台清单与索引用例不一致或编号不合规')
    return header, rows, proofs, files


def note_counts(root, expected):
    raw = local_bytes(root, 'events.jsonl')
    require(sha256(raw).hexdigest() == expected, '前台事件摘要变化')
    counts = dict(user=0, ai=0, retest=0, confirmed=0)
    for line in raw.decode('utf-8-sig').split('\n'):
        if not line.strip():
            continue
        event = json.loads(line)
        require(isinstance(event, dict) and text(event.get('type')), '无效事件')
        if event['type'] == 'note':
            detail = event.get('detail')
            require(isinstance(detail, dict) and text(detail.get('text')) and
                    detail.get('source') in counts, '无效笔记')
            counts[detail['source']] += 1
    return counts


def attachment(root, row, proof):
    name = row.get('evidence')
    expected = proof.get('sha256')
    require(text(name) and text(expected) and re.fullmatch('[0-9a-f]{64}', expected), '缺少封存的前台附件')
    name = name.replace('\\', '/')
    parts = name.split('/')
    require(name.lower() not in CONTROL and re.search(r'\.(png|jpe?g|webp|txt|log|jsonl?)$', name, re.I)
            and not re.match(r'review-.*\.jpg$', parts[-1], re.I)
            and all(p and not p.startswith(('.', ' ')) and not p.endswith(('.', ' '))
                    and not re.search(r'[\x00-\x1f\x7f<>:"|?*%#\u202a-\u202e\u2066-\u2069]', p)
                    and not re.match(r'^(con|prn|aux|nul|com\d|lpt\d)(\.|$)', p, re.I) for p in parts),
            '前台附件路径或格式不合规')
    return inspect_file(root, name, expected)


def check_row(root, header, row, proof, include_text):
    status = row.get('status')
    source = row.get('source')
    title = {'ai': 'AI 观察', 'retest': '独立复测', 'user': '用户反馈', 'confirmed': '签认记录'}
    reported = status if status in STATUSES else 'pending'
    result = dict(header, source=SOURCE, caseId=row['id'], reportedStatus=reported, status=reported,
                  title=title.get(source, '本轮检查') if text(source) else '本轮检查')
    actual = row.get('actual', row.get('observed'))
    if include_text:
        for key, value in (('expected', row.get('expect')), ('actual', actual)):
            if displayable(value):
                result[key] = value
    problems = []
    if reported == 'pending':
        problems.append('前台状态无效')
    if source not in (None, 'ai', 'retest') and reported in ('pass', 'fail', 'flaky'):
        result['status'] = 'pending'
        problems.append('反馈、签认或未知来源不能代替实测')
    if not text(row.get('expect')) or (reported in ('pass', 'fail', 'flaky') and not text(actual)):
        problems.append('缺少预期或实际观察')
    try:
        digest = attachment(root, row, proof)
        result.update(sha256=digest, evidenceId=digest[:16])
    except (OSError, RuntimeError, ValueError, TypeError, OverflowError):
        problems.append('附件缺失、变化或不可验证')
    if problems:
        result['proofGap'] = '，'.join(problems)
        if result['status'] == 'pass':
            result['status'] = 'pending'
    return result


def import_run(root, project, build, foreground, frames, include_text=False):
    result = dict(checks=[], gaps=[])

    def gap(reason, cid='前台检查'):
        result['gaps'].append(dict(id=cid, title=SOURCE, reason=reason))

    try:
        header, rows, proofs, files = package(root, project, build, foreground)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        gap(str(error) if type(error) is ValueError else '前台运行包不可读')
        return result
    if 'events.jsonl' in files:
        try:
            result['notes'] = note_counts(root, files['events.jsonl'])
        except (OSError, RuntimeError, TypeError, ValueError):
            gap('前台事件缺失、变化或格式无效，未统计笔记')
    bindings = frame_bindings(foreground, rows, frames, build, gap)
    for cid, row in rows.items():
        check = check_row(root, header, row, proofs[cid], include_text)
        if check.get('proofGap'):
            gap(check['proofGap'], cid)
        if bindings.get(cid):
            check['frameId'] = bindings[cid]
        result['checks'].append(check)
    return result
