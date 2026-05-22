"""
AsyncTest 用户体系登录验证
对接公司 AsyncTest 平台的认证接口，验证用户 Token/Session。
"""

import httpx
from config import ASYNCTEST_AUTH_URL


async def verify_token(token: str) -> dict | None:
    """
    验证 AsyncTest 用户 Token。
    返回用户信息 dict 或 None（验证失败）。
    """
    if not ASYNCTEST_AUTH_URL:
        # 开发模式：未配置验证 URL 时直接放行
        return {"username": "dev_user", "role": "admin"}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                ASYNCTEST_AUTH_URL,
                headers={"Authorization": f"Bearer {token}"},
            )
            resp.raise_for_status()
            data = resp.json()
            return {
                "username": data.get("username", ""),
                "role": data.get("role", "user"),
            }
    except Exception as e:
        print(f"[auth] AsyncTest 验证失败：{e}")
        return None
