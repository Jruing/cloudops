"""asyncssh 代理连接封装：凭据解密、超时、连接管理。"""
import asyncio
import json
import re
import time

import asyncssh

from app.core.config import settings
from app.core.security import decrypt_credential
from app.models.asset import Server
from app.models.user import User
from app.models.webshell import CommandLog, SessionRecording, WebShellSession

# 会话并发计数（进程内简单限流）
_active_sessions = 0
_active_lock = asyncio.Lock()


async def acquire_slot() -> bool:
    """尝试获取并发会话名额。"""
    global _active_sessions
    async with _active_lock:
        if _active_sessions >= settings.MAX_CONCURRENT_SESSIONS:
            return False
        _active_sessions += 1
        return True


async def release_slot() -> None:
    global _active_sessions
    async with _active_lock:
        _active_sessions = max(0, _active_sessions - 1)


async def connect_server(
    server: Server, credential_id: int | None = None, db=None
) -> asyncssh.SSHClientConnection:
    """建立 SSH 连接。

    - credential_id 提供时：使用该账号凭据（用户名/密码/私钥取自 server_credentials）
    - 缺省：回退使用服务器主账号凭据（servers.ssh_username + ssh_credential_encrypted）
    """
    username = server.ssh_username
    credential = None
    credential_type = server.credential_type

    if credential_id is not None and db is not None:
        from app.models.asset import ServerCredential

        cred = db.get(ServerCredential, credential_id)
        if cred is None or cred.server_id != server.id:
            raise RuntimeError("凭据不存在或不属于该服务器")
        if not cred.credential_encrypted:
            raise RuntimeError("该账号未配置凭据")
        username = cred.username
        credential = decrypt_credential(cred.credential_encrypted)
        credential_type = cred.credential_type
    else:
        if not server.ssh_credential_encrypted:
            raise RuntimeError("该服务器未配置 SSH 凭据")
        credential = decrypt_credential(server.ssh_credential_encrypted)

    kwargs: dict = {
        "host": server.ip,
        "port": server.ssh_port,
        "username": username,
        "known_hosts": None,  # MVP：跳过 host key 校验
        "connect_timeout": settings.SSH_CONNECT_TIMEOUT,
    }
    if credential_type == "private_key":
        kwargs["client_keys"] = [credential]
    else:
        kwargs["password"] = credential
    return await asyncssh.connect(**kwargs)

def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return ""


class CommandAuditor:
    """命令审计：从用户输入流中提取命令。

    原理：用户通过 WebShell 输入的内容会经过 ws_to_ssh 转发给 SSH。
    命令在输入流中以回车（\\r 或 \\n）结束；过滤掉终端控制序列
    （方向键、退格等），回车前的可打印文本即一条命令。

    注意：只在【用户输入方向】调用 feed()，不要在 SSH 输出方向调用——
    输出方向是命令回显，无法可靠分离提示符与命令。
    """

    # 终端控制序列：ESC [ ... 字母、退格、方向键等
    _CTRL_RE = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07]*\x07|\x7f|[\x00-\x08\x0b\x0c\x0e-\x1f]")

    def __init__(self, session_id: int, db_factory):
        self.session_id = session_id
        self.db_factory = db_factory
        self._buffer = ""

    def feed(self, text: str) -> None:
        self._buffer += text
        # 以回车/换行分割出完整命令
        while True:
            idx = -1
            for sep in ("\r\n", "\r", "\n"):
                i = self._buffer.find(sep)
                if i != -1 and (idx == -1 or i < idx):
                    idx = i
            if idx == -1:
                break
            raw = self._buffer[:idx]
            self._buffer = self._buffer[idx + (2 if self._buffer[idx : idx + 2] == "\r\n" else 1) :]
            cmd = self._CTRL_RE.sub("", raw).strip()
            if cmd:
                self._record(cmd)

    def flush(self) -> None:
        """会话结束时处理缓冲区剩余内容（可能没有回车结尾）。"""
        cmd = self._CTRL_RE.sub("", self._buffer).strip()
        self._buffer = ""
        if cmd:
            self._record(cmd)

    def _record(self, cmd: str) -> None:
        db = self.db_factory()
        try:
            db.add(CommandLog(session_id=self.session_id, command=cmd[:4000]))
            db.commit()
        except Exception:  # noqa: BLE001 - 审计失败不影响会话
            db.rollback()
        finally:
            db.close()

class RecordingWriter:
    """录屏回放数据：按 [时间戳, 输出] 序列追加写入。"""

    def __init__(self, session_id: int, db_factory):
        self.session_id = session_id
        self.db_factory = db_factory
        self._frames: list[list] = []
        self._start = time.time()

    def feed(self, text: str) -> None:
        if not text:
            return
        self._frames.append([round(time.time() - self._start, 3), text])

    def flush(self) -> None:
        if not self._frames:
            return
        db = self.db_factory()
        try:
            db.add(
                SessionRecording(
                    session_id=self.session_id,
                    data=json.dumps(self._frames),
                    format="seq",
                )
            )
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
        finally:
            db.close()


def create_session_record(
    db, user: User, server: Server, ssh_username: str = ""
) -> WebShellSession:
    sess = WebShellSession(
        user_id=user.id,
        server_id=server.id,
        ssh_username=ssh_username or server.ssh_username,
        status="active",
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return sess
