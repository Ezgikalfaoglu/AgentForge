from concurrent.futures import ThreadPoolExecutor
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import routes
from backend.core.state import ProjectState
from backend.database import Database, ProjectNotFound
from backend.schemas.models import ProjectRequest, ProjectSession


@pytest.fixture
def db(tmp_path):
    database = Database(str(tmp_path / 'delete.db'))
    database.save(ProjectState(session=ProjectSession(
        id='pj_delete', title='Saved project', favorite=True, status='completed',
        request=ProjectRequest(description='Build a project with saved metadata.'),
    )))
    return database


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setattr(routes, 'db', lambda: db)
    monkeypatch.setattr(routes, '_live', {})
    monkeypatch.setattr(routes, '_tasks', {})
    monkeypatch.setattr(routes, '_deleted_live', {})
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as test_client:
        yield test_client


def test_delete_undo_preserves_full_state_and_list(client, db):
    original = db.load('pj_delete')
    response = client.delete('/api/projects/pj_delete')
    assert response.status_code == 200
    receipt = response.json()
    assert time.time() < receipt['undo_expires_at'] <= time.time() + 5
    assert client.get('/api/projects/history').json() == []
    assert client.get('/api/projects/pj_delete').status_code == 404
    assert client.delete('/api/projects/pj_delete').status_code == 404
    assert client.post('/api/projects/pj_delete/undo-delete', json={'undo_token': 'wrong'}).status_code == 404
    body = {'undo_token': receipt['undo_token']}
    assert client.post('/api/projects/pj_delete/undo-delete', json=body).status_code == 200
    assert db.load('pj_delete') == original
    assert db.load('pj_delete').session.favorite is True
    assert client.post('/api/projects/pj_delete/undo-delete', json=body).status_code == 404


def test_expired_undo_and_late_save_cannot_recreate_project(client, db):
    original = db.load('pj_delete')
    receipt = client.delete('/api/projects/pj_delete').json()
    with db._conn() as conn:
        conn.execute('UPDATE deleted_sessions SET expires_at=? WHERE id=?', (time.time() - 1, 'pj_delete'))
    assert client.post('/api/projects/pj_delete/undo-delete', json={
        'undo_token': receipt['undo_token'],
    }).status_code == 410
    db.save(original)
    assert db.load('pj_delete') is None
    with db._conn() as conn:
        assert conn.execute('SELECT state_json FROM deleted_sessions').fetchone()[0] is None


def test_live_session_detaches_and_reattaches_on_undo(client, db):
    live = db.load('pj_delete')
    routes._live['pj_delete'] = live
    live.fix_rounds = 2
    receipt = client.delete('/api/projects/pj_delete').json()
    assert 'pj_delete' not in routes._live
    live.fix_rounds = 3
    db.save(live)
    assert db.load('pj_delete') is None
    assert client.post('/api/projects/pj_delete/undo-delete', json={
        'undo_token': receipt['undo_token'],
    }).status_code == 200
    assert routes._live['pj_delete'] is live
    assert db.load('pj_delete').fix_rounds == 3


def test_concurrent_delete_and_undo_are_serialized(db):
    def delete_once(_):
        try:
            return db.delete('pj_delete')[0]
        except ProjectNotFound:
            return None

    with ThreadPoolExecutor(max_workers=4) as pool:
        tokens = [token for token in pool.map(delete_once, range(4)) if token]
    assert len(tokens) == 1

    def restore_once(_):
        try:
            db.restore('pj_delete', tokens[0])
            return True
        except ProjectNotFound:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(restore_once, range(4))) == 1
    assert db.load('pj_delete').session.favorite is True
