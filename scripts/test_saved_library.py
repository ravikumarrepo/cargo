"""Integration test; uses a temporary SQLite DB, never production. Run from repo root."""
import os, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(DATABASE_URL='sqlite:///'+(Path(tmp)/'test.db').as_posix(), SECRET_KEY='temporary-test-key', FLASK_DEBUG='False', VERCEL='0', ADMIN_PASSWORD='', CARGO_CLEANUP_SECRET='test-cleanup-secret')
    from app import app
    from services.models import db, User, SavedSource, AuditLog, UsageEvent
    from services.auth_service import AuthService
    with app.app_context():
        for email, is_admin in [('owner@example.test',False),('other@example.test',False),('admin@example.test',True)]:
            db.session.add(User(email=email, full_name=email, password_hash=AuthService.hash_password('TestPassword!123'), account_status='approved', is_admin=is_admin))
        db.session.commit()
        owner_id=User.query.filter_by(email='owner@example.test').one().id
    owner,other,admin,anon=[app.test_client() for _ in range(4)]
    for c,name in [(owner,'owner'),(other,'other'),(admin,'admin')]:
        assert c.post('/api/auth/login',json={'email':name+'@example.test','password':'TestPassword!123'}).status_code==200
    assert anon.get('/api/library').status_code==401
    values=dict(title='🌱 Air India guide',content='Air India guide 🧳',original_name='Air India',airlines='Emirates\nQatar Airways')
    assert owner.post('/api/library',json={**values,'kind':'bad'}).status_code==400
    assert owner.post('/api/library',json={**values,'kind':'permanent','title':''}).status_code==400
    a=owner.post('/api/library',json={**values,'kind':'template'});assert a.status_code==201,a.json
    temporary=a.json['item'];tid=temporary['id'];assert datetime.fromisoformat(temporary['expires_at'])-datetime.fromisoformat(temporary['created_at'])==timedelta(hours=10)
    a=owner.post('/api/library',json={**values,'kind':'permanent'});assert a.status_code==201,a.json
    permanent=a.json['item'];pid=permanent['id'];assert permanent['expires_at'] is None
    assert owner.get('/api/library').json['total']==2
    assert owner.get('/api/library?kind=permanent').json['total']==1
    assert owner.get('/api/library?q=Air%20India').json['total']==2
    assert other.get('/api/library').json['total']==0
    for method in ('GET','PUT','DELETE'):
        assert other.open('/api/library/'+pid,method=method,json=values if method=='PUT' else None).status_code==404
    assert other.get('/api/admin/library').status_code==403
    assert owner.get('/api/library/'+pid).json['item']['content']==values['content']
    update=owner.put('/api/library/'+tid,json={**values,'title':'Updated'});assert update.status_code==200 and update.json['item']['expires_at']==temporary['expires_at']
    assert admin.get('/api/admin/library?q=owner%40example.test').json['total']==2
    assert admin.get('/api/admin/library/'+pid).json['item']['content']==values['content']
    assert admin.post('/api/admin/users/'+owner_id+'/workspace-access',json={'paused':True}).status_code==200
    assert owner.get('/api/library').status_code==403
    assert admin.post('/api/admin/users/'+owner_id+'/workspace-access',json={'paused':False}).status_code==200
    with app.app_context():
        db.session.get(SavedSource,tid).expires_at=datetime.utcnow()-timedelta(seconds=1);db.session.commit()
    assert owner.get('/api/library/'+tid).status_code==404
    with app.app_context():assert db.session.get(SavedSource,tid) is None
    second=owner.post('/api/library',json={**values,'kind':'template'}).json['item']['id']
    with app.app_context():
        db.session.get(SavedSource,second).expires_at=datetime.utcnow()-timedelta(seconds=1);db.session.commit()
    assert anon.post('/api/maintenance/expire-templates').status_code==401
    assert anon.post('/api/maintenance/expire-templates',headers={'Authorization':'Bearer test-cleanup-secret'}).json['deleted']==1
    assert owner.get('/api/library/'+pid).status_code==200
    assert admin.delete('/api/admin/library/'+pid).status_code==200
    assert owner.get('/api/library/'+pid).status_code==404
    own=owner.post('/api/library',json={**values,'kind':'permanent'}).json['item']['id']
    assert owner.delete('/api/library/'+own).status_code==200
    with app.app_context():
        assert SavedSource.query.count()==0
        assert AuditLog.query.filter_by(action='source_deleted',target_user_id=owner_id).count()==1
        assert AuditLog.query.filter_by(action='source_viewed',target_user_id=owner_id).count()==1
        assert UsageEvent.query.filter_by(user_id=owner_id,kind='source_saved').count()==4
    print('Saved library integration tests passed.')
