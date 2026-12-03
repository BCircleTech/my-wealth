
import threading
import queue
from litellm import completion
from app_config import APP_CONFIG, AI_AGENT_CONFIG


_agent_task_queue = queue.Queue()
_agent_result_queue = queue.Queue()
_agent_lock = threading.Lock()
_agent_thread = None


_ai_api_key = APP_CONFIG["litellm"].get("api_key")
_ai_model = APP_CONFIG["litellm"].get("model")
_ai_timeout = APP_CONFIG["litellm"].get("timeout")

_ai_system_prompt = AI_AGENT_CONFIG["system_prompt"]


def _agent_worker():
    print("AI Agent 线程已开启...")

    while True:
        task = _agent_task_queue.get()

        try:
            if task is None:
                break

            # AI Agent main loop.
            print("收到任务")
            if (_ai_api_key is None or _ai_api_key == "" or
                    _ai_model is None or _ai_model == "" or
                    _ai_timeout is None):
                raise RuntimeError("未正确配置AI模型")

            messages = [
                {
                    "role": "system",
                    "content": _ai_system_prompt
                },
                {
                    "role": "user",
                    "content": task
                },
            ]

            response = completion(
                api_key=_ai_api_key,
                model=_ai_model,
                messages=messages,
                timeout=_ai_timeout
            )

            best_message = response.choices[0].message

            if best_message.role != "assistant":
                raise RuntimeError("Unexpected response role")

            result = {
                "task": task,
                "success": True,
                "data": best_message.content,
                "error": None
            }

        except Exception as error:
            print(f"AI Agent 执行异常: {error}")

            result = {
                "task": task,
                "success": False,
                "data": None,
                "error": str(error)
            }

        finally:
            _agent_task_queue.task_done()

        _agent_result_queue.put(result)

    print("AI Agent 线程已停止...")


def submit_task(task):
    if not isinstance(task, str):
        raise TypeError("task must be a str")

    _agent_task_queue.put(task)


def get_result():
    try:
        return _agent_result_queue.get_nowait()
    except queue.Empty:
        return None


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
