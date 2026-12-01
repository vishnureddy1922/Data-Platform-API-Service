from app.core.security import create_access_token, decode_token, hash_password, verify_password
from app.services.cache import Cache
from app.services.masking import mask_email


def test_password_hash_roundtrip():
    hashed = hash_password("S3cret!pass")
    assert hashed != "S3cret!pass"
    assert verify_password("S3cret!pass", hashed)
    assert not verify_password("wrong", hashed)


def test_token_roundtrip():
    token, ttl = create_access_token(42, "analyst")
    payload = decode_token(token)
    assert payload["sub"] == "42"
    assert payload["role"] == "analyst"
    assert ttl > 0


def test_mask_email():
    assert mask_email("jane.doe@example.com") == "j*******@example.com"
    assert mask_email("ab@x.io") == "a***@x.io"
    assert mask_email("bad") == "***"


def test_cache_disabled_is_noop():
    c = Cache(None, 60)
    c.set_json("k", {"a": 1})
    assert c.get_json("k") is None
    assert c.delete_prefix("k") == 0
    assert not c.ping()


def test_cache_fails_open_when_redis_unreachable():
    c = Cache("redis://127.0.0.1:1/0", 60)  # nothing listens on port 1
    assert c.get_json("k") is None
    c.set_json("k", {"a": 1})  # must not raise
