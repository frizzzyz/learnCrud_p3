"""Hashing kata sandi berlapis: HMAC-pepper -> scrypt -> Argon2id.

Parameter dipilih tinggi tetapi terukur. Hash tidak pernah "berhenti bisa
di-hash"; yang dijaga adalah biaya menebak satu kata sandi, supaya mahal bagi
penyerang dan tetap wajar bagi server saat login (target ~0,3-1 detik).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

from argon2.exceptions import HashingError, VerifyMismatchError
from argon2.low_level import Type, hash_secret_raw

from .config import APP_PEPPER, SESSION_EPOCH, SESSION_SECRET, SESSION_TTL

# scrypt: biaya memori ~128 MiB, cukup keras untuk GPU/ASIC.
SCRYPT_N = 2**17
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_MAXMEM = 256 * 1024 * 1024
DKLEN = 32

# Argon2id: 256 MiB, 4 lintasan, paralel 2. Ini lapisan kedua yang memakan
# waktu dan memori, jadi dua algoritma berbeda harus dipecahkan berurutan.
ARGON_MEMORY = 256 * 1024
ARGON_TIME = 4
ARGON_PARALLEL = 2

SCHEME = "v4"
# Harus sama di semua worker. Default diturunkan dari SESSION_SECRET supaya
# `--workers N` tidak membuat sesi saling ditolak. Ganti SESSION_EPOCH (atau
# SESSION_SECRET) untuk memaksa semua pengguna login ulang.
BOOT_ID = SESSION_EPOCH or hashlib.sha256(
    f"boot|{SESSION_SECRET}".encode()).hexdigest()[:16]


def _normalize(text: str) -> bytes:
    import unicodedata
    return unicodedata.normalize("NFKC", text).encode("utf-8")


def _peppered(secret: str, pepper: str) -> bytes:
    return hmac.new(pepper.encode("utf-8"), _normalize(secret), hashlib.sha256).digest()


def _scrypt(digest: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(digest, salt=salt, n=SCRYPT_N, r=SCRYPT_R,
                          p=SCRYPT_P, dklen=DKLEN, maxmem=SCRYPT_MAXMEM)


def _argon(secret: bytes, salt: bytes) -> bytes:
    return hash_secret_raw(secret, salt=salt, time_cost=ARGON_TIME,
                           memory_cost=ARGON_MEMORY, parallelism=ARGON_PARALLEL,
                           hash_len=DKLEN, type=Type.ID)


def hash_password(password: str) -> str:
    if not APP_PEPPER:
        raise ValueError("APP_PEPPER kosong. Jalankan: python security.py setup")
    salt_s = secrets.token_bytes(16)
    salt_a = secrets.token_bytes(16)
    scrypt_digest = _scrypt(_peppered(password, APP_PEPPER), salt_s)
    argon_digest = _argon(scrypt_digest, salt_a)
    return (
        f"{SCHEME}${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt_s.hex()}"
        f"${ARGON_MEMORY}${ARGON_TIME}${ARGON_PARALLEL}${salt_a.hex()}"
        f"${scrypt_digest.hex()}${argon_digest.hex()}"
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        (scheme, n, r, p, salt_s, memory, time_cost, parallel, salt_a,
         scrypt_hex, argon_hex) = stored.split("$")
        if scheme != SCHEME or not password or not APP_PEPPER:
            return False
        n, r, p = int(n), int(r), int(p)
        memory, time_cost, parallel = int(memory), int(time_cost), int(parallel)
        # Batasi parameter dari database supaya hash rusak tidak membuat server
        # menghabiskan memori.
        if not (2**14 <= n <= 2**20 and 1 <= r <= 16 and 1 <= p <= 4):
            return False
        if not (64 * 1024 <= memory <= 512 * 1024 and 1 <= time_cost <= 10
                and 1 <= parallel <= 4):
            return False
        if len(scrypt_hex) != DKLEN * 2 or len(argon_hex) != DKLEN * 2:
            return False
        scrypt_digest = _scrypt(_peppered(password, APP_PEPPER),
                                bytes.fromhex(salt_s))
        argon_digest = _argon(scrypt_digest, bytes.fromhex(salt_a))
    except (AttributeError, ValueError, TypeError, HashingError, MemoryError):
        return False
    if not hmac.compare_digest(scrypt_digest.hex(), scrypt_hex):
        return False
    return hmac.compare_digest(argon_digest.hex(), argon_hex)


_dummy_hash: str | None = None


def verify_dummy(password: str) -> bool:
    """Jalankan KDF yang sama saat email tidak ditemukan.

    Tanpa ini, email yang tidak terdaftar dijawab jauh lebih cepat daripada
    email yang ada, sehingga daftar akun bisa dipetakan dari waktu respons.
    """
    global _dummy_hash
    if not APP_PEPPER:
        return False
    if _dummy_hash is None:
        _dummy_hash = hash_password("dummy-password-timing-equalizer")
    return verify_password(password, _dummy_hash)


def _sign(payload: str) -> str:
    return hmac.new(SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()


def make_session(user_id: int, role: str, ttl: int = SESSION_TTL) -> str:
    now = time.time()
    expires = int(now + ttl)
    issued_ms = int(now * 1000)
    raw = f"{user_id}|{role}|{expires}|{issued_ms}|{BOOT_ID}"
    payload = base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")
    return f"{payload}.{_sign(payload)}"


def read_session(token: str | None) -> tuple[int, str, int] | None:
    if not token or "." not in token or not SESSION_SECRET:
        return None
    payload, _, signature = token.rpartition(".")
    if not hmac.compare_digest(_sign(payload), signature):
        return None
    try:
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)).decode()
        parts = raw.rsplit("|", 4)
        if len(parts) == 5:
            user_id, role, expires, issued_ms, boot = parts
        elif len(parts) == 4:
            # Token lama sebelum ada stempel waktu terbit.
            user_id, role, expires, boot = parts
            issued_ms = "0"
        else:
            return None
        if boot != BOOT_ID or int(expires) <= time.time():
            return None
    except (ValueError, UnicodeDecodeError):
        return None
    return int(user_id), role, int(issued_ms)


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)
