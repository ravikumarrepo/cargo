"""Database-backed, account-scoped content library and expiry cleanup."""
import hmac
import os
from datetime import datetime, timedelta
from flask import Blueprint, jsonify, request, render_template
from sqlalchemy import or_
from services.models import db, SavedSource, UsageEvent, AuditLog, User
from services.decorators import auth_required, admin_required, get_current_user

library = Blueprint('saved_library', __name__)


def purge_expired(now=None):
    now = now or datetime.utcnow()
    n = SavedSource.query.filter(SavedSource.expires_at.isnot(None), SavedSource.expires_at <= now).delete(synchronize_session=False)
    db.session.commit()
    return n


def visible(q):
    return q.filter(or_(SavedSource.expires_at.is_(None), SavedSource.expires_at > datetime.utcnow()))


def event(uid, kind, mode):
    db.session.add(UsageEvent(user_id=uid, kind=kind, count=1, mode=mode))


def fields():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError('Expected a JSON object.')
    limits = {'title': 1500, 'content': 100000, 'original_name': 200, 'airlines': 101000}
    values = {}
    for key, maximum in limits.items():
        value = data.get(key, '')
        if not isinstance(value, str) or len(value) > maximum:
            raise ValueError(f'Invalid {key}; maximum {maximum} characters.')
        values[key] = value
    if not values['title'].strip() or not values['content'].strip():
        raise ValueError('Title and content are required.')
    return data, values


def list_sources(q, admin=False):
    q = visible(q)
    kind = request.args.get('kind', '')
    if kind == 'template': q = q.filter(SavedSource.expires_at.isnot(None))
    elif kind == 'permanent': q = q.filter(SavedSource.expires_at.is_(None))
    search = request.args.get('q', '').strip()[:200]
    if search:
        # Literal substring search; escape wildcard characters.
        q = q.filter(SavedSource.title.icontains(search, autoescape=True)) if not admin else q.join(User, SavedSource.user_id == User.id).filter(or_(SavedSource.title.icontains(search, autoescape=True), User.email.icontains(search, autoescape=True)))
    limit = 25
    offset = max(0, request.args.get('offset', 0, type=int))
    return jsonify(total=q.count(), items=[s.to_dict(include_owner=admin) for s in q.order_by(SavedSource.updated_at.desc(), SavedSource.id).offset(offset).limit(limit).all()], limit=limit, offset=offset)


@library.route('/api/library', methods=['GET', 'POST'])
@auth_required
def sources():
    user = get_current_user()
    purge_expired()
    if request.method == 'GET':
        return list_sources(SavedSource.query.filter_by(user_id=user.id))
    try:
        data, values = fields()
        kind = data.get('kind')
        if kind not in ('template', 'permanent'):
            raise ValueError('Choose template or permanent content.')
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    now = datetime.utcnow()
    source = SavedSource(user_id=user.id, **values, created_at=now, updated_at=now,
                         expires_at=now+timedelta(hours=10) if kind == 'template' else None)
    db.session.add(source)
    event(user.id, 'source_saved', kind)
    db.session.commit()
    return jsonify(item=source.to_dict(include_content=True)), 201


@library.route('/api/library/<source_id>', methods=['GET','PUT','DELETE'])
@auth_required
def source_detail(source_id):
    user = get_current_user()
    purge_expired()
    q = visible(SavedSource.query.filter_by(id=source_id, user_id=user.id))
    source = q.with_for_update().first() if request.method != 'GET' else q.first()
    if not source: return jsonify(error='Saved item not found or expired.'), 404
    if request.method == 'GET': return jsonify(item=source.to_dict(include_content=True))
    kind = 'template' if source.expires_at else 'permanent'
    if request.method == 'DELETE':
        db.session.delete(source)
        event(user.id, 'source_deleted', kind)
        db.session.commit()
        return jsonify(success=True)
    try:
        _, values = fields()
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    for key, value in values.items(): setattr(source, key, value)
    source.updated_at = datetime.utcnow()
    # Updates never extend expiry or convert a template silently.
    event(user.id, 'source_updated', kind)
    db.session.commit()
    return jsonify(item=source.to_dict(include_content=True))


@library.route('/admin/library')
@auth_required
@admin_required
def admin_page():
    return render_template('admin_library.html')


@library.route('/api/admin/library')
@auth_required
@admin_required
def admin_sources():
    purge_expired()
    return list_sources(SavedSource.query, admin=True)


@library.route('/api/admin/library/<source_id>', methods=['GET','DELETE'])
@auth_required
@admin_required
def admin_source(source_id):
    purge_expired()
    q = visible(SavedSource.query.filter_by(id=source_id))
    source = q.with_for_update().first() if request.method == 'DELETE' else q.first()
    if not source: return jsonify(error='Saved item not found or expired.'), 404
    # Administrative reads are deliberate and recorded, without content in logs.
    admin = get_current_user()
    if request.method == 'GET':
        db.session.add(AuditLog(action='source_viewed', admin_id=admin.id, target_user_id=source.user_id, details='Saved source '+source.id))
        db.session.commit()
        return jsonify(item=source.to_dict(include_content=True, include_owner=True))
    db.session.add(AuditLog(action='source_deleted', admin_id=admin.id, target_user_id=source.user_id, details='Saved source '+source.id))
    db.session.delete(source)
    db.session.commit()
    return jsonify(success=True)


@library.route('/api/maintenance/expire-templates', methods=['POST'])
def cleanup():
    secret = os.environ.get('CARGO_CLEANUP_SECRET', '')
    supplied = request.headers.get('Authorization', '')
    if not secret or not hmac.compare_digest(supplied.encode('utf-8'), ('Bearer '+secret).encode('utf-8')):
        return jsonify(error='Unauthorized'), 401
    return jsonify(deleted=purge_expired())
