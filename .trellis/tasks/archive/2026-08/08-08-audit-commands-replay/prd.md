# 审计命令日志与录屏回放功能开发

## Goal

开发并修复审计模块：命令日志（CommandAuditor）正确记录用户执行的命令；录屏回放（SessionRecording）在审计页可交互播放；审计时间统一为 UTC+8（北京时间）。

## Confirmed Facts

- 命令审计原实现挂载在 SSH 输出方向、依赖提示符正则，实测零记录 → 改为用户输入方向按回车解析
- 录屏数据（时间戳序列帧）后端正常写入，前端需要播放器（播放/暂停/停止/进度/倍速）
- 审计时间原为 UTC（`func.now()` / `utcnow()`），需统一 UTC+8

## Requirements

- [x] 命令审计：从用户输入流提取命令（回车分隔、过滤控制序列），会话结束 flush
- [x] 审计页命令弹窗：行号 + 命令数统计
- [x] 审计页回放播放器：播放/暂停/停止/进度条 seek/倍速(0.5-4x)/时间显示
- [x] 全部业务时间默认 UTC+8（models default=utc8_now，ended_at/last_sync_at 同步）

## Acceptance Criteria

- [x] WebShell 会话后 command_logs 有命令记录（实测 echo/ls/date 均入库）
- [x] 回放接口返回时间戳帧，前端可交互播放
- [x] 审计显示时间为北京时间（实测 17:10 而非 09:10）

## Notes

- 新增 `app/utils/time_utils.py`（TZ_UTC8 + utc8_now）
- 时间戳帧仍为录屏相对时间（秒），与会话绝对时间无关
