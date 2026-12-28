"""Read an explicitly selected legacy regression-v1 bundle. Never run a project adapter."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

if __package__:
    from .attachments import local_bytes
else:
    from attachments import local_bytes

SOURCE = 'background-qa/regression-v1'
OBSERVED = ('pass', 'fail', 'pending', 'blocked')
OUTCOMES = (*OBSERVED, 'flaky', 'untested')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def summary(value):
    """Only short, single-line descriptions belong in the portable report."""
    if not text(value):
        return ''
    if len(value) > 500 or re.search(r'[\x00-\x1f]|[A-Za-z]:[\\/]|\\\\|(?:^|\s)/\S+', value):
        return '说明已省略，请在本地核对原记录'
    return value


def load(root, name):
    try:
        raw = local_bytes(root, name)
        data = json.loads(raw.decode('utf-8-sig'))
    except (OSError, RuntimeError, ValueError) as error:
        raise ValueError('缺少可读的本地 JSON 文件或文件格式不符') from error
    require(isinstance(data, dict), 'JSON 内容应为对象')
    return data, hashlib.sha256(raw).hexdigest()


def matches(item, **fields):
    return isinstance(item, dict) and all(type(value) is type(item.get(k)) and item[k] == value
                                          for k, value in fields.items())


def keyed(items, name):
    require(isinstance(items, list), name + '缺少列表')
    result = {}
    for row in items:
        require(isinstance(row, dict) and text(row.get('id')) and row['id'] not in result, name + '编号缺失或重复')
        result[row['id']] = row
    return result


def package(root, project, build, qa):
    require(root and text(project) and text(build), '请显式指定 --qa-dir、--project 和 --build')
    require(matches(qa, source=SOURCE) and text(qa.get('runId')), '请指定正式回归来源和运行编号')
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), '运行目录无效')
    index, _ = load(root, 'proof-index.json')
    run, run_hash = load(root, 'run.json')
    suite, suite_hash = load(root, 'suite.snapshot.json')
    header = dict(project=project, build=build, runId=qa['runId'], suiteHash=suite_hash)
    require(matches(index, schema=1, runFileSha256=run_hash, **header), '索引中的运行摘要、清单或身份不符')
    require(matches(run, schema=1, project=project, build=build, id=qa['runId'], suiteHash=suite_hash)
            and not run.get('scope') and matches(suite, project=project), '项目、构建、清单或轮次不符')
    cases = keyed(suite.get('cases'), '清单')
    require(matches(run.get('audit'), ok=True, project=project, cases=len(cases))
            and matches(run.get('artifacts'), ok=True, after=[]) and run.get('drift') == [],
            '构建、覆盖审计或执行前后指纹未核实')
    rows = keyed(run.get('rows'), '回归')
    plan = run.get('plan')
    ids = plan.get('ids') if isinstance(plan, dict) else None
    require(isinstance(ids, list) and all(text(i) for i in ids) and len(ids) == len(set(ids))
            and set(ids) <= cases.keys() and rows.keys() <= cases.keys(), '本轮入选清单或用例编号异常')
    sealed = None
    if 'proofs' in run:
        proofs = run['proofs'] if isinstance(run['proofs'], dict) else {}
        sealed = proof_entries(proofs.get('entries'))
        for key in proof_entries(proofs.get('gaps')):
            sealed.pop(key, None)
    return header, cases, rows, set(ids), proof_entries(index.get('entries')), sealed


def proof_entries(entries):
    """Only one unambiguous attachment can support an attempt."""
    result = {}
    for item in entries if isinstance(entries, list) else []:
        if isinstance(item, dict) and text(item.get('caseId')) and type(item.get('attemptIndex')) is int:
            key = item['caseId'], item['attemptIndex']
            result[key] = None if key in result else item
    return result


def combine(states):
    # Mirror regression.mjs: a later pass cannot erase a failure.
    values = set(states)
    if not values:
        return 'untested'
    if len(values) == 1:
        return values.pop()
    if 'fail' in values:
        return 'flaky' if 'pass' in values else 'fail'
    return 'blocked' if 'blocked' in values else 'pending'


def manual_evidence(row, i, header, attempt, entry, data):
    records = row.get('manual')
    require(isinstance(records, list) and len(records) == len(row['attempts']) and isinstance(records[i], dict),
            '缺少对应人工记录')
    record = records[i]
    require(all(text(record.get(k)) for k in ('tester', 'device', 'time')), '缺少实测者、设备或时间')
    try:
        require(len(record['time']) == 24, '人工记录时间格式不符')
        datetime.strptime(record['time'], '%Y-%m-%dT%H:%M:%S.%fZ')
    except ValueError:
        raise ValueError('人工记录时间格式不符') from None
    expected = dict(project=header['project'], build=header['build'], runId=header['runId'],
                    caseId=row['id'], oracle=row['oracle'], status=attempt['status'], actual=entry['actual'],
                    tester=record['tester'], device=record['device'], time=record['time'])
    ref = dict(type='json', path=entry['path'], sha256=entry['sha256'])
    require(attempt['reason'] == entry['actual'] and record == dict(expected, evidence=ref)
            and matches(data, **expected), '人工记录和观察附件不一致')


def observation(root, header, case, row, i, attempt, entry):
    key = dict(caseId=row['id'], attemptIndex=i, oracle=row['oracle'])
    name = attempt.get('evidence')
    require(text(name) and name.endswith('.json') and not re.search(r'[\\:\x00-\x1f]', name)
            and all(p and not p.endswith(('.', ' ')) for p in name.split('/')), '无效的附件相对路径')
    require(matches(entry, **key, path=name, mediaType='application/json')
            and text(entry.get('actual')), '无匹配的附件、观察或断言版本')
    data, digest = load(root, name)
    require(digest == entry.get('sha256'), '附件摘要不符')
    if case['driver'] == 'manual':
        manual_evidence(row, i, header, attempt, entry, data)
    else:
        require(matches(data, **header, **key, expected=case['expect'], actual=entry['actual'])
                and data.get('status', attempt['status']) == attempt['status'], '观察与用例、断言或尝试不符')
    return dict(actual=summary(entry['actual']), evidenceId=digest[:16], sha256=digest)


def check_case(root, header, case, row, selected, entries, sealed):
    cid = case['id']
    original = row.get('status')
    result = dict(source=SOURCE, runId=summary(header['runId']), build=summary(header['build']),
                  project=summary(header['project']),
                  caseId=summary(cid), title=summary(case.get('title')) or '回归用例',
                  expected=summary(case.get('expect')), manual=case.get('driver') == 'manual',
                  reportedStatus=original if original in OUTCOMES else 'pending', attempts=[])
    problems = []
    attempts = row.get('attempts')
    if not row or row.get('selected') is not selected or not isinstance(attempts, list):
        problems.append('缺少本轮记录或选例不一致')
    if not selected or not isinstance(attempts, list) or not attempts:
        result.update(status='untested', detail='本轮未选' if not selected else '没有实测记录')
        if attempts or original != 'untested':
            problems.append('未测项含冲突结论')
    else:
        oracle = row.get('oracle')
        if not text(oracle) or not re.fullmatch('[0-9a-f]{64}', oracle):
            problems.append('断言版本无效')
        else:
            result['oracle'] = oracle
        if not result['expected'] or not text(case.get('driver')):
            problems.append('清单缺少预期或驱动')
        if not result['manual'] and (len(attempts) > 3 or 'manual' in row):
            problems.append('自动执行记录格式不符')
        for i, a in enumerate(attempts):
            attempt = a if isinstance(a, dict) else {}
            status = attempt.get('status')
            current = dict(attemptIndex=i, status=status if status in OBSERVED else 'blocked',
                           reason=summary(attempt.get('reason')))
            result['attempts'].append(current)
            try:
                require(status in OBSERVED and current['reason'], '缺少有效状态或原因')
                if status in ('pass', 'fail'):
                    key = cid, i
                    entry = entries.get(key)
                    require(entry is not None, '缺少唯一的证据索引')
                    require(sealed is None or sealed.get(key) == entry, '附件与封存记录不一致')
                    current.update(observation(root, header, case, row, i, attempt, entry))
            except (ValueError, KeyError) as error:
                current['proofGap'] = str(error) if isinstance(error, ValueError) else '证据缺字段'
                problems.append(f"第 {i + 1} 次 · {current['proofGap']}")
        status = combine(a['status'] for a in result['attempts'])
        if status != original:
            problems.append('逐次结果与原报状态不一致')
            status = next((s for s in ('flaky', 'fail') if s in (original, status)), 'pending')
        result['status'] = 'pending' if problems and status == 'pass' else status
    if problems:
        result['proofGap'] = '，'.join(dict.fromkeys(problems))
    return result


def frame_bindings(qa, cases, frames, build, gap):
    """Bind only one matching frame per case, independently for each source."""
    by_id = {f['id']: f for f in frames}
    bindings = {}
    requested = qa.get('bindings', [])
    if not isinstance(requested, list):
        gap('画面绑定应为数组')
        requested = []
    for item in requested:
        if not isinstance(item, dict) or not text(item.get('caseId')) or item['caseId'] not in cases:
            gap('绑定缺少已登记的用例')
            continue
        cid = item['caseId']
        frame = by_id.get(item['frameId']) if text(item.get('frameId')) else None
        if (cid in bindings or not frame or frame.get('build', frame.get('version')) != build
                or not text(frame.get('state')) or item.get('state', frame['state']) != frame['state']):
            gap('重复绑定或目标帧、构建、状态不匹配，保留独立行为结论', cid)
            bindings[cid] = None
        else:
            bindings[cid] = frame['id']
    return bindings


def import_run(qa_dir, project, build, qa, frames):
    """Report global rejection as a coverage gap. Isolate local problems by case."""
    result = dict(checks=[], gaps=[])

    def gap(reason, cid='QA'):
        result['gaps'].append(dict(id=summary(cid), title=SOURCE, reason=reason))

    try:
        header, cases, rows, selected, entries, sealed = package(qa_dir, project, build, qa)
    except (OSError, RuntimeError, ValueError, TypeError) as error:
        gap(str(error) if isinstance(error, ValueError) else '运行包不可读')
        return result
    bindings = frame_bindings(qa, cases, frames, build, gap)
    for cid, case in cases.items():
        check = check_case(qa_dir, header, case, rows.get(cid, {}), cid in selected, entries, sealed)
        if check.get('proofGap'):
            gap(check['proofGap'], cid)
        if bindings.get(cid):
            check['frameId'] = bindings[cid]
        result['checks'].append(check)
    return result
