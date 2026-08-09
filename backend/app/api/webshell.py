"""WebShell API：WebSocket 终端连接、审计查询（会话/命令/回放）。"""
import asyncio
import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.deps import allowed_credential_ids, get_current_user, has_resource, require_permission
from app.core.security import decode_access_token
from app.db.session import SessionLocal, get_db
from app.models.asset import Server
from app.models.user import User
from app.models.webshell import CommandLog, SessionRecording, WebShellSession
from app.utils.time_utils import fmt_dt, utc8_now
from app.schemas.base import ok
from app.services.ssh_proxy import (
    CommandAuditor,
    RecordingWriter,
    acquire_slot,
    connect_server,
    create_session_record,
    release_slot,
)

router = APIRouter(prefix="/api/webshell", tags=["webshell"])


async def _auth_user(token: str | None, db: Session) -> User:
    """WebSocket 场景下的用户鉴权（token 经 query 传递）。"""
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")
    subject = decode_access_token(token)
    if subject is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已失效")
    user = db.get(User, int(subject))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不可用")
    return user


@router.websocket("/connect")
async def webshell_connect(
    websocket: WebSocket, server_id: int, token: str = "", credential_id: int = 0
):
    db = SessionLocal()
    user: User | None = None
    server: Server | None = None
    ssh_conn = None
    ssh_proc = None
    session_record = None
    auditor: CommandAuditor | None = None
    recorder: RecordingWriter | None = None
    try:
        user = await _auth_user(token, db)
        if not has_resource(user, "server", server_id):
            await websocket.close(code=4403, reason="无权访问该服务器")
            return
        server = db.get(Server, server_id)
        if server is None:
            await websocket.close(code=4404, reason="服务器不存在")
            return
        # 账号维度校验：主账号（credential_id=0）恒可用；非 0 必须在角色允许集合内
        if credential_id and credential_id not in allowed_credential_ids(db, user, server_id):
            await websocket.close(code=4403, reason="无权使用该账号")
            return
        if not await acquire_slot():
            await websocket.close(code=4429, reason="并发会话数已达上限")
            return
        await websocket.accept()

        try:
            ssh_conn = await connect_server(
                server,
                credential_id=credential_id or None,
                db=db,
            )
        except Exception as exc:  # noqa: BLE001
            await websocket.send_json({"type": "error", "message": f"SSH 连接失败: {exc}"})
            await websocket.close()
            return

        # 确定实际 SSH 登录用户（指定凭据 → 该账号用户名；缺省 → 主账号）
        ssh_username = server.ssh_username
        if credential_id:
            from app.models.asset import ServerCredential

            cred = db.get(ServerCredential, credential_id)
            if cred and cred.server_id == server.id:
                ssh_username = cred.username

        session_record = create_session_record(db, user, server, ssh_username)
        auditor = CommandAuditor(session_record.id, SessionLocal)
        recorder = RecordingWriter(session_record.id, SessionLocal)

        # 创建交互式 shell 进程（伪终端）
        ssh_proc = await ssh_conn.create_process(
            term_type="xterm-256color", term_size=(120, 30)
        )

        async def ws_to_ssh() -> None:
            """WebSocket 客户端输入 → SSH。"""
            while True:
                msg = await websocket.receive_text()
                try:
                    data = json.loads(msg)
                except json.JSONDecodeError:
                    data = {"type": "input", "data": msg}
                if data.get("type") == "resize":
                    ssh_proc.change_terminal_size(
                        int(data.get("cols", 120)), int(data.get("rows", 30))
                    )
                elif data.get("type") == "input":
                    text = data.get("data", "")
                    ssh_proc.stdin.write(text)
                    await ssh_proc.stdin.drain()
                    if auditor:
                        auditor.feed(text)
                    if recorder:
                        recorder.feed(text)

        # 两个方向并发
        task_ws = asyncio.create_task(ws_to_ssh())
        async def pump_ssh_output() -> None:
            try:
                while True:
                    data = await ssh_proc.stdout.read(8192)
                    if not data:
                        break
                    text = data if isinstance(data, str) else data.decode("utf-8", "replace")
                    await websocket.send_text(text)
                    if recorder:
                        recorder.feed(text)
            except Exception:  # noqa: BLE001
                pass
        pump_task = asyncio.create_task(pump_ssh_output())

        try:
            # 等 SSH 输出泵结束或 WebSocket 断开
            done, _ = await asyncio.wait(
                [pump_task, task_ws], return_when=asyncio.FIRST_COMPLETED
            )
        except (WebSocketDisconnect, asyncio.CancelledError):
            pass
        finally:
            for t in (pump_task, task_ws):
                t.cancel()
            if ssh_proc:
                ssh_proc.close()
            if ssh_conn:
                ssh_conn.close()
            if session_record:
                session_record.ended_at = utc8_now()
                session_record.status = "closed"
                db.commit()
            if auditor:
                auditor.flush()
            if recorder:
                recorder.flush()
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        pass
    finally:
        await release_slot()
        db.close()


# ── 审计查询 REST ─────────────────────────────────────────────────────


@router.get("/sessions")
def list_sessions(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit:view")),
    ip: str = "",
    username: str = "",
    start_begin: str = "",
    start_end: str = "",
    page: int = 1,
    page_size: int = 20,
):
    """审计会话列表，支持按 IP / 用户名 / 开始时间范围过滤 + 分页。"""
    if page < 1:
        page = 1
    if page_size < 1 or page_size > 200:
        page_size = 20

    query = db.query(WebShellSession)

    # 按用户名过滤（先查出匹配用户 id）
    if username:
        users = db.query(User).filter(User.username.like(f"%{username}%")).all()
        user_ids = [u.id for u in users]
        if not user_ids:
            return ok({"total": 0, "items": []})
        query = query.filter(WebShellSession.user_id.in_(user_ids))

    # 按开始时间范围过滤（yyyy-mm-dd hh:mm:ss，转 datetime 比较）
    if start_begin:
        try:
            query = query.filter(
                WebShellSession.started_at >= datetime.strptime(start_begin, "%Y-%m-%d %H:%M:%S")
            )
        except ValueError:
            raise HTTPException(status_code=400, detail="开始时间格式应为 yyyy-mm-dd hh:mm:ss")
    if start_end:
        try:
            query = query.filter(
                WebShellSession.started_at <= datetime.strptime(start_end, "%Y-%m-%d %H:%M:%S")
            )
        except ValueError:
            raise HTTPException(status_code=400, detail="开始时间格式应为 yyyy-mm-dd hh:mm:ss")

    sessions = query.order_by(WebShellSession.id.desc()).all()

    # IP 过滤在 Python 层（server_ip 来自关联表）
    if ip:
        filtered = []
        for s in sessions:
            server = db.get(Server, s.server_id)
            if server and ip in (server.ip or ""):
                filtered.append(s)
        sessions = filtered

    total = len(sessions)
    start = (page - 1) * page_size
    page_sessions = sessions[start : start + page_size]

    result = []
    for s in page_sessions:
        user = db.get(User, s.user_id)
        server = db.get(Server, s.server_id)
        result.append(
            {
                "id": s.id,
                "username": user.username if user else str(s.user_id),
                "ssh_username": s.ssh_username or "",
                "server_name": server.name if server else str(s.server_id),
                "server_ip": server.ip if server else "",
                "started_at": fmt_dt(s.started_at),
                "ended_at": fmt_dt(s.ended_at),
                "status": s.status,
            }
        )
    return ok({"total": total, "items": result})


@router.get("/sessions/{session_id}/commands")
def session_commands(
    session_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit:view")),
):
    logs = (
        db.query(CommandLog)
        .filter(CommandLog.session_id == session_id)
        .order_by(CommandLog.id)
        .all()
    )
    return ok(
        [
            {
                "id": l.id,
                "command": l.command,
                "executed_at": fmt_dt(l.executed_at),
            }
            for l in logs
        ]
    )


@router.get("/sessions/{session_id}/recording")
def session_recording(
    session_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit:view")),
):
    rec = (
        db.query(SessionRecording)
        .filter(SessionRecording.session_id == session_id)
        .order_by(SessionRecording.id)
        .first()
    )
    if rec is None:
        return ok({"frames": [], "format": "seq"})
    try:
        frames = json.loads(rec.data)
    except json.JSONDecodeError:
        frames = []
    return ok({"frames": frames, "format": rec.format})


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit:delete")),
):
    """删除审计会话及其关联的命令日志与录屏记录（释放磁盘）。"""
    session = db.get(WebShellSession, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    # 级联删除子表
    db.query(CommandLog).filter(CommandLog.session_id == session_id).delete()
    db.query(SessionRecording).filter(SessionRecording.session_id == session_id).delete()
    db.delete(session)
    db.commit()
    return ok(message="已删除")
