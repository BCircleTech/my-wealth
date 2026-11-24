import csv
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from copy import deepcopy
from datetime import datetime, timezone
from typing import Callable, Any
from zoneinfo import ZoneInfo

TYPES = {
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
                Decimal('0.01'),
                rounding=ROUND_HALF_UP
            )
        ),
        'serialize': lambda v: None if v is None else str(v),
        'deserialize': lambda v: None if v == '' else Decimal(v),
    },
    'timezone': {
        'normalize': lambda v: None if not isinstance(v, ZoneInfo) else v,
        'serialize': lambda v: None if v is None else str(v),
        'deserialize': lambda v: None if v == '' else ZoneInfo(v),
    },
}

# 表头要以'列名-类型'的方式给出,并且不要包含列名为id的列,创建时会自动加上


def create_csvdb(path: Path, headers: tuple[str, ...]) -> bool:
    headers_with_id = ['id-int']
    names = ['id']
    for field in headers:
        name, type_name = field.rsplit('-', 1)
        if name == '' or name in names or type_name not in TYPES:
            return False
        names.append(name)
    headers_with_id.extend(headers)
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=headers_with_id)
        writer.writeheader()
    return True


class CSVDB:

    def __init__(self, path: Path):
        self.path = path

        with self.path.open('r', encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)

            # Parse schema from headers
            self.schema = {}
            for field in reader.fieldnames:
                name, type_name = field.rsplit('-', 1)
                self.schema[name] = type_name

            # Read and convert data
            self.data = {}
            for row in reader:
                record = {
                    name: TYPES[type_name]['deserialize'](row[f'{name}-{type_name}'])
                    for name, type_name in self.schema.items()
                }
                self.data[record['id']] = record

    def __len__(self) -> int:
        return len(self.data)

    def _save(self) -> None:
        with self.path.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    f'{name}-{type_name}'
                    for name, type_name in self.schema.items()
                ]
            )

            writer.writeheader()

            for record in self.data.values():
                writer.writerow({
                    f'{name}-{type_name}': TYPES[type_name]['serialize'](record[name])
                    for name, type_name in self.schema.items()
                })

    def _normalize(self, record: dict[str, Any]) -> dict[str, Any]:
        return {
            name: TYPES[type_name]['normalize'](record.get(name))
            for name, type_name in self.schema.items()
        }

    # 判断[id]是否存在

    def exists(self, id: int) -> bool:
        return 1 <= id <= len(self.data)

    # 读出来的返回值,是[list],每一个记录是包含id的[dict]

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
                    func(record[key])
                    for key, func in filters.items()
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

    def read(self, id: int) -> dict[str, Any] | None:
        if not self.exists(id):
            return None
        return deepcopy(self.data[id])

    # 给出要创建的记录的[dict]
    # 返回新增的记录的[id]

    def create(self, record: dict[str, Any]) -> int:
        record = self._normalize(record)
        record['id'] = len(self.data) + 1

        self.data[record['id']] = record
        self._save()

        return record['id']

    # 给出要插入的位置[id]和要创建的记录的[dict]
    # 返回新增的记录的[id]

    def insert(self, id: int, record: dict[str, Any]) -> int | None:
        if not self.exists(id):
            return None

        record = self._normalize(record)
        record['id'] = id

        self.data = {
            key + 1 if key >= id else key: {
                **value,
                'id': key + 1 if key >= id else key
            }
            for key, value in self.data.items()
        }
        items = list(self.data.items())
        items.insert(id - 1, (id, record))
        self.data = dict(items)
        self._save()

        return record['id']

    # 给出要删除的记录的[id]

    def delete(self, id: int) -> bool:
        if not self.exists(id):
            return False

        self.data.pop(id)

        self.data = {
            key - 1 if key > id else key: {
                **value,
                'id': key - 1 if key > id else key
            }
            for key, value in self.data.items()
        }

        self._save()
        return True

    # 给出要修改的记录的[id]和对应的[dict]

    def update(self, id: int, record: dict[str, Any]) -> bool:
        if not self.exists(id):
            return False

        record = self._normalize(record)
        record['id'] = id

        self.data[id] = record
        self._save()
        return True

    # 给出要上移的记录的[id]

    def move_up(self, id: int) -> bool:
        if id == 1 or not self.exists(id):
            return False

        record1 = deepcopy(self.data[id])
        record2 = deepcopy(self.data[id - 1])

        record1['id'] = id - 1
        record2['id'] = id

        self.data[id - 1] = record1
        self.data[id] = record2

        self._save()
        return True
