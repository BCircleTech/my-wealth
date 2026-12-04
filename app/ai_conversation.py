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

CONVERSATION_ROLE_USER = "user"
CONVERSATION_ROLE_ASSISTANT = "assistant"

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


def read_conversation_history(conversation_id: int):
    if not CONVERSATIONS_DB.exists(conversation_id):
        return None
    filters = {"role": lambda v: v == CONVERSATION_ROLE_USER or v == CONVERSATION_ROLE_ASSISTANT}
    return CONVERSATION_LINES_DBS[conversation_id].read_multiple(filters=filters)["data"]


def add_message(
    role: str,
    conversation_id: int,
    content: str,
) -> list[dict[str, str]] | None:

    if not CONVERSATIONS_DB.exists(conversation_id):
        return None

    CONVERSATION_LINES_DBS[conversation_id].create({
        "role": role,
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
