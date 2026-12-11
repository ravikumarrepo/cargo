"""Integration test with a disposable local SQLite database; never uses Neon."""
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(DATABASE_URL='sqlite:///'+(Path(tmp)/'test.db').as_posix(), SECRET_KEY='temporary-test-key', FLASK_DEBUG='False', VERCEL='0', ADMIN_PASSWORD='')
    from app import app
    from services.models import db, User, SavedTarget, UsageEvent
    from services.auth_service import AuthService
    with app.app_context():
        for name, admin in [('owner',False),('other',False),('admin',True)]:
            db.session.add(User(email=name+'@example.test', full_name=name, password_hash=AuthService.hash_password('TestPassword!123'), account_status='approved', is_admin=admin))
        db.session.commit()
        owner_id=User.query.filter_by(email='owner@example.test').one().id
    owner,other,admin,anon=[app.test_client() for _ in range(4)]
    for client,name in [(owner,'owner'),(other,'other'),(admin,'admin')]:
        assert client.post('/api/auth/login',json={'email':name+'@example.test','password':'TestPassword!123'}).status_code==200
    base='/api/target-lists'
    assert anon.get(base).status_code==401
    assert owner.get(base).json['lists']=={'airlines':[],'agencies':[]}
    assert owner.post(base+'/bad',json={'names':'Test'}).status_code==404
    for invalid in ({},{'names':123},{'names':' , '},{'names':'x'*201},{'names':'bad\x00name'},{'names':','.join(str(i) for i in range(501))}):
        assert owner.post(base+'/airlines',json=invalid).status_code==400
    r=owner.post(base+'/airlines',json={'names':'Air India\nEmirates, EMIRATES\nQatar Airways'});assert r.status_code==200,r.json
    assert r.json['added']==3
    targets=r.json['lists']['airlines'];aid=next(x['id'] for x in targets if x['name']=='Emirates')
    assert owner.post(base+'/airlines',json={'names':'emirates'}).json['added']==0
    assert owner.post(base+'/agencies',json={'names':'Travel A\nTravel B'}).json['added']==2
    assert other.get(base).json['lists']=={'airlines':[],'agencies':[]}
    assert other.delete(base+'/airlines/'+aid).status_code==404
    assert owner.delete(base+'/agencies/'+aid).status_code==404
    assert other.delete(base+'/all').json['removed']==0
    assert len(owner.get(base).json['lists']['airlines'])==3
    assert admin.post('/api/admin/users/'+owner_id+'/workspace-access',json={'paused':True}).status_code==200
    assert owner.get(base).status_code==403
    assert owner.delete(base+'/all').status_code==403
    assert admin.post('/api/admin/users/'+owner_id+'/workspace-access',json={'paused':False}).status_code==200
    assert owner.delete(base+'/airlines/'+aid).json['removed']==1
    assert owner.delete(base+'/agencies').json['removed']==2
    assert owner.post(base+'/airlines',json={'names':','.join('Name '+str(i) for i in range(499))}).status_code==400
    assert owner.post(base+'/airlines',json={'names':','.join('Name '+str(i) for i in range(498))}).status_code==200
    assert len(owner.get(base).json['lists']['airlines'])==500
    assert owner.delete(base+'/all').json['removed']==500
    with app.app_context():
        assert SavedTarget.query.count()==0
        assert sum(x.count for x in UsageEvent.query.filter_by(user_id=owner_id,kind='targets_saved').all())==503
        assert sum(x.count for x in UsageEvent.query.filter_by(user_id=owner_id,kind='targets_deleted').all())==503
    print('Saved target list integration tests passed.')
