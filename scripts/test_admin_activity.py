"""Run with project dependencies: python scripts/test_admin_activity.py.
Uses a temporary SQLite database, never the production database.
"""
import os, sys, tempfile, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(DATABASE_URL='sqlite:///'+(Path(tmp)/'test.db').as_posix(), SECRET_KEY='temporary-test-key', FLASK_DEBUG='False', VERCEL='0', ADMIN_PASSWORD='')
    from app import app
    from services.models import db, User, UsageEvent, AuditLog
    from services.auth_service import AuthService
    with app.app_context():
        for email, is_admin in [('admin@example.test',True),('user@example.test',False)]:
            db.session.add(User(email=email, full_name=email, password_hash=AuthService.hash_password('TestPassword!123'), account_status='approved', is_admin=is_admin))
        db.session.commit()
        uid=User.query.filter_by(email='user@example.test').one().id
        aid=User.query.filter_by(email='admin@example.test').one().id
    admin, user=app.test_client(),app.test_client()
    for client,email in [(admin,'admin@example.test'),(user,'user@example.test')]:
        assert client.post('/api/auth/login',json={'email':email,'password':'TestPassword!123'}).status_code==200
    event={'id':str(uuid.uuid4()),'kind':'pdf_prepared','count':100,'mode':'pdf','user_id':aid}
    assert user.post('/api/workspace-activity',json=event).status_code==200
    assert user.post('/api/workspace-activity',json=event).status_code==200
    assert user.get('/api/admin/usage').status_code==403
    assert user.post('/api/workspace-activity',json={**event,'count':501}).status_code==400
    assert admin.get('/api/admin/stats').json['pdf_total']==100
    assert admin.get('/api/admin/usage?user_id='+uid+'&kind=pdf_prepared').json['total']==1
    assert admin.post(f'/api/admin/users/{aid}/workspace-access',json={'paused':True}).status_code==400
    assert admin.post(f'/api/admin/users/{uid}/workspace-access',json={'paused':True}).status_code==200
    assert user.get('/api/workspace-session').status_code==403
    assert user.post('/api/workspace-activity',json={**event,'id':str(uuid.uuid4())}).status_code==403
    assert user.post('/api/generate',json={}).status_code==403
    assert admin.post(f'/api/admin/users/{uid}/workspace-access',json={'paused':False}).status_code==200
    assert user.get('/api/workspace-session').status_code==200
    assert user.post('/api/auth/logout').status_code==200
    with app.app_context():
        assert UsageEvent.query.filter_by(kind='pdf_prepared',user_id=uid).count()==1
        assert AuditLog.query.filter_by(action='workspace_paused',target_user_id=uid).count()==1
        assert AuditLog.query.filter_by(action='workspace_resumed',target_user_id=uid).count()==1
    print('Admin activity integration tests passed')
