"""Read-only by default. Scheduling never changes evidence or mastery."""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from study_state import DEFAULT_STATE, atomic_json, find_subject, load, local_today, state_lock

DAYS = {'miss': 1, 'reference': 1, 'prompt': 2, 'uncertain': 2,
        'independent': 3, 'delayed': 7, 'transfer': 14, 'retained': 30}


def queue(profile, today):
    groups = {'due': [], 'unscheduled': [], 'later': []}
    for t in profile['topics']:
        if t.get('review_paused'):
            continue
        due = t.get('review_due')
        if not due and not t.get('next_check'):
            continue
        group = 'unscheduled' if not due else ('due' if date.fromisoformat(due) <= today else 'later')
        groups[group].append({k: t.get(k) for k in ('id', 'name', 'review_due', 'next_check', 'last_checked_on')})
    for rows in groups.values():
        rows.sort(key=lambda r: (r['review_due'] or r['last_checked_on'] or '', r['id']))
    return groups


def plan(profile, topic, result, event, today, exam=None):
    matches = [t for t in profile['topics'] if t['id'] == topic]
    if len(matches) != 1 or matches[0].get('review_paused'):
        raise ValueError('知识点不存在、重复或已暂停')
    t = matches[0]
    previous = t.get('review_schedule') or {}
    if previous.get('event') == event:
        if previous['result'] != result:
            raise ValueError('同一事件存在冲突，请核实原始记录')
        return previous
    if t.get('last_checked_on') != today.isoformat():
        raise ValueError('仅为当天已记录的验证排期，不回填旧记录')
    days = DAYS[result]
    due = today + timedelta(days=days)
    if exam and exam > today:
        due = min(due, max(today + timedelta(days=1), exam - timedelta(days=1)))
    if previous.get('on') == today.isoformat() and t.get('review_due'):
        due = min(due, date.fromisoformat(t['review_due']))
    t['review_due'] = due.isoformat()
    t['review_schedule'] = dict(event=event, result=result, on=today.isoformat(), due=t['review_due'])
    return t['review_schedule']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('subject')
    p.add_argument('--state-dir', type=Path, default=DEFAULT_STATE)
    p.add_argument('--topic')
    p.add_argument('--result', choices=DAYS)
    p.add_argument('--event', help='session_id:item_id')
    p.add_argument('--apply', action='store_true')
    args = p.parse_args()
    state = args.state_dir
    scheduling = any([args.topic, args.result, args.event, args.apply])
    if scheduling and not all([args.topic, args.result, args.event]):
        p.error('排期需要 --topic、--result、--event')

    def run():
        subject = find_subject(load(state / 'subjects.json'), args.subject)
        if not subject:
            raise ValueError('未登记学科')
        today = local_today(load(state / 'semester.json'))
        root = (state / 'subjects').resolve()
        path = (root / subject['id'] / 'profile.json').resolve()
        if path.parent.parent != root:
            raise ValueError('画像路径异常')
        profile = load(path)
        if profile['subject_id'] != subject['id']:
            raise ValueError('画像不匹配')
        if not scheduling:
            return {'today': today.isoformat(), **queue(profile, today)}
        exam = subject.get('exam_date')
        result = plan(profile, args.topic, args.result, args.event, today,
                      date.fromisoformat(exam) if exam else None)
        if args.apply:
            atomic_json(path, profile)
        return {'applied': args.apply, **result}

    if args.apply:
        with state_lock(state):
            output = run()
    else:
        output = run()
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(f'检查配置与画像：{e}')
