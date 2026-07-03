"""
MeshBot - 消息路由
连接 WeChat ClawBot 和 Meshtastic，实现双向消息桥接
"""

import asyncio
import threading
import tempfile
import os
from datetime import datetime
from PySide6.QtCore import QObject, Signal, Slot

from app.commands import CommandRegistry, CommandContext, register_builtin_commands

# 消息长度限制（微信单条消息上限较高，放宽限制）
MAX_MESSAGE_LENGTH = 500


def _truncate(text: str, max_len: int = MAX_MESSAGE_LENGTH) -> str:
    """截断消息长度"""
    if len(text) <= max_len:
        return text
    return text[:max_len] + "\n[消息已截断]"


class MessageRouter(QObject):
    """消息路由器：WeChat ClawBot <-> Meshtastic"""

    # 转发给 GUI 的日志信号
    log = Signal(str)

    def __init__(self, wechat_service, mesh_service, parent=None):
        super().__init__(parent)
        self.wechat = wechat_service
        self.mesh = mesh_service

        # 路由状态
        self.state = {
            "current_channel_index": 0,
            "current_node_id": "^all",        # 默认广播
            "last_from_user": None,            # 最近微信消息发送者
            "last_context_token": None,        # 最近消息的 context_token
        }

        # 命令系统
        self.cmd_registry = CommandRegistry()
        register_builtin_commands(self.cmd_registry)

        # 连接信号
        self.wechat.message_received.connect(self._on_wechat_message)
        self.mesh.message_received.connect(self._on_mesh_message)
        self.mesh.ack_received.connect(self._on_mesh_ack)

    # ─────────────────────────────────────────────
    #  WeChat -> Mesh
    # ─────────────────────────────────────────────

    @Slot(object)
    def _on_wechat_message(self, msg):
        """处理从微信收到的消息"""
        from_user = msg.get("from_user", "unknown")
        text = msg.get("text", "").strip()
        msg_type = msg.get("msg_type", "unknown")
        context_token = msg.get("context_token", "")
        voice_info = msg.get("voice_info")

        # 更新路由状态
        self.state["last_from_user"] = from_user
        self.state["last_context_token"] = context_token

        ts = datetime.now().strftime("%H:%M:%S")
        self.log.emit(f"[{ts}] WeChat <- {from_user}: {text or '[非文本消息]'}")

        # 处理不同类型的消息
        if msg_type in ("image", "file", "video"):
            self._reply_wechat("MeshBot不支持发送图片和文件")
            return

        if msg_type == "voice":
            self._handle_voice_message(voice_info)
            return

        # 非文本消息不处理
        if msg_type != "text" or not text:
            self._reply_wechat("[不支持的消息类型] 目前仅支持文本消息")
            return

        # 检查消息长度
        if len(text) > MAX_MESSAGE_LENGTH:
            self._reply_wechat(f"MeshBot消息超过长度限制，最大支持长度{MAX_MESSAGE_LENGTH}")
            return

        # 检查是否为命令
        if self.cmd_registry.is_command(text):
            self._handle_command(text)
            return

        # 普通消息 -> 转发到 Mesh
        self._forward_to_mesh(text)

    def _handle_command(self, text: str):
        """处理命令消息（在后台线程中执行）"""
        import threading
        threading.Thread(
            target=self._run_command, args=(text,), daemon=True
        ).start()

    def _handle_voice_message(self, voice_info):
        """处理语音消息：Whisper转文字后发送"""
        if not voice_info:
            self._reply_wechat("[语音消息] 无法获取音频信息")
            return

        # 如果已有转写文本，直接使用
        if voice_info.get("text"):
            text = voice_info["text"].strip()
            self.log.emit(f"[Voice] 已有转写文本: {text}")
            if text:
                self._forward_to_mesh(text)
                return

        # 否则用 Whisper 转写
        audio_url = voice_info.get("audio_url")
        if not audio_url:
            self._reply_wechat("[语音消息] 无法获取音频链接")
            return

        self.log.emit(f"[Voice] 开始 Whisper 转写...")
        self._reply_wechat("[语音消息] 正在转写中...")

        import threading
        threading.Thread(
            target=self._transcribe_voice, args=(audio_url,), daemon=True
        ).start()

    def _transcribe_voice(self, audio_url: str):
        """在后台线程中下载音频并用 Whisper 转写"""
        try:
            import httpx
            import whisper

            # 下载音频
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(audio_url)
                resp.raise_for_status()
                audio_data = resp.content

            # 保存到临时文件
            with tempfile.NamedTemporaryFile(suffix=".silk", delete=False) as f:
                f.write(audio_data)
                temp_path = f.name

            try:
                # 加载 Whisper 模型（使用 base 模型平衡速度和准确度）
                model = whisper.load_model("base")
                result = model.transcribe(temp_path, language="zh")
                text = result["text"].strip()

                self.log.emit(f"[Voice] Whisper 转写结果: {text}")
                if text:
                    self._forward_to_mesh(text)
                else:
                    self._reply_wechat("[语音消息] Whisper 转写结果为空")
            finally:
                os.unlink(temp_path)

        except ImportError as e:
            self.log.emit(f"[Voice] 缺少依赖: {e}")
            self._reply_wechat(f"[语音消息] Whisper 未安装，无法转写语音")
        except Exception as e:
            self.log.emit(f"[Voice] 转写失败: {e}")
            self._reply_wechat(f"[语音消息] 转写失败: {e}")

    def _run_command(self, text: str):
        """线程中运行命令"""
        loop = asyncio.new_event_loop()
        try:
            ctx = CommandContext(
                mesh_service=self.mesh,
                router_state=self.state,
            )
            result = loop.run_until_complete(self.cmd_registry.dispatch(text, ctx))
            if result:
                self._reply_wechat(result)
                self.log.emit(f"[CMD] {text} -> {result[:50]}...")
        except Exception as e:
            self._reply_wechat(f"命令执行失败: {e}")
        finally:
            loop.close()

    def _forward_to_mesh(self, text: str):
        """将消息转发到 Mesh 网络"""
        if not self.mesh.is_connected:
            self._reply_wechat("Mesh 未连接，无法转发消息")
            self.log.emit("[Router] Mesh 未连接，消息未转发")
            return

        dest = self.state.get("current_node_id", "^all")
        ch = self.state.get("current_channel_index", 0)

        truncated = _truncate(text)

        def on_ack(ack_info):
            """ ACK 回调，在 meshtastic 线程中调用 """
            if ack_info.get("ack"):
                self._reply_wechat(f"[ACK] 消息已送达")
                self.log.emit(f"[Router] ACK 已收到")
            else:
                self._reply_wechat(f"[NAK] 消息发送失败")
                self.log.emit(f"[Router] NAK: 消息未送达")

        self.mesh.send_text(truncated, destination_id=dest, channel_index=ch, on_ack=on_ack)
        self.log.emit(f"[Router] -> Mesh (ch={ch}, to={dest}): {truncated}")

    # ─────────────────────────────────────────────
    #  Mesh -> WeChat
    # ─────────────────────────────────────────────

    @Slot(object)
    def _on_mesh_message(self, msg):
        """处理从 Mesh 收到的消息"""
        from_num = msg.get("from", 0)
        from_name = msg.get("fromName", f"!{from_num:08x}")
        from_short = msg.get("fromShortName", "")
        text = msg.get("text", "")
        channel = msg.get("channel", 0)
        to_num = msg.get("to", 0)
        portnum = msg.get("portnum", 0)

        # 只处理文本消息：portnum 可能是 int(1) 或 str("TEXT_MESSAGE_APP")
        is_text = (portnum == 1 or str(portnum) == "TEXT_MESSAGE_APP"
                   or "TEXT_MESSAGE" in str(portnum).upper())
        if not is_text or not text:
            return

        ts = datetime.now().strftime("%H:%M:%S")
        self.log.emit(f"[{ts}] Mesh <- {from_name} (ch={channel}): {text}")

        # 判断是直发消息还是广播消息
        my_num = self.mesh.my_node_num
        is_direct = (my_num and to_num == my_num)

        # 构造显示名称
        display_name = f"({from_short}){from_name}" if from_short else from_name

        if is_direct:
            # 直发: NODE:(短名)长名：
            header = f"NODE:{display_name}"
        else:
            # 广播: CH:频道名->(短名)长名：
            ch_name = self.mesh.get_channel_name(channel)
            header = f"CH:{ch_name}->{display_name}"

        formatted = f"{header}：\n\n{text}"
        self._reply_wechat(_truncate(formatted))

    @Slot(object)
    def _on_mesh_ack(self, ack_info):
        """处理 ACK/NAK 信号（仅用于日志，实际回复在 on_ack 回调中处理）"""
        is_ack = ack_info.get("ack", False)
        self.log.emit(f"[Mesh] {'ACK' if is_ack else 'NAK'} from {ack_info.get('from', 0):08x}")

    # ─────────────────────────────────────────────
    #  辅助方法
    # ─────────────────────────────────────────────

    def _reply_wechat(self, text: str):
        """回复微信消息给最近的发送者"""
        to = self.state.get("last_from_user")
        ctx_token = self.state.get("last_context_token")

        if not to:
            # 回退到绑定者
            session = self.wechat.session
            if session:
                to = session.get("user_id")
            if not to:
                self.log.emit("[Router] 无发送目标，消息丢弃")
                return

        self.wechat.send_message(to, _truncate(text), context_token=ctx_token)
