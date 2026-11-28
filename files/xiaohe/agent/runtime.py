"""AgentRuntime：ReAct 循环、权限确认、取消与工具执行。"""
from __future__ import annotations

import json
from typing import Callable, Iterator, List, Optional, Protocol

from abilities.llm.base import LLMProvider
from agent.tools.cancellation import use_cancel_checker
from agent.tools.registry import ToolRegistry
from core import config

PERMISSION_ASK = "ask"
PERMISSION_FULL = "full"
CancelChecker = Optional[Callable[[], bool]]
ActivityCallback = Optional[Callable[[str], None]]

_TOOL_LABELS = {
    "read_file": "文件读取",
    "write_file": "文件写入",
    "system_info": "系统信息查询",
    "get_user_info": "长期记忆查询",
    "save_user_info": "长期记忆更新",
    "execute_python": "Python 脚本执行",
    "execute_powershell": "PowerShell 命令执行",
}


class ConversationMemory(Protocol):
    """AgentRuntime 所需的最小会话记忆接口。"""

    def messages(self) -> List[dict]:
        ...

    def snapshot(self) -> List[dict]:
        ...

    def restore(self, messages: List[dict]) -> None:
        ...

    def add_user(self, content: str) -> None:
        ...

    def add_assistant(self, content: str) -> None:
        ...

    def append(self, message: dict) -> None:
        ...


class AgentRuntime:
    """ReAct 循环运行时。"""

    def __init__(
        self,
        llm: LLMProvider,
        registry: ToolRegistry,
        memory: ConversationMemory,
        max_iterations: Optional[int] = None,
        permission_mode: str = PERMISSION_ASK,
    ) -> None:
        self._llm = llm
        self._registry = registry
        self._memory = memory
        self._max_iterations = (
            max_iterations if max_iterations is not None
            else config.max_iterations()
        )
        self._permission_mode = permission_mode
        self.pending: Optional[List[dict]] = None

    def set_permission_mode(self, mode: str) -> None:
        self._permission_mode = mode

    def permission_mode(self) -> str:
        return self._permission_mode

    def has_pending(self) -> bool:
        return self.pending is not None

    def run(self, user_text: str) -> str:
        """非流式执行一轮对话。"""
        if self.has_pending():
            return self._pending_prompt()

        self._memory.add_user(user_text)

        for _ in range(self._max_iterations):
            result = self._llm.generate(
                self._memory.messages(),
                tools=self._registry.openai_schemas() or None,
            )
            tool_calls = result.get("tool_calls") or []
            if tool_calls:
                status = self._try_execute_tools(
                    tool_calls,
                    content=result.get("content") or "",
                )
                if status == "paused":
                    return self._pending_prompt()
                continue

            content = result.get("content") or ""
            self._memory.add_assistant(content)
            return content

        return self._fallback()

    def run_stream(
        self,
        user_text: str,
        is_cancelled: CancelChecker = None,
        on_activity: ActivityCallback = None,
    ) -> Iterator[str]:
        """流式执行一轮对话；取消时回滚本轮未提交的记忆。"""
        if self.has_pending():
            yield self._pending_prompt()
            return

        snapshot = self._memory.snapshot()
        self._memory.add_user(user_text)
        _notify(on_activity, "正在分析任务要求。")
        try:
            for iteration in range(self._max_iterations):
                if _is_cancelled(is_cancelled):
                    self._memory.restore(snapshot)
                    return

                _notify(
                    on_activity,
                    "正在请求模型分析任务。"
                    if iteration == 0
                    else "正在结合工具结果继续分析。",
                )
                parts: List[str] = []
                tool_calls: List[dict] = []
                answer_notified = False
                stream = self._llm.stream_with_tools(
                    self._memory.messages(),
                    tools=self._registry.openai_schemas() or None,
                )
                try:
                    for event in stream:
                        if _is_cancelled(is_cancelled):
                            self._memory.restore(snapshot)
                            return
                        event_type = event.get("type")
                        if event_type == "content":
                            content = event.get("content") or ""
                            if content:
                                if not answer_notified:
                                    _notify(on_activity, "正在生成回复。")
                                    answer_notified = True
                                parts.append(content)
                                yield content
                        elif event_type == "tool_calls":
                            tool_calls.extend(event.get("tool_calls") or [])
                finally:
                    _close_stream(stream)

                if _is_cancelled(is_cancelled):
                    self._memory.restore(snapshot)
                    return

                if tool_calls:
                    status = self._try_execute_tools(
                        tool_calls,
                        is_cancelled=is_cancelled,
                        content="".join(parts),
                        on_activity=on_activity,
                    )
                    if status == "paused":
                        yield self._pending_prompt()
                        return
                    if status == "cancelled":
                        self._memory.restore(snapshot)
                        return
                    continue

                content = "".join(parts)
                if content:
                    self._memory.add_assistant(content)
                    return

            if _is_cancelled(is_cancelled):
                self._memory.restore(snapshot)
                return
            yield self._fallback()
        except GeneratorExit:
            self._memory.restore(snapshot)
            raise
        except Exception:
            self._memory.restore(snapshot)
            raise

    def resolve_pending(
        self,
        confirmed: bool,
        is_cancelled: CancelChecker = None,
        on_activity: ActivityCallback = None,
    ) -> str:
        """处理待确认操作：确认后执行，取消则丢弃。"""
        if not self.has_pending():
            return "当前没有待确认的操作。"
        if not confirmed:
            self.pending = None
            reply = "已取消操作。"
            self._memory.add_assistant(reply)
            return reply

        tool_calls = self.pending or []
        self.pending = None
        _notify(on_activity, "正在执行你确认的操作。")
        if self._execute_tools(
            tool_calls,
            is_cancelled=is_cancelled,
            on_activity=on_activity,
        ):
            reply = "已停止执行。"
            self._memory.add_assistant(reply)
            return reply
        if _is_cancelled(is_cancelled):
            reply = "已停止执行。"
            self._memory.add_assistant(reply)
            return reply

        for _ in range(self._max_iterations):
            _notify(on_activity, "正在整理操作结果。")
            result = self._llm.generate(
                self._memory.messages(),
                tools=self._registry.openai_schemas() or None,
            )
            if _is_cancelled(is_cancelled):
                reply = "已停止执行。"
                self._memory.add_assistant(reply)
                return reply

            tool_calls = result.get("tool_calls") or []
            if tool_calls:
                status = self._try_execute_tools(
                    tool_calls,
                    is_cancelled=is_cancelled,
                    content=result.get("content") or "",
                    on_activity=on_activity,
                )
                if status == "paused":
                    return self._pending_prompt()
                if status == "cancelled":
                    reply = "已停止执行。"
                    self._memory.add_assistant(reply)
                    return reply
                continue

            content = result.get("content") or ""
            self._memory.add_assistant(content)
            return content
        return self._fallback()

    def _try_execute_tools(
        self,
        tool_calls: List[dict],
        *,
        is_cancelled: CancelChecker = None,
        content: str = "",
        on_activity: ActivityCallback = None,
    ) -> str:
        """预检并执行工具，返回 executed / paused / rejected / cancelled。"""
        if _is_cancelled(is_cancelled):
            return "cancelled"

        forbidden_names = set()
        confirm_names = set()
        for tool_call in tool_calls:
            name, arguments = _normalize_tool_call(tool_call)
            try:
                if self._registry.is_forbidden(name, arguments):
                    forbidden_names.add(name)
            except Exception:
                # 风险检查失败时按禁止操作处理。
                forbidden_names.add(name)
            try:
                needs_confirmation = self._registry.needs_confirmation(
                    name, arguments
                )
            except Exception:
                needs_confirmation = True
            if needs_confirmation:
                confirm_names.add(name)

        if forbidden_names:
            _notify(on_activity, "检测到禁止操作，正在调整处理方式。")
            self._record_rejected_batch(
                tool_calls,
                forbidden_names,
                content=content,
            )
            return "rejected"

        if self._permission_mode == PERMISSION_ASK and confirm_names:
            _notify(on_activity, "这一步需要你确认后才能继续。")
            self.pending = list(tool_calls)
            return "paused"

        if _is_cancelled(is_cancelled):
            return "cancelled"
        self._execute_tools(
            tool_calls,
            is_cancelled=is_cancelled,
            content=content,
            on_activity=on_activity,
        )
        return "cancelled" if _is_cancelled(is_cancelled) else "executed"

    def _execute_tools(
        self,
        tool_calls: List[dict],
        *,
        is_cancelled: CancelChecker = None,
        content: str = "",
        on_activity: ActivityCallback = None,
    ) -> bool:
        """执行工具并写回完整 tool 消息组，返回是否被取消。"""
        self._memory.append(_assistant_tool_message(tool_calls, content))
        cancelled = False
        with use_cancel_checker(is_cancelled):
            for index, tool_call in enumerate(tool_calls):
                name, arguments = _normalize_tool_call(tool_call)
                if cancelled or _is_cancelled(is_cancelled):
                    cancelled = True
                    output = "错误：操作已取消。"
                else:
                    _notify(on_activity, _tool_start_text(name, arguments))
                    try:
                        output = self._registry.call(name, arguments)
                    except Exception as exc:  # noqa: BLE001
                        output = f"错误：{exc}"
                    cancelled = _is_cancelled(is_cancelled)
                    if not cancelled:
                        _notify(
                            on_activity,
                            _tool_result_text(
                                name,
                                failed=str(output).startswith("错误"),
                            ),
                        )
                self._memory.append({
                    "role": "tool",
                    "tool_call_id": f"call_{index}",
                    "content": str(output),
                })
        return cancelled

    def _record_rejected_batch(
        self,
        tool_calls: List[dict],
        forbidden_names: set,
        *,
        content: str,
    ) -> None:
        """为整批调用写入一致的拒绝结果，避免悬空 tool_call_id。"""
        self._memory.append(_assistant_tool_message(tool_calls, content))
        for index, tool_call in enumerate(tool_calls):
            name, _ = _normalize_tool_call(tool_call)
            output = (
                "错误：该操作被拒绝执行（禁止操作）。"
                if name in forbidden_names
                else "未执行：同一批工具调用中包含禁止操作。"
            )
            self._memory.append({
                "role": "tool",
                "tool_call_id": f"call_{index}",
                "content": output,
            })

    def _pending_prompt(self) -> str:
        if not self.pending:
            return "当前没有待确认的操作。"
        lines = ["检测到需要确认的工具调用。确认后将依次执行以下全部操作："]
        for tool_call in self.pending:
            name, arguments = _normalize_tool_call(tool_call)
            try:
                needs_confirmation = self._registry.needs_confirmation(
                    name, arguments
                )
            except Exception:
                needs_confirmation = True
            marker = "需确认" if needs_confirmation else "同批执行"
            lines.append(f"- {name}（{marker}）：{_format_arguments(arguments)}")
        lines.append("请回复「确认」继续，或「取消」放弃。")
        return "\n".join(lines)

    def _fallback(self) -> str:
        reply = "抱歉，处理中遇到问题，请稍后再试。"
        self._memory.add_assistant(reply)
        return reply


def _assistant_tool_message(tool_calls: List[dict], content: str) -> dict:
    """构造包含完整 tool_calls 的 assistant 消息。"""
    normalized = [_normalize_tool_call(tool_call) for tool_call in tool_calls]
    return {
        "role": "assistant",
        "content": content or None,
        "tool_calls": [
            {
                "id": f"call_{index}",
                "type": "function",
                "function": {
                    "name": name,
                    "arguments": _dumps(arguments),
                },
            }
            for index, (name, arguments) in enumerate(normalized)
        ],
    }


def _normalize_tool_call(tool_call: dict) -> tuple[str, dict]:
    name = str(tool_call.get("name", ""))
    arguments = tool_call.get("arguments", {})
    if not isinstance(arguments, dict):
        arguments = {}
    return name, arguments


def _format_arguments(arguments: dict) -> str:
    text = _dumps(arguments)
    return text if len(text) <= 160 else text[:157] + "..."


def _is_cancelled(checker: CancelChecker) -> bool:
    return bool(checker and checker())


def _notify(callback: ActivityCallback, text: str) -> None:
    if not callback:
        return
    try:
        callback(text)
    except Exception:
        # 状态展示失败不能中断当前任务。
        return


def _tool_start_text(name: str, arguments: dict) -> str:
    target = _short_target(arguments)
    if name == "read_file":
        return f"我先读取文件：{target}。" if target else "我先读取文件。"
    if name == "write_file":
        return f"我先写入文件：{target}。" if target else "我先写入文件。"
    if name == "system_info":
        return "我先查看系统信息。"
    if name == "get_user_info":
        return (
            f"我先查询长期记忆中的「{target}」。"
            if target else "我先查询长期记忆。"
        )
    if name == "save_user_info":
        return (
            f"我先更新长期记忆中的「{target}」。"
            if target else "我先更新长期记忆。"
        )
    if name == "execute_python":
        return "我先运行 Python 脚本。"
    if name == "execute_powershell":
        return "我先执行 PowerShell 命令。"
    return f"我先执行工具：{name}。"


def _tool_result_text(name: str, *, failed: bool) -> str:
    label = _TOOL_LABELS.get(name, name)
    if failed:
        return f"{label}时出错，我正在分析原因。"
    return f"{label}完成，我继续整理。"


def _short_target(arguments: dict) -> str:
    for key in ("path", "key"):
        value = arguments.get(key)
        if not value:
            continue
        text = str(value).replace("\\", "/").rstrip("/")
        text = text.rsplit("/", 1)[-1] if key == "path" else text
        return text if len(text) <= 40 else text[:37] + "..."
    return ""


def _close_stream(stream) -> None:
    close = getattr(stream, "close", None)
    if callable(close):
        close()


def _dumps(arguments: dict) -> str:
    return json.dumps(arguments, ensure_ascii=False, default=str)
