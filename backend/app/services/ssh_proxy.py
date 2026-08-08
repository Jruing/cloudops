"""asyncssh 代理连接封装：凭据解密、超时、连接管理。"""
import asyncio
import json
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


async def connect_server(server: Server) -> asyncssh.SSHClientConnection:
    """解密凭据并建立 SSH 连接。"""
    if not server.ssh_credential_encrypted:
        raise RuntimeError("该服务器未配置 SSH 凭据")
    credential = decrypt_credential(server.ssh_credential_encrypted)
    kwargs: dict = {
        "host": server.ip,
        "port": server.ssh_port,
        "username": server.ssh_username,
        "known_hosts": None,  # MVP：跳过 host key 校验
        "connect_timeout": settings.SSH_CONNECT_TIMEOUT,
    }
    if server.credential_type == "private_key":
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
    """尽力而为的命令审计：从终端输出流中识别用户输入的命令行。

    原理：SSH 伪终端回显用户输入。当检测到行首出现提示符模式
    （root@host:path# / $）时，把该行中提示符之后的内容视为一条命令。
    MVP 接受识别不精确的已知限制。
    """

    def __init__(self, session_id: int, db_factory):
        self.session_id = session_id
        self.db_factory = db_factory
        self._pending = ""

    def feed(self, text: str) -> None:
        import re

        self._pending += text
        lines = self._pending.split("\n")
        self._pending = lines.pop()  # 最后一段可能不完整，留待下轮
        prompt_re = re.compile(r"[\w@.\-]+:[\w./~\-]*(?:[#$]|>\s?)\s*")
        for line in lines:
            m = prompt_re.search(line)
            if m:
                cmd = line[m.end() :].strip()
                if cmd and not cmd.startswith("\x1b"):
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


def create_session_record(db, user: User, server: Server) -> WebShellSession:
    sess = WebShellSession(user_id=user.id, server_id=server.id, status="active")
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return sess
