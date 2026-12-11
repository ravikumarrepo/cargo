"""
Cargo Database Models
User, Session, and Audit Log models for authentication and access control
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import uuid

db = SQLAlchemy()


class User(db.Model):
    """User account model with authentication and status tracking"""
    __tablename__ = 'users'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(255), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    # Account status: pending, approved, rejected, revoked, suspended
    account_status = db.Column(db.String(50), default='pending', nullable=False, index=True)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)

    rejected_reason = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    sessions = db.relationship('Session', backref='user', lazy=True, cascade='all, delete-orphan')
    audit_logs_as_target = db.relationship('AuditLog', foreign_keys='AuditLog.target_user_id', backref='target_user', lazy=True)
    audit_logs_as_admin = db.relationship('AuditLog', foreign_keys='AuditLog.admin_id', backref='admin_user', lazy=True)

    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary"""
        data = {
            'id': self.id,
            'email': self.email,
            'full_name': self.full_name,
            'account_status': self.account_status,
            'is_admin': self.is_admin,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
        if include_sensitive and self.account_status == 'rejected':
            data['rejected_reason'] = self.rejected_reason
        return data


class Session(db.Model):
    """User session tokens for authentication"""
    __tablename__ = 'sessions'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    token = db.Column(db.String(255), unique=True, nullable=False, index=True)
    refresh_token = db.Column(db.String(255), unique=True, nullable=True, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    refresh_expires_at = db.Column(db.DateTime, nullable=True)

    def is_valid(self):
        """Check if session is still valid"""
        return datetime.utcnow() < self.expires_at

    def is_refresh_valid(self):
        """Check if refresh token is still valid"""
        if not self.refresh_token or not self.refresh_expires_at:
            return False
        return datetime.utcnow() < self.refresh_expires_at

    def to_dict(self):
        """Convert session to dictionary"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'created_at': self.created_at.isoformat(),
            'expires_at': self.expires_at.isoformat(),
            'is_valid': self.is_valid()
        }


class AuditLog(db.Model):
    """Audit log for administrative actions"""
    __tablename__ = 'audit_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Action type: created, approved, rejected, revoked, restored, suspended
    action = db.Column(db.String(50), nullable=False, index=True)

    admin_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    target_user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)

    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    details = db.Column(db.Text, nullable=True)
    outcome = db.Column(db.String(50), default='success', nullable=False)  # success, error, etc.

    def to_dict(self):
        """Convert audit log to dictionary"""
        return {
            'id': self.id,
            'action': self.action,
            'admin_id': self.admin_id,
            'admin_email': self.admin_user.email if self.admin_user else None,
            'target_user_id': self.target_user_id,
            'target_email': self.target_user.email if self.target_user else None,
            'timestamp': self.timestamp.isoformat(),
            'details': self.details,
            'outcome': self.outcome
        }


class WorkspacePause(db.Model):
    """Independent of approval status; no ALTER TABLE needed."""
    __tablename__ = 'workspace_pauses'
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class UsageEvent(db.Model):
    """Metadata only; no document text, passwords, or clipboard contents."""
    __tablename__ = 'usage_events'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    kind = db.Column(db.String(40), nullable=False, index=True)
    count = db.Column(db.Integer, nullable=False, default=1)
    mode = db.Column(db.String(40), nullable=False, default='')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    user = db.relationship('User')

    def to_dict(self):
        return dict(id=self.id, user_id=self.user_id, email=self.user.email,
                    name=self.user.full_name, kind=self.kind, count=self.count,
                    mode=self.mode, timestamp=self.timestamp.isoformat()+'Z')


class SavedSource(db.Model):
    """Private saved sources. NULL expiry denotes a permanent library item."""
    __tablename__ = 'saved_sources'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    title = db.Column(db.Text, nullable=False)
    content = db.Column(db.Text, nullable=False)
    original_name = db.Column(db.String(200), nullable=False, default='')
    airlines = db.Column(db.Text, nullable=False, default='')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True, index=True)
    owner = db.relationship('User')

    def to_dict(self, include_content=False, include_owner=False):
        data = dict(id=self.id, title=self.title,
                    kind='template' if self.expires_at else 'permanent',
                    created_at=self.created_at.isoformat()+'Z',
                    updated_at=self.updated_at.isoformat()+'Z',
                    expires_at=self.expires_at.isoformat()+'Z' if self.expires_at else None)
        if include_content:
            data.update(content=self.content, original_name=self.original_name, airlines=self.airlines)
        if include_owner:
            data.update(user_id=self.user_id, email=self.owner.email)
        return data


class SavedTarget(db.Model):
    """Permanent, account-scoped names for reusable target lists."""
    __tablename__ = 'saved_targets'
    __table_args__ = (db.UniqueConstraint('user_id', 'category', 'name_key', name='uq_saved_target_name'),)
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    category = db.Column(db.String(12), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    name_key = db.Column(db.String(600), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return dict(id=self.id, name=self.name)
