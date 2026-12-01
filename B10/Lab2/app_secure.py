import os
from functools import wraps

import jwt
from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman

app = Flask(__name__)
JWT_SECRET = os.environ["JWT_SECRET"]
DB_URL = os.environ["DATABASE_URL"]
app.config["DEBUG"] = False

Talisman(
    app,
    force_https=True,
    strict_transport_security=True,
    content_security_policy={"default-src": "'none'"},
)


def verified_claims():
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        return None
    try:
        claims = jwt.decode(
            authorization[7:],
            JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        if not isinstance(claims["sub"], str) or not claims["sub"]:
            return None
        return claims
    except jwt.PyJWTError:
        return None


def client_key():
    claims = verified_claims()
    if claims is not None:
        return "u:" + claims["sub"]
    return "ip:" + get_remote_address()


limiter = Limiter(
    client_key,
    app=app,
    storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "redis://redis:6379"),
)


def jwt_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not request.headers.get("Authorization", "").startswith("Bearer "):
            return jsonify(err="missing token"), 401
        g.user = verified_claims()
        if g.user is None:
            return jsonify(err="invalid token"), 401
        return fn(*args, **kwargs)

    return wrapped


@app.post("/items")
@limiter.limit("10/minute")
@jwt_required
def create_item():
    body = request.get_json(silent=True)
    name = body.get("name") if isinstance(body, dict) else None
    if not isinstance(name, str) or not 1 <= len(name) <= 64:
        return {"err": "invalid name"}, 400
    return {"id": 42, "name": name}, 201
