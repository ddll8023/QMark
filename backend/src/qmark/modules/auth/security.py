"""口令哈希与会话令牌：只依赖标准库，不引第三方加密包。"""

import base64
import hashlib
import hmac
import secrets

# scrypt 参数取 n=2^14：单次约几十毫秒，抬高离线爆破成本又不明显拖慢登录。
_ALGO = "scrypt"
_N = 2**14
_R = 8
_P = 1
_SALT_BYTES = 16
_KEY_BYTES = 32


def hash_password(password: str) -> str:
    """生成 `scrypt$n$r$p$salt$hash` 的可存储串，盐与摘要走 urlsafe base64。"""
    salt = secrets.token_bytes(_SALT_BYTES)
    key = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=_KEY_BYTES)
    return "$".join(
        (
            _ALGO,
            str(_N),
            str(_R),
            str(_P),
            base64.urlsafe_b64encode(salt).decode(),
            base64.urlsafe_b64encode(key).decode(),
        )
    )


def verify_password(password: str, stored: str) -> bool:
    """按存储串自带的参数重算摘要并定长比较；格式异常一律判失败，不抛给调用方。"""
    try:
        algo, n, r, p, salt_text, key_text = stored.split("$")
        if algo != _ALGO:
            return False
        salt = base64.urlsafe_b64decode(salt_text)
        expected = base64.urlsafe_b64decode(key_text)
        actual = hashlib.scrypt(
            password.encode(), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def new_token() -> str:
    """生成下发给浏览器的随机会话令牌。"""
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    """令牌只存摘要：库或日志泄露时无法直接复用会话。"""
    return hashlib.sha256(token.encode()).hexdigest()
