from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import Flask, abort, render_template, send_from_directory

BASE_DIR = Path(__file__).resolve().parent
JSONL_DIR = Path(os.getenv('JSONL_DIR', BASE_DIR / 'data' / 'jsonl')).resolve()
IMAGE_DIR = Path(os.getenv('IMAGE_DIR', BASE_DIR / 'data' / 'images')).resolve()
ALLOWED_IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp'}
MONTH_FILE_RE = re.compile(r'^(\d{4})-(\d{2})\.jsonl$')
IMAGE_DATE_RE = re.compile(r'_(\d{8})-(\d{6})_')

app = Flask(__name__)
app.config['JSONL_DIR'] = str(JSONL_DIR)
app.config['IMAGE_DIR'] = str(IMAGE_DIR)


@dataclass
class MonthStats:
    month: str
    total: int
    pass_count: int
    fail_count: int
    criteria: dict[str, dict[str, int]]


@dataclass
class RecordItem:
    row_id: int
    month: str
    email: str
    status: str
    date: str
    ts: str
    image_id: str
    image_rel_path: str | None
    results: dict[str, str]


def normalize_image_key(value: str | None) -> str:
    if not value:
        return ''
    name = Path(str(value)).name.strip()
    return Path(name).stem.lower() if name else ''


def safe_status(value: Any) -> str:
    text = str(value or '').strip().lower()
    return text if text else 'unknown'


def safe_text(value: Any, default: str = '-') -> str:
    text = str(value).strip()
    return text if text else default


def month_from_record(record: dict[str, Any]) -> str | None:
    for key in ('date', 'ts'):
        raw = str(record.get(key, '')).strip()
        if len(raw) >= 7:
            maybe = raw[:7]
            if re.match(r'^\d{4}-\d{2}$', maybe):
                return maybe

    image_id = str(record.get('image_id', '')).strip()
    match = IMAGE_DATE_RE.search(image_id)
    if match:
        yyyymmdd = match.group(1)
        return f'{yyyymmdd[:4]}-{yyyymmdd[4:6]}'
    return None


def iter_month_files() -> list[tuple[str, Path]]:
    if not JSONL_DIR.exists():
        return []

    month_files: list[tuple[str, Path]] = []
    for path in JSONL_DIR.glob('*.jsonl'):
        match = MONTH_FILE_RE.match(path.name)
        if match:
            month_files.append((f'{match.group(1)}-{match.group(2)}', path))
    month_files.sort(key=lambda x: x[0])
    return month_files


def load_month_records(month_key: str) -> list[dict[str, Any]]:
    path = JSONL_DIR / f'{month_key}.jsonl'
    if not path.exists():
        return []

    rows: list[dict[str, Any]] = []
    with path.open('r', encoding='utf-8') as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue

            record_month = month_from_record(record)
            if record_month and record_month != month_key:
                continue

            record['_line_no'] = line_no
            rows.append(record)
    return rows


def build_month_stats(records: list[dict[str, Any]], month_key: str) -> MonthStats:
    pass_count = 0
    fail_count = 0
    criteria_counts: dict[str, dict[str, int]] = defaultdict(lambda: {'pass': 0, 'fail': 0, 'other': 0})

    for record in records:
        status = safe_status(record.get('status'))
        if status == 'pass':
            pass_count += 1
        elif status == 'fail':
            fail_count += 1

        results = record.get('results') or {}
        if isinstance(results, dict):
            for criterion, result in results.items():
                result_status = safe_status(result)
                bucket = criteria_counts[str(criterion)]
                if result_status == 'pass':
                    bucket['pass'] += 1
                elif result_status == 'fail':
                    bucket['fail'] += 1
                else:
                    bucket['other'] += 1

    ordered_criteria = {key: criteria_counts[key] for key in sorted(criteria_counts.keys())}
    return MonthStats(
        month=month_key,
        total=len(records),
        pass_count=pass_count,
        fail_count=fail_count,
        criteria=ordered_criteria,
    )


def find_month_images(month_key: str) -> dict[str, str]:
    if not IMAGE_DIR.exists():
        return {}

    matched: dict[str, str] = {}
    target_prefix = month_key.replace('-', '')

    for path in IMAGE_DIR.rglob('*'):
        if not path.is_file() or path.suffix.lower() not in ALLOWED_IMAGE_EXTS:
            continue

        match = IMAGE_DATE_RE.search(path.name)
        if not match:
            continue

        yyyymmdd = match.group(1)
        if not yyyymmdd.startswith(target_prefix):
            continue

        matched[normalize_image_key(path.name)] = path.relative_to(IMAGE_DIR).as_posix()

    return matched


def add_months(month_key: str, delta: int) -> str:
    year, month = map(int, month_key.split('-'))
    month_index = (year * 12 + (month - 1)) + delta
    new_year = month_index // 12
    new_month = (month_index % 12) + 1
    return f'{new_year:04d}-{new_month:02d}'


def build_chart_data(month_stats: list[MonthStats]) -> dict[str, Any]:
    if month_stats:
        latest_month = month_stats[-1].month
    else:
        latest_month = datetime.now().strftime('%Y-%m')

    last_12_months = [add_months(latest_month, offset) for offset in range(-11, 1)]
    stats_by_month = {item.month: item for item in month_stats}

    criteria_names: set[str] = set()
    for stats in month_stats:
        criteria_names.update(stats.criteria.keys())
    ordered_criteria = sorted(criteria_names)

    color_palette = [
        '#2563eb', '#dc2626', '#16a34a', '#f59e0b',
        '#7c3aed', '#0891b2', '#ea580c', '#ec4899',
        '#4f46e5', '#14b8a6', '#84cc16', '#9333ea',
    ]

    series = []
    for index, criterion in enumerate(ordered_criteria):
        values = []
        for month_key in last_12_months:
            month_stat = stats_by_month.get(month_key)
            fail_value = 0
            if month_stat:
                fail_value = month_stat.criteria.get(criterion, {}).get('fail', 0)
            values.append(fail_value)

        series.append({
            'name': criterion,
            'values': values,
            'color': color_palette[index % len(color_palette)],
        })

    return {
        'labels': last_12_months,
        'series': series,
    }


def build_temporal_filter_options(records: list[RecordItem]) -> list[str]:
    values: set[str] = set()
    for item in records:
        if not item.date or item.date == '-':
            continue
        try:
            date_obj = datetime.strptime(item.date, '%Y-%m-%d')
        except ValueError:
            continue
        values.add(date_obj.strftime('%d/%m/%Y'))
        values.add(date_obj.strftime('%m/%Y'))
        values.add(date_obj.strftime('%Y'))

    def sort_key(value: str) -> tuple[int, str]:
        if re.fullmatch(r'\d{2}/\d{2}/\d{4}', value):
            return (2, datetime.strptime(value, '%d/%m/%Y').strftime('%Y-%m-%d'))
        if re.fullmatch(r'\d{2}/\d{4}', value):
            return (1, datetime.strptime('01/' + value, '%d/%m/%Y').strftime('%Y-%m'))
        if re.fullmatch(r'\d{4}', value):
            return (0, value)
        return (3, value)

    return sorted(values, key=sort_key)


def load_dashboard_data() -> dict[str, Any]:
    month_summaries: list[MonthStats] = []
    all_items: list[RecordItem] = []
    total_records = 0
    total_pass = 0
    total_fail = 0
    row_id = 1

    for month_key, _path in iter_month_files():
        records = load_month_records(month_key)
        stats = build_month_stats(records, month_key)
        month_summaries.append(stats)

        total_records += stats.total
        total_pass += stats.pass_count
        total_fail += stats.fail_count

        month_images = find_month_images(month_key)
        for record in sorted(records, key=lambda rec: str(rec.get('ts') or rec.get('date') or ''), reverse=True):
            image_id = safe_text(record.get('image_id'))
            image_key = normalize_image_key(image_id)
            image_rel_path = month_images.get(image_key)
            results = record.get('results') if isinstance(record.get('results'), dict) else {}
            normalized_results = {str(k): safe_status(v) for k, v in results.items()}

            all_items.append(
                RecordItem(
                    row_id=row_id,
                    month=month_key,
                    email=safe_text(record.get('email')),
                    status=safe_status(record.get('status')),
                    date=safe_text(record.get('date')),
                    ts=safe_text(record.get('ts')),
                    image_id=image_id,
                    image_rel_path=image_rel_path,
                    results=normalized_results,
                )
            )
            row_id += 1

    all_items.sort(key=lambda item: item.ts, reverse=True)

    month_cards = [
        {
            'month': stats.month,
            'label': datetime.strptime(stats.month, '%Y-%m').strftime('%m/%Y'),
            'total': stats.total,
            'pass_count': stats.pass_count,
            'fail_count': stats.fail_count,
        }
        for stats in month_summaries
    ]

    email_filter_options = sorted({item.email for item in all_items if item.email and item.email != '-'})

    return {
        'months': month_summaries,
        'month_cards': month_cards,
        'chart_data': build_chart_data(month_summaries),
        'records': all_items,
        'temporal_filter_options': build_temporal_filter_options(all_items),
        'email_filter_options': email_filter_options,
        'total_records': total_records,
        'total_pass': total_pass,
        'total_fail': total_fail,
    }


@app.route('/')
def index():
    data = load_dashboard_data()
    return render_template('index.html', **data)


@app.route('/media/<path:filename>')
def media(filename: str):
    requested = (IMAGE_DIR / filename).resolve()
    try:
        requested.relative_to(IMAGE_DIR)
    except ValueError:
        abort(404)
    if not requested.exists() or not requested.is_file():
        abort(404)
    return send_from_directory(IMAGE_DIR, filename)


@app.template_filter('month_label')
def month_label(value: str) -> str:
    try:
        dt = datetime.strptime(value, '%Y-%m')
        return dt.strftime('%m/%Y')
    except ValueError:
        return value


@app.template_filter('date_label')
def date_label(value: str) -> str:
    try:
        dt = datetime.strptime(value, '%Y-%m-%d')
        return dt.strftime('%d/%m/%Y')
    except ValueError:
        return value


@app.template_filter('fail_criteria')
def fail_criteria(value: dict[str, str]) -> str:
    if not isinstance(value, dict):
        return '-'
    failed = [name for name, status in value.items() if safe_status(status) == 'fail']
    return ', '.join(failed) if failed else 'Không có'


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
