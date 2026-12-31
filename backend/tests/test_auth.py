"""Tests for RouteMind salted scrypt auth, signed bearer tokens, and Demo Guest sessions."""

import uuid

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import UserAccount


def test_signup_login_me_and_demo_session():
    email = f"qa-{uuid.uuid4().hex[:8]}@routemind.test"
    with TestClient(app) as client:
        # 1. Demo guest session works with zero signup
        demo = client.post("/api/auth/demo")
        assert demo.status_code == 200
        demo_body = demo.json()
        assert demo_body["user"]["is_demo"] is True
        me_demo = client.get("/api/auth/me", headers={"Authorization": f"Bearer {demo_body['token']}"})
        assert me_demo.status_code == 200
        assert me_demo.json()["email"] == "demo@routemind.ai"

        # 2. Invalid/missing token rejected
        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": "Bearer bad.token"}).status_code == 401

        # 3. Signup creates account with hashed password (never returned)
        up = client.post(
            "/api/auth/signup",
            json={"name": "QA Tester", "email": email, "password": "strongpassword123", "company": "TestCorp"},
        )
        assert up.status_code == 201
        up_body = up.json()
        assert up_body["user"]["email"] == email
        assert "password_hash" not in up_body["user"]
        assert up_body["user"]["is_demo"] is False

        # 4. Duplicate signup rejected
        dup = client.post(
            "/api/auth/signup",
            json={"name": "QA Tester", "email": email, "password": "strongpassword123"},
        )
        assert dup.status_code == 409

        # 5. Wrong password rejected; correct login succeeds
        bad_login = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
        assert bad_login.status_code == 401

        ok_login = client.post("/api/auth/login", json={"email": email, "password": "strongpassword123"})
        assert ok_login.status_code == 200
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {ok_login.json()['token']}"})
        assert me.status_code == 200
        assert me.json()["name"] == "QA Tester"

        # 6. Cleanup temp test user
        with SessionLocal() as db:
            row = db.query(UserAccount).filter(UserAccount.email == email).first()
            if row:
                db.delete(row)
                db.commit()
