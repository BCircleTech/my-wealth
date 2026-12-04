from csv_database import create_csv_database, CsvDatabase
from app_config import DATA_DIR, AI_AGENT_CONFIG
import time_services

# Path
CONVERSATIONS_DIR = DATA_DIR / "conversations"
CONVERSATIONS_FILE = DATA_DIR / "conversations.csv"


# Read config
_CONVERSATION_TITLE_LENGTH = AI_AGENT_CONFIG["conversation_title_length"]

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


_conversations_db = CsvDatabase(CONVERSATIONS_FILE)
_conversation_lines_dbs = {}
for conversation_id in [conversation["id"] for conversation in _conversations_db.read_multiple()["data"]]:
    _conversation_lines_dbs[conversation_id] = CsvDatabase(CONVERSATIONS_DIR / f"{conversation_id}.csv")


def _conversation_title(first_message: str) -> str:
    title = next(
        (line.strip() for line in first_message.splitlines() if line.strip()),
        "",
    )
    title_length = max(0, _CONVERSATION_TITLE_LENGTH)

    if len(title) <= title_length:
        return title
    if title_length <= 3:
        return title[:title_length]
    return f"{title[:title_length - 3]}..."


def create_conversation(system_prompt: str, first_message: str) -> int:
    # 创建新对话，返回对话 ID

    conversation_id = _conversations_db.create({
        "title": _conversation_title(first_message),
        "datetime": time_services.get_current_utc()
    })
    create_csv_database(CONVERSATIONS_DIR / f"{conversation_id}.csv", CONVERSATION_LINE_COLUMNS)
    _conversation_lines_dbs[conversation_id] = CsvDatabase(CONVERSATIONS_DIR / f"{conversation_id}.csv")
    _conversation_lines_dbs[conversation_id].create({
        "role": "system",
        "content": system_prompt,
    })

    return conversation_id


def read_conversation_list():
    return _conversations_db.read_multiple()["data"]


def read_conversation_history(conversation_id: int):
    if not _conversations_db.exists(conversation_id):
        return None
    filters = {"role": lambda v: v == CONVERSATION_ROLE_USER or v == CONVERSATION_ROLE_ASSISTANT}
    return _conversation_lines_dbs[conversation_id].read_multiple(filters=filters)["data"]


def add_message(
    role: str,
    conversation_id: int,
    content: str,
) -> list[dict[str, str]] | None:

    if not _conversations_db.exists(conversation_id):
        return None

    _conversation_lines_dbs[conversation_id].create({
        "role": role,
        "content": content,
    })

    conversation_lines = _conversation_lines_dbs[conversation_id].read_multiple()["data"]

    messages = [
        {
            "role": line["role"],
            "content": line["content"],
        }
        for line in conversation_lines
    ]

    return messages
