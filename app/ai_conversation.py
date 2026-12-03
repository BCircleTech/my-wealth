from csv_database import create_csv_database, CsvDatabase
from app_config import DATA_DIR
import time_services

# Path
CONVERSATIONS_DIR = DATA_DIR / "conversations"
CONVERSATIONS_FILE = DATA_DIR / "conversations.csv"


# CSV headers
CONVERSATION_COLUMNS = (
    "title-string",
    "datetime-datetime",
)
CONVERSATION_LINE_COLUMNS = (
    "role-string",
    "content-base64",
)

# Initialize data
CONVERSATIONS_DIR.mkdir(parents=True, exist_ok=True)
if not CONVERSATIONS_FILE.exists():
    create_csv_database(CONVERSATIONS_FILE, CONVERSATION_COLUMNS)


CONVERSATIONS_DB = CsvDatabase(CONVERSATIONS_FILE)
CONVERSATION_LINES_DBS = {}
for conversation_id in [conversation["id"] for conversation in CONVERSATIONS_DB.read_multiple()["data"]]:
    CONVERSATION_LINES_DBS[conversation_id] = CsvDatabase(CONVERSATIONS_DIR / f"{conversation_id}.csv")


def create_conversation(system_prompt: str) -> int:
    # 创建新对话，返回对话 ID

    conversation_id = CONVERSATIONS_DB.create({
        "title": "",
        "datetime": time_services.get_current_utc()
    })
    create_csv_database(CONVERSATIONS_DIR / f"{conversation_id}.csv", CONVERSATION_LINE_COLUMNS)
    CONVERSATION_LINES_DBS[conversation_id] = CsvDatabase(CONVERSATIONS_DIR / f"{conversation_id}.csv")
    CONVERSATION_LINES_DBS[conversation_id].create({
        "role": "system",
        "content": system_prompt,
    })

    return conversation_id


def read_conversation_list():
    return CONVERSATIONS_DB.read_multiple()["data"]


def add_user_message(
    conversation_id: int,
    content: str,
) -> list[dict[str, str]] | None:
    # 追加一条用户消息，返回完整对话

    if not CONVERSATIONS_DB.exists(conversation_id):
        return None

    CONVERSATION_LINES_DBS[conversation_id].create({
        "role": "user",
        "content": content,
    })

    conversation_lines = CONVERSATION_LINES_DBS[conversation_id].read_multiple()["data"]

    messages = [
        {
            "role": line["role"],
            "content": line["content"],
        }
        for line in conversation_lines
    ]

    return messages


def add_assistant_message(
    conversation_id: int,
    content: str,
) -> list[dict[str, str]] | None:
    # 追加一条 AI 消息，返回完整对话

    if not CONVERSATIONS_DB.exists(conversation_id):
        return None

    CONVERSATION_LINES_DBS[conversation_id].create({
        "role": "assistant",
        "content": content,
    })

    conversation_lines = CONVERSATION_LINES_DBS[conversation_id].read_multiple()["data"]

    messages = [
        {
            "role": line["role"],
            "content": line["content"],
        }
        for line in conversation_lines
    ]

    return messages
