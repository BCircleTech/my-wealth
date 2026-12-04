import queue
import threading
from litellm import completion
from app_config import AI_AGENT_CONFIG
import ai_conversation


_agent_task_queue = queue.Queue()
_agent_lock = threading.Lock()
_agent_thread = None
_agent_event_subscribers = set()
_agent_event_subscribers_lock = threading.Lock()

# Read config
_AI_API_KEY = AI_AGENT_CONFIG["litellm"].get("api_key")
_AI_MODEL = AI_AGENT_CONFIG["litellm"].get("model")
_AI_TIMEOUT = AI_AGENT_CONFIG["litellm"].get("timeout")
_AI_SYSTEM_PROMPT = AI_AGENT_CONFIG["system_prompt"]
_AI_ROLES = AI_AGENT_CONFIG["roles"]


def ai_roles() -> dict[str, str]:
    return _AI_ROLES


def _process_conversation_task(conversation_id: int, content: str) -> None:
    messages = ai_conversation.add_message(
        ai_conversation.CONVERSATION_ROLE_USER,
        conversation_id,
        content,
    )
    if messages is None:
        raise RuntimeError("对话不存在")

    _publish_event({
        "role": ai_conversation.CONVERSATION_ROLE_USER,
        "conversation_id": conversation_id,
        "content": content,
    })

    response = completion(
        api_key=_AI_API_KEY,
        model=_AI_MODEL,
        messages=messages,
        timeout=_AI_TIMEOUT
    )

    assistant_message = response.choices[0].message

    if assistant_message.role != "assistant" or assistant_message.content is None:
        raise RuntimeError("返回数据不正常")

    # 接收AI调用结果
    ai_conversation.add_message(
        ai_conversation.CONVERSATION_ROLE_ASSISTANT,
        conversation_id,
        assistant_message.content)

    _publish_event({
        "role": ai_conversation.CONVERSATION_ROLE_ASSISTANT,
        "conversation_id": conversation_id,
        "content": assistant_message.content,
    })


def _agent_worker():
    print("AI Agent 线程已开启...")

    while True:
        conversation_task = _agent_task_queue.get()
        conversation_id = None

        try:
            if conversation_task is None:
                break
            if (conversation_task["content"] is None or
                    conversation_task["content"] == ""):
                continue

            # AI Agent main loop.
            print("收到任务")
            if (_AI_API_KEY is None or _AI_API_KEY == "" or
                    _AI_MODEL is None or _AI_MODEL == "" or
                    _AI_TIMEOUT is None):
                raise RuntimeError("未正确配置AI模型")

            conversation_id = (
                ai_conversation.create_conversation(_AI_SYSTEM_PROMPT,
                                                    conversation_task["content"])
                if conversation_task["conversation_id"] is None
                else conversation_task["conversation_id"]
            )
            conversation_task["conversation_id"] = conversation_id

            _process_conversation_task(
                conversation_id,
                conversation_task["content"],
            )

        except Exception as error:
            if conversation_id is not None:
                _publish_event({
                    "role": "agent",
                    "conversation_id": conversation_id,
                    "content": f"错误: {error}",
                })
            print(f"AI Agent 执行异常: {error}")

        finally:
            _agent_task_queue.task_done()

    print("AI Agent 线程已停止...")


def _publish_event(event):
    with _agent_event_subscribers_lock:
        subscribers = tuple(_agent_event_subscribers)

    for event_queue in subscribers:
        event_queue.put(event)


def subscribe_to_events():
    event_queue = queue.Queue()
    with _agent_event_subscribers_lock:
        _agent_event_subscribers.add(event_queue)
    return event_queue


def unsubscribe_from_events(event_queue):
    with _agent_event_subscribers_lock:
        _agent_event_subscribers.discard(event_queue)


def submit_message(conversation_id: int | None, content: str) -> bool:
    if not isinstance(content, str):
        return False

    content = content.strip()
    if not content:
        return False

    _agent_task_queue.put({"conversation_id": conversation_id, "content": content})
    return True


def read_conversation_list():
    return ai_conversation.read_conversation_list()


def read_conversation_history(conversation_id: int):
    return ai_conversation.read_conversation_history(conversation_id)


def start_ai_agent():
    global _agent_thread

    with _agent_lock:
        if _agent_thread is not None and _agent_thread.is_alive():
            return

        _agent_thread = threading.Thread(
            target=_agent_worker,
            name="ai-agent",
            daemon=True
        )
        _agent_thread.start()


def stop_ai_agent():
    with _agent_lock:
        if _agent_thread is None or not _agent_thread.is_alive():
            return

        _agent_task_queue.put(None)
        _agent_thread.join()
