"""
MeshBot - 命令注册系统
结构化注册/分发命令，方便后期扩展
"""

import re
from dataclasses import dataclass, field
from typing import Callable, Awaitable
from datetime import datetime

# 微信消息中使用双换行确保显示
NL = "\n\n"


@dataclass
class CommandDef:
    """命令定义"""
    name: str                                # 命令名，如 "/help"
    handler: Callable                        # 处理函数 async (args: str, ctx: CommandContext) -> str
    help_text: str = ""                      # 帮助说明
    usage: str = ""                          # 用法示例


class CommandContext:
    """命令执行上下文，由 Router 注入"""

    def __init__(self, mesh_service=None, router_state=None):
        self.mesh_service = mesh_service     # MeshService 实例
        self.router_state = router_state or {}  # 路由状态 dict


class CommandRegistry:
    """命令注册表"""

    def __init__(self):
        self._commands: dict[str, CommandDef] = {}
        self._prefix_handlers: list[tuple[re.Pattern, Callable]] = []  # (pattern, handler)

    def register(self, name: str, handler: Callable, help_text: str = "", usage: str = ""):
        """注册一个精确匹配命令"""
        self._commands[name.lower()] = CommandDef(
            name=name.lower(), handler=handler, help_text=help_text, usage=usage,
        )

    def register_prefix(self, pattern: str, handler: Callable, help_text: str = "", usage: str = ""):
        r"""注册一个前缀匹配命令（如 /ch3 -> pattern='^/ch(d+)$'）"""
        self._prefix_handlers.append((re.compile(pattern, re.IGNORECASE), handler))

    def get(self, name: str) -> CommandDef | None:
        return self._commands.get(name.lower())

    def is_command(self, text: str) -> bool:
        """判断文本是否为命令（以 / 开头）"""
        return text.strip().startswith("/")

    async def dispatch(self, text: str, ctx: CommandContext) -> str | None:
        """分发命令，返回响应文本；如果不是命令返回 None"""
        text = text.strip()
        if not self.is_command(text):
            return None

        # 先尝试前缀匹配（如 /ch3, /node5）
        for pattern, handler in self._prefix_handlers:
            m = pattern.match(text)
            if m:
                try:
                    args = m.group(1) if m.lastindex else ""
                    return await handler(args, ctx)
                except Exception as e:
                    return f"命令执行失败: {e}"

        # 再尝试精确匹配
        parts = text.split(maxsplit=1)
        cmd_name = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        cmd = self._commands.get(cmd_name)
        if not cmd:
            return f"未知命令: {cmd_name}{NL}输入 /help 查看可用命令"

        try:
            result = await cmd.handler(args, ctx)
            return result
        except Exception as e:
            return f"命令执行失败: {e}"

    @property
    def commands(self) -> list[CommandDef]:
        return list(self._commands.values())


# ─────────────────────────────────────────────
#  内置命令
# ─────────────────────────────────────────────

def register_builtin_commands(registry: CommandRegistry):
    """注册所有内置命令"""

    async def cmd_help(args: str, ctx: CommandContext) -> str:
        """帮助信息"""
        lines = ["MeshBot 命令列表:", ""]
        lines.append(f"  /help    -  获取帮助和命令列表")
        lines.append(f"  /chli    -  获取频道列表")
        lines.append(f"  /ch<N>   -  设置当前频道 (如 /ch0, /ch3)")
        lines.append(f"  /nodeli  -  获取节点列表")
        lines.append(f"  /node<N> -  设置目标节点 (如 /node0, /node5)")
        return NL.join(lines)

    async def cmd_chli(args: str, ctx: CommandContext) -> str:
        """列出频道"""
        mesh = ctx.mesh_service
        if not mesh or not mesh.is_connected:
            return "Mesh 未连接，无法获取频道列表"
        channels = mesh.channels
        if not channels:
            return "未找到频道信息"
        state = ctx.router_state
        current = state.get("current_channel_index", 0)
        lines = ["频道列表:"]
        for ch in channels:
            marker = " <-- 当前" if ch["index"] == current else ""
            lines.append(f"[{ch['index']}] {ch['name']} ({ch['role']}){marker}")
        lines.append(f"使用 /ch<N> 切换频道")
        return NL.join(lines)

    async def cmd_ch(args: str, ctx: CommandContext) -> str:
        """设置当前频道（通过 /ch<N> 触发）"""
        args = args.strip()
        if not args:
            current = ctx.router_state.get("current_channel_index", 0)
            return f"当前频道: {current}{NL}使用 /ch<N> 切换频道"
        try:
            idx = int(args)
        except ValueError:
            return "频道序号必须是数字"
        mesh = ctx.mesh_service
        if mesh:
            valid_indices = [ch["index"] for ch in mesh.channels]
            if idx not in valid_indices:
                return f"无效频道序号: {idx}{NL}可用: {valid_indices}"
        ctx.router_state["current_channel_index"] = idx
        return f"已切换到频道 {idx}"

    async def cmd_nodeli(args: str, ctx: CommandContext) -> str:
        """列出节点"""
        mesh = ctx.mesh_service
        if not mesh or not mesh.is_connected:
            return "Mesh 未连接，无法获取节点列表"
        nodes = mesh.nodes
        if not nodes:
            return "未发现任何节点"
        state = ctx.router_state
        current_node = state.get("current_node_id")
        lines = ["节点列表:"]
        for i, (num, node) in enumerate(nodes.items()):
            user = node.get("user", {})
            name = user.get("longName", "?")
            node_id = user.get("id", f"!{num:08x}")
            hw = user.get("hwModel", "?")
            snr = node.get("snr")
            snr_str = f"{snr}dB" if snr is not None else "-"
            lh = node.get("lastHeard")
            time_str = datetime.fromtimestamp(lh).strftime("%H:%M:%S") if lh else "-"
            marker = " <--" if node_id == current_node else ""
            lines.append(f"[{i}] {name} ({hw}) SNR:{snr_str} {time_str}{marker}  ID:{node_id}")
        lines.append(f"使用 /node<N> 设置目标节点")
        return NL.join(lines)

    async def cmd_node(args: str, ctx: CommandContext) -> str:
        """设置目标节点（通过 /node<N> 触发）"""
        args = args.strip()
        if not args:
            current = ctx.router_state.get("current_node_id", "^all")
            return f"当前目标节点: {current}{NL}使用 /node<N> 设置目标"
        try:
            idx = int(args)
        except ValueError:
            return "节点序号必须是数字"
        mesh = ctx.mesh_service
        if not mesh or not mesh.is_connected:
            return "Mesh 未连接"
        node_id = mesh.get_node_id_by_index(idx)
        if not node_id:
            return f"无效节点序号: {idx}{NL}使用 /nodeli 查看节点列表"
        ctx.router_state["current_node_id"] = node_id
        # 查找节点名称
        nodes = mesh.nodes
        name = "?"
        for i, (num, node) in enumerate(nodes.items()):
            if i == idx:
                name = node.get("user", {}).get("longName", "?")
                break
        return f"已设置目标节点: [{idx}] {name} ({node_id})"

    # 注册精确匹配命令
    registry.register("/help", cmd_help, "获取帮助和命令列表")
    registry.register("/chli", cmd_chli, "获取频道列表")
    registry.register("/nodeli", cmd_nodeli, "获取节点列表")

    # 注册前缀匹配命令：/ch0, /ch3, /node0, /node5 ...
    registry.register_prefix(r"^/ch(\d+)$", cmd_ch, "设置频道", usage="/ch<N>")
    registry.register_prefix(r"^/node(\d+)$", cmd_node, "设置节点", usage="/node<N>")
