"""
MeshBot - Meshtastic TCP 连接服务
在独立线程中运行 TCPInterface，通过 Qt 信号与 GUI 通信
"""

import threading
from PySide6.QtCore import QObject, Signal, Slot, QThread
from pubsub import pub


class MeshService(QObject):
    """Meshtastic 连接服务"""

    # 信号（使用 object 避免跨线程 Shiboken dict 转换问题）
    connected = Signal(object)          # 连接成功，传递本机节点信息
    disconnected = Signal()             # 断开连接
    message_received = Signal(object)   # 收到消息
    nodes_updated = Signal(object)      # 节点列表更新
    channels_updated = Signal(object)   # 频道列表更新
    ack_received = Signal(object)       # 收到 ACK/NAK {"id": int, "ack": bool, "from": int}
    error = Signal(str)                 # 错误信息

    def __init__(self, parent=None):
        super().__init__(parent)
        self._interface = None
        self._worker_thread = None
        self._is_connected = False
        self._nodes_cache = {}
        self._channels_cache = []

    @property
    def is_connected(self) -> bool:
        return self._is_connected

    @property
    def interface(self):
        return self._interface

    @property
    def nodes(self) -> dict:
        """获取所有节点 {num: node_dict}"""
        if self._interface and self._interface.nodesByNum:
            return dict(self._interface.nodesByNum)
        return self._nodes_cache

    @property
    def channels(self) -> list:
        """获取频道列表"""
        if self._interface and hasattr(self._interface, 'localNode'):
            try:
                node = self._interface.localNode
                if node and node.channels:
                    result = []
                    for ch in node.channels:
                        from meshtastic import channel_pb2
                        role = channel_pb2.Channel.Role.Name(ch.role)
                        if role != "DISABLED":
                            result.append({
                                "index": ch.index,
                                "role": role,
                                "name": ch.settings.name or ("Primary" if ch.index == 0 else f"Channel {ch.index}"),
                            })
                    self._channels_cache = result
            except Exception:
                pass
        return self._channels_cache

    @Slot(str, int)
    def connect(self, host: str, port: int):
        """在后台线程中连接 Meshtastic 设备"""
        if self._is_connected:
            self.error.emit("已经连接，请先断开")
            return
        self._worker_thread = threading.Thread(
            target=self._connect_worker, args=(host, port), daemon=True
        )
        self._worker_thread.start()

    def _connect_worker(self, host: str, port: int):
        """线程中的连接逻辑"""
        try:
            from meshtastic.tcp_interface import TCPInterface

            # 订阅消息
            pub.subscribe(self._on_mesh_receive, "meshtastic.receive")
            pub.subscribe(self._on_mesh_connection, "meshtastic.connection")

            self._interface = TCPInterface(
                hostname=host, portNumber=port, connectNow=True
            )

            self._is_connected = True

            # 获取本机节点信息
            my_info = self._interface.getMyNodeInfo() or {}
            self.connected.emit(my_info)

            # 缓存节点列表
            if self._interface.nodesByNum:
                self._nodes_cache = dict(self._interface.nodesByNum)
                self.nodes_updated.emit(self._nodes_cache)

            # 获取频道
            _ = self.channels  # 触发缓存
            self.channels_updated.emit(self._channels_cache)

        except ConnectionRefusedError:
            self.error.emit(f"连接被拒绝: {host}:{port}")
            self._cleanup_subscriptions()
        except TimeoutError:
            self.error.emit(f"连接超时: {host}:{port}")
            self._cleanup_subscriptions()
        except Exception as e:
            self.error.emit(f"连接失败: {type(e).__name__}: {e}")
            self._cleanup_subscriptions()

    @Slot()
    def disconnect(self):
        """断开连接"""
        if self._interface:
            try:
                self._interface.close()
            except Exception:
                pass
            self._interface = None
        self._is_connected = False
        self._cleanup_subscriptions()
        self.disconnected.emit()

    def _cleanup_subscriptions(self):
        """清理 pubsub 订阅"""
        try:
            pub.unsubscribe(self._on_mesh_receive, "meshtastic.receive")
        except Exception:
            pass
        try:
            pub.unsubscribe(self._on_mesh_connection, "meshtastic.connection")
        except Exception:
            pass

    def _on_mesh_receive(self, packet, interface):
        """Meshtastic 收到消息回调（在 meshtastic 线程中调用）"""
        try:
            msg_info = {
                "from": packet.get("from", 0),
                "to": packet.get("to", 0),
                "text": packet.get("decoded", {}).get("text", ""),
                "channel": packet.get("channel", 0),
                "id": packet.get("id", 0),
                "rxTime": packet.get("rxTime", 0),
                "fromId": packet.get("fromId", ""),
                "toId": packet.get("toId", ""),
                "portnum": packet.get("decoded", {}).get("portnum", 0),
            }

            # 尝试获取发送者名称
            if self._interface and self._interface.nodesByNum:
                from_num = msg_info["from"]
                node = self._interface.nodesByNum.get(from_num, {})
                user = node.get("user", {})
                msg_info["fromName"] = user.get("longName", f"!{from_num:08x}")
                msg_info["fromShortName"] = user.get("shortName", "")

            self.message_received.emit(msg_info)

            # 同时更新节点缓存
            if self._interface and self._interface.nodesByNum:
                self._nodes_cache = dict(self._interface.nodesByNum)
                self.nodes_updated.emit(self._nodes_cache)

        except Exception as e:
            self.error.emit(f"消息处理异常: {e}")

    def _on_mesh_connection(self, interface, topic=pub.AUTO_TOPIC):
        """Meshtastic 连接状态变化回调"""
        pass  # 连接断开由 close() 处理

    def send_text(self, text: str, destination_id: str = "^all", channel_index: int = 0,
                  on_ack=None):
        """发送文本消息到 Mesh 网络

        Args:
            text: 消息文本
            destination_id: 目标节点 ID（默认广播 ^all）
            channel_index: 频道索引（默认 0，即主频道）
            on_ack: ACK 回调函数 callback(ack_dict)，在 meshtastic 线程中调用
        """
        if not self._is_connected or not self._interface:
            self.error.emit("未连接，无法发送消息")
            return
        try:
            from meshtastic import portnums_pb2

            def _ack_handler(packet):
                """meshtastic 内部 ACK 回调"""
                try:
                    decoded = packet.get("decoded", {})
                    ack_info = {
                        "id": packet.get("id", 0),
                        "ack": decoded.get("success", True),
                        "from": packet.get("from", 0),
                    }
                    self.ack_received.emit(ack_info)
                    if on_ack:
                        on_ack(ack_info)
                except Exception as e:
                    self.error.emit(f"ACK 处理异常: {e}")

            # 使用 sendData 而非 sendText，以支持 onResponse 回调
            self._interface.sendData(
                text.encode("utf-8"),
                destinationId=destination_id,
                portNum=portnums_pb2.PortNum.TEXT_MESSAGE_APP,
                wantAck=True,
                channelIndex=channel_index,
                onResponse=_ack_handler,
                onResponseAckPermitted=True,
            )
        except Exception as e:
            self.error.emit(f"发送失败: {e}")

    def get_node_id_by_index(self, index: int) -> str | None:
        """根据列表序号获取节点 ID"""
        nodes = self.nodes
        for i, (num, node) in enumerate(nodes.items()):
            if i == index:
                user = node.get("user", {})
                return user.get("id", f"!{num:08x}")
        return None

    def get_channel_name(self, index: int) -> str:
        """根据频道序号获取频道名"""
        for ch in self.channels:
            if ch["index"] == index:
                return ch["name"]
        return f"CH{index}"

    @property
    def my_node_num(self) -> int:
        """获取本机节点编号"""
        if self._interface and self._interface.myInfo:
            return self._interface.myInfo.my_node_num
        return 0
