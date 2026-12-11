"""Account-private reusable target names, independent of expiring source templates."""
import re
import unicodedata
from flask import Blueprint, jsonify, request
from services.models import db, SavedTarget, User, UsageEvent
from services.decorators import auth_required, get_current_user

targets = Blueprint('saved_targets', __name__)
CATEGORIES = ('airlines', 'agencies')
MAX_NAMES = 500


def name_key(name):
    return unicodedata.normalize('NFKC', name).casefold()


def parse_names(raw):
    if not isinstance(raw, str) or len(raw) > 220000:
        raise ValueError('Enter at most 220,000 characters of names.')
    result = {}
    for part in re.split(r'[,\r\n]+', raw.lstrip('\ufeff')):
        name = part.strip()
        if not name:
            continue
        if len(name) > 200 or any(ord(c) < 32 or ord(c) == 127 for c in name):
            raise ValueError('Each name must be 1–200 characters without control characters.')
        key = name_key(name)
        if len(key) > 600:
            raise ValueError('A normalized name is too long.')
        result.setdefault(key, name)
    if not result:
        raise ValueError('Enter at least one target name.')
    if len(result) > MAX_NAMES:
        raise ValueError('A saved list can contain at most 500 unique names.')
    return result


def lists(uid):
    rows = SavedTarget.query.filter_by(user_id=uid).order_by(SavedTarget.created_at, SavedTarget.id).all()
    return {category: [r.to_dict() for r in rows if r.category == category] for category in CATEGORIES}


def lock_user(uid):
    # Serialize mutations for a user's lists on PostgreSQL.
    User.query.filter_by(id=uid).with_for_update().one()


def record(uid, kind, count, category):
    if count:
        db.session.add(UsageEvent(user_id=uid, kind=kind, count=count, mode=category))


@targets.get('/api/target-lists')
@auth_required
def get_lists():
    return jsonify(lists=lists(get_current_user().id))


@targets.post('/api/target-lists/<category>')
@auth_required
def add_names(category):
    if category not in CATEGORIES:
        return jsonify(error='Unknown target list.'), 404
    data = request.get_json(silent=True)
    try:
        names = parse_names(data.get('names') if isinstance(data, dict) else None)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    uid = get_current_user().id
    lock_user(uid)
    existing = {row.name_key for row in SavedTarget.query.filter_by(user_id=uid, category=category).all()}
    new = [(key, name) for key, name in names.items() if key not in existing]
    if len(existing) + len(new) > MAX_NAMES:
        return jsonify(error='This saved list would exceed 500 names. Remove some names first.'), 400
    for key, name in new:
        db.session.add(SavedTarget(user_id=uid, category=category, name=name, name_key=key))
    record(uid, 'targets_saved', len(new), category)
    db.session.commit()
    return jsonify(lists=lists(uid), added=len(new), skipped=len(names)-len(new))


@targets.delete('/api/target-lists/<category>/<target_id>')
@auth_required
def remove_name(category, target_id):
    if category not in CATEGORIES:
        return jsonify(error='Unknown target list.'), 404
    uid = get_current_user().id
    lock_user(uid)
    row = SavedTarget.query.filter_by(user_id=uid, category=category, id=target_id).first()
    if row is None:
        return jsonify(error='Saved name not found.'), 404
    db.session.delete(row)
    record(uid, 'targets_deleted', 1, category)
    db.session.commit()
    return jsonify(lists=lists(uid), removed=1)


@targets.delete('/api/target-lists/<category>')
@auth_required
def clear_list(category):
    if category not in (*CATEGORIES, 'all'):
        return jsonify(error='Unknown target list.'), 404
    uid = get_current_user().id
    lock_user(uid)
    q = SavedTarget.query.filter_by(user_id=uid)
    if category != 'all':
        q = q.filter_by(category=category)
    count = q.delete(synchronize_session=False)
    record(uid, 'targets_deleted', count, category)
    db.session.commit()
    return jsonify(lists=lists(uid), removed=count)
