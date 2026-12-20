import base64
import csv
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from copy import deepcopy
from datetime import datetime, timezone
from typing import Callable, Any
from zoneinfo import ZoneInfo
from threading import RLock, Lock


def _synchronized(method):
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapper


_create_database_lock = Lock()

FIELD_TYPES = {
    'int': {
        'normalize': lambda v: None if v is None else int(v),
        'serialize': lambda v: None if v is None else str(v),
        'deserialize': lambda v: None if v == '' else int(v),
    },
    'string': {
        'normalize': lambda v: None if v is None else str(v),
        'serialize': lambda v: None if v is None else str(v),
        'deserialize': lambda v: None if v == '' else str(v),
    },
    'base64': {
        'normalize': lambda v: None if v is None else str(v),
        'serialize': lambda v: None if v is None else base64.b64encode(v.encode('utf-8')).decode('ascii'),
        'deserialize': lambda v: None if v == '' else base64.b64decode(v, validate=True).decode('utf-8'),
    },
    'datetime': {
        'normalize': lambda v: None if (
            not isinstance(v, datetime) or
            v.tzinfo is None or
            v.utcoffset() is None
        ) else (
            v.astimezone(timezone.utc)
        ),
        'serialize': lambda v: None if v is None else v.isoformat(),
        'deserialize': lambda v: None if v == '' else datetime.fromisoformat(v),
    },
    'money': {
        'normalize': lambda v: None if not isinstance(v, Decimal) else (
            v.quantize(
                Decimal('0.0001'),
                rounding=ROUND_HALF_UP
            )
        ),
        'serialize': lambda v: None if v is None else str(v),
        'deserialize': lambda v: None if v == '' else Decimal(v).quantize(
            Decimal('0.0001'),
            rounding=ROUND_HALF_UP
        ),
    },
    'timezone': {
        'normalize': lambda v: None if not isinstance(v, ZoneInfo) else v,
        'serialize': lambda v: None if v is None else str(v),
        'deserialize': lambda v: None if v == '' else ZoneInfo(v),
    },
}

# 表头要以'列名-类型'的方式给出,并且不要包含列名为id的列,创建时会自动加上


def create_csv_database(path: Path, headers: tuple[str, ...]) -> bool:
    with _create_database_lock:
        headers_with_record_id = ['id-int']
        field_names = ['id']
        for column_definition in headers:
            field_name, value_type = column_definition.rsplit('-', 1)
            if field_name == '' or field_name in field_names or value_type not in FIELD_TYPES:
                return False
            field_names.append(field_name)
        headers_with_record_id.extend(headers)
        with path.open('w', encoding='utf-8-sig', newline='') as file_handle:
            csv_writer = csv.DictWriter(file_handle, fieldnames=headers_with_record_id)
            csv_writer.writeheader()
        return True


class CsvDatabase:

    def __init__(self, path: Path):
        self._lock = RLock()
        self.path = path

        with self.path.open('r', encoding='utf-8-sig', newline='') as file_handle:
            csv_reader = csv.DictReader(file_handle)

            # Parse schema from headers
            self.schema = {}
            for column_definition in csv_reader.fieldnames:
                field_name, value_type = column_definition.rsplit('-', 1)
                self.schema[field_name] = value_type

            # Read and convert data
            self.data = {}
            for csv_row in csv_reader:
                record = {
                    field_name: FIELD_TYPES[value_type]['deserialize'](csv_row[f'{field_name}-{value_type}'])
                    for field_name, value_type in self.schema.items()
                }
                self.data[record['id']] = record

    @_synchronized
    def __len__(self) -> int:
        return len(self.data)

    def _save(self) -> None:
        with self.path.open('w', encoding='utf-8-sig', newline='') as file_handle:
            csv_writer = csv.DictWriter(
                file_handle,
                fieldnames=[
                    f'{field_name}-{value_type}'
                    for field_name, value_type in self.schema.items()
                ]
            )

            csv_writer.writeheader()

            for record in self.data.values():
                csv_writer.writerow({
                    f'{field_name}-{value_type}': FIELD_TYPES[value_type]['serialize'](record[field_name])
                    for field_name, value_type in self.schema.items()
                })

    def _normalize(self, record: dict[str, Any]) -> dict[str, Any]:
        return {
            field_name: FIELD_TYPES[value_type]['normalize'](record.get(field_name))
            for field_name, value_type in self.schema.items()
        }

    # 判断[id]是否存在

    @_synchronized
    def exists(self, record_id: int) -> bool:
        return 1 <= record_id <= len(self.data)

    # 读出来的返回值,是[list],每一个记录是包含id的[dict]

    @_synchronized
    def read_multiple(self,
                      page_num: int | None = None,
                      page_size: int | None = None,
                      filters: dict[str, Callable[[Any], bool]] | None = None,
                      reverse: bool = False) -> dict[str, Any]:
        records = list(self.data.values())

        if filters is not None:
            records = [
                record for record in records
                if all(
                    predicate(record[field_name])
                    for field_name, predicate in filters.items()
                )
            ]
        if reverse:
            records.reverse()

        if page_num is None or page_size is None:
            return {
                'page_num': None,
                'page_size': None,
                'total_pages': None,
                'data': deepcopy(records)
            }

        page_size = max(page_size, 1)
        total_pages = (len(records) + page_size - 1) // page_size
        page_num = min(max(page_num, 1), max(total_pages, 1))

        start = (page_num - 1) * page_size
        end = start + page_size

        return {
            'page_num': page_num,
            'page_size': page_size,
            'total_pages': total_pages,
            'data': deepcopy(records[start:end])
        }

    # 读出来的返回值,是一个包含id的[dict]

    @_synchronized
    def read(self, record_id: int) -> dict[str, Any] | None:
        if not self.exists(record_id):
            return None
        return deepcopy(self.data[record_id])

    # 给出要创建的记录的[dict]
    # 返回新增的记录的[id]

    @_synchronized
    def create(self, record: dict[str, Any]) -> int:
        record = self._normalize(record)
        record['id'] = len(self.data) + 1

        self.data[record['id']] = record
        self._save()

        return record['id']

    # 给出要插入的位置[id]和要创建的记录的[dict]
    # 返回新增的记录的[id]

    @_synchronized
    def insert(self, record_id: int, record: dict[str, Any]) -> int | None:
        if not self.exists(record_id):
            return None

        record = self._normalize(record)
        record['id'] = record_id

        self.data = {
            key + 1 if key >= record_id else key: {
                **value,
                'id': key + 1 if key >= record_id else key
            }
            for key, value in self.data.items()
        }
        items = list(self.data.items())
        items.insert(record_id - 1, (record_id, record))
        self.data = dict(items)
        self._save()

        return record['id']

    # 给出要删除的记录的[id]

    @_synchronized
    def delete(self, record_id: int) -> bool:
        if not self.exists(record_id):
            return False

        self.data.pop(record_id)

        self.data = {
            key - 1 if key > record_id else key: {
                **value,
                'id': key - 1 if key > record_id else key
            }
            for key, value in self.data.items()
        }

        self._save()
        return True

    # 给出要修改的记录的[id]和对应的[dict]

    @_synchronized
    def update(self, record_id: int, record: dict[str, Any]) -> bool:
        if not self.exists(record_id):
            return False

        record = self._normalize(record)
        record['id'] = record_id

        self.data[record_id] = record
        self._save()
        return True

    # 给出要上移的记录的[id]

    @_synchronized
    def move_up(self, record_id: int) -> bool:
        if record_id == 1 or not self.exists(record_id):
            return False

        selected_record = deepcopy(self.data[record_id])
        previous_record = deepcopy(self.data[record_id - 1])

        selected_record['id'] = record_id - 1
        previous_record['id'] = record_id

        self.data[record_id - 1] = selected_record
        self.data[record_id] = previous_record

        self._save()
        return True
