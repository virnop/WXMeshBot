"""
MeshBot - WeChat ClawBot 服务
在独立线程中运行 asyncio 事件循环，封装 wechat-clawbot API
"""

import asyncio
import threading
from PySide6.QtCore import QObject, Signal, Slot, QMetaObject, Qt, Q_ARG

from wechat_clawbot.auth.login_qr import (
    start_weixin_login_with_qr,
    wait_for_weixin_login,
)
from wechat_clawbot.api.client import WeixinApiOptions, get_updates
from wechat_clawbot.messaging.send import (
    send_message_weixin,
    MessageItemType,
)
from wechat_clawbot.storage.sync_buf import (
    get_sync_buf_file_path,
    load_get_updates_buf,
    save_get_updates_buf,
)

API_BASE_URL = "https://ilinkai.weixin.qq.com"
BOT_TYPE = "3"


def _extract_text(item_list):
    """从消息列表中提取文本"""
    if not item_list:
        return ""
    for item in item_list:
        if item.type == MessageItemType.TEXT and item.text_item and item.text_item.text:
            return str(item.text_item.text)
    return ""


def _extract_voice_info(item_list):
    """从消息列表中提取语音信息，返回 dict 或 None"""
    if not item_list:
        return None
    for item in item_list:
        if item.type == MessageItemType.VOICE and item.voice_item:
            vi = item.voice_item
            media = vi.media
            return {
                "text": vi.text,  # 可能已有转写文本
                "audio_url": media.full_url if media else None,
                "sample_rate": vi.sample_rate or 16000,
                "duration_ms": vi.playtime or 0,
            }
    return None


def _get_msg_type_name(item_list):
    """获取消息类型名称"""
    if not item_list:
        return "unknown"
    type_map = {1: "text", 2: "image", 3: "voice", 4: "file", 5: "video"}
    types = []
    for item in item_list:
        types.append(type_map.get(item.type, f"type_{item.type}"))
    return ",".join(types)


class WeChatService(QObject):
    """WeChat ClawBot 服务"""

    # 信号
    qr_ready = Signal(str)           # 二维码 URL 就绪
    bound = Signal(object)           # 绑定成功，传递 session
    message_received = Signal(object) # 收到消息 {from_user, text, msg_type, context_token, ...}
    expired = Signal()               # 会话过期
    error = Signal(str)              # 错误

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread = None
        self._loop = None
        self._session = None
        self._stop_event = None
        self._is_polling = False

    @property
    def is_bound(self) -> bool:
        return self._session is not None

    @property
    def session(self) -> dict | None:
        return self._session

    # ─────────────────────────────────────────────
    #  登录流程
    # ─────────────────────────────────────────────

    @Slot()
    def start_login(self):
        """启动二维码登录流程（在后台线程中执行）"""
        if self._thread and self._thread.is_alive():
            self.error.emit("已有任务在运行中")
            return
        self._thread = threading.Thread(target=self._run_login, daemon=True)
        self._thread.start()

    def _run_login(self):
        """线程中的登录逻辑"""
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(self._login_async())
        except Exception as e:
            self.error.emit(f"登录异常: {e}")
        finally:
            loop.close()

    async def _login_async(self):
        """异步登录"""
        try:
            qr_result = await start_weixin_login_with_qr(
                api_base_url=API_BASE_URL, bot_type=BOT_TYPE,
            )
            if not qr_result.qrcode_url:
                self.error.emit(f"获取二维码失败: {qr_result.message}")
                return

            self.qr_ready.emit(qr_result.qrcode_url)

            login_result = await wait_for_weixin_login(
                session_key=qr_result.session_key,
                api_base_url=API_BASE_URL,
                bot_type=BOT_TYPE,
                verbose=False,
            )

            if not login_result.connected:
                self.error.emit(f"登录失败: {login_result.message}")
                return

            session = {
                "token": login_result.bot_token,
                "account_id": login_result.account_id,
                "base_url": login_result.base_url,
                "user_id": login_result.user_id,
            }
            self._session = session
            self.bound.emit(session)

        except Exception as e:
            self.error.emit(f"登录流程异常: {e}")

    # ─────────────────────────────────────────────
    #  消息轮询
    # ─────────────────────────────────────────────

    def start_polling(self, session: dict = None):
        """启动消息轮询（在后台线程中）"""
        if session:
            self._session = session
        if not self._session:
            self.error.emit("未绑定，无法启动轮询")
            return
        if self._is_polling:
            return

        self._thread = threading.Thread(target=self._run_polling, daemon=True)
        self._thread.start()

    def _run_polling(self):
        """线程中运行轮询事件循环"""
        self._loop = asyncio.new_event_loop()
        self._stop_event = asyncio.Event()
        try:
            self._loop.run_until_complete(self._poll_loop())
        except Exception as e:
            self.error.emit(f"轮询异常: {e}")
        finally:
            self._is_polling = False
            self._loop.close()
            self._loop = None

    async def _poll_loop(self):
        """异步轮询循环"""
        self._is_polling = True
        session = self._session
        base_url = session["base_url"]
        token = session["token"]
        account_id = session["account_id"]

        sync_file = get_sync_buf_file_path(account_id)
        get_updates_buf = load_get_updates_buf(sync_file) or ""
        consecutive_failures = 0

        while not self._stop_event.is_set():
            try:
                resp = await get_updates(
                    base_url=base_url,
                    token=token,
                    get_updates_buf=get_updates_buf,
                    timeout_ms=30000,
                )

                # 检查错误
                is_error = (resp.ret is not None and resp.ret != 0) or (
                    resp.errcode is not None and resp.errcode != 0
                )
                if is_error:
                    if resp.errcode == 4 or resp.ret == 4:
                        self._session = None
                        self.expired.emit()
                        return
                    consecutive_failures += 1
                    if consecutive_failures >= 5:
                        self.error.emit(f"轮询连续失败 {consecutive_failures} 次")
                        return
                    await asyncio.sleep(2)
                    continue

                consecutive_failures = 0

                # 保存同步缓冲
                if resp.get_updates_buf:
                    save_get_updates_buf(sync_file, resp.get_updates_buf)
                    get_updates_buf = resp.get_updates_buf

                # 处理消息
                if resp.msgs:
                    for msg in resp.msgs:
                        text = _extract_text(msg.item_list)
                        msg_type = _get_msg_type_name(msg.item_list)
                        voice_info = _extract_voice_info(msg.item_list) if msg_type == "voice" else None
                        msg_info = {
                            "from_user": msg.from_user_id or "unknown",
                            "text": text,
                            "msg_type": msg_type,
                            "context_token": msg.context_token or "",
                            "create_time_ms": msg.create_time_ms or 0,
                            "voice_info": voice_info,  # 语音消息时包含音频信息
                        }
                        self.message_received.emit(msg_info)

            except asyncio.CancelledError:
                return
            except Exception as e:
                consecutive_failures += 1
                if consecutive_failures >= 5:
                    self.error.emit(f"轮询异常过多: {e}")
                    return
                await asyncio.sleep(2)

    def stop_polling(self):
        """停止轮询"""
        if self._stop_event and self._loop:
            self._loop.call_soon_threadsafe(self._stop_event.set)
        self._is_polling = False

    # ─────────────────────────────────────────────
    #  发送消息
    # ─────────────────────────────────────────────

    def send_message(self, to: str, text: str, context_token: str = None):
        """发送消息到微信用户（在后台线程中执行）"""
        if not self._session:
            self.error.emit("未绑定，无法发送")
            return
        threading.Thread(
            target=self._send_worker, args=(to, text, context_token), daemon=True
        ).start()

    def _send_worker(self, to: str, text: str, context_token: str = None):
        """线程中发送消息"""
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(self._send_async(to, text, context_token))
        except Exception as e:
            self.error.emit(f"发送失败: {e}")
        finally:
            loop.close()

    async def _send_async(self, to: str, text: str, context_token: str = None):
        """异步发送"""
        opts = WeixinApiOptions(
            base_url=self._session["base_url"],
            token=self._session["token"],
            context_token=context_token,
        )
        result = await send_message_weixin(to=to, text=text, opts=opts)
        return result

    # ─────────────────────────────────────────────
    #  解绑
    # ─────────────────────────────────────────────

    @Slot()
    def unbind(self):
        """解绑微信"""
        self.stop_polling()
        self._session = None
