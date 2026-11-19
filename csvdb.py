import csv
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from copy import deepcopy
from datetime import datetime
from typing import Callable

TYPES = {
    'int': {
        'serialize': lambda v: str(v),
        'deserialize': lambda v: int(v),
    },
    'string': {
        'serialize': lambda v: str(v),
        'deserialize': lambda v: str(v),
    },
    'datetime': {
        'serialize': lambda v: v.isoformat(),
        'deserialize': lambda v: datetime.fromisoformat(v),
    },
    'money': {
        'serialize': lambda v:
            str(Decimal(v).quantize(
                Decimal('0.01'),
                rounding=ROUND_HALF_UP
            )),
        'deserialize': lambda v:
            Decimal(v).quantize(
                Decimal('0.01'),
                rounding=ROUND_HALF_UP
            ),
    },
}

# 表头要以'列名-类型'的方式给出,并且不要包含列名为id的列,创建时会自动加上


def create_csvdb(path: Path, headers: tuple[str]):
    headers_with_id = ['id-int']
    for field in headers:
        name, type_name = field.rsplit('-', 1)
        if type_name not in TYPES:
            return
    headers_with_id.extend(headers)
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=headers_with_id)
        writer.writeheader()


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

    def _save(self):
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

    # 读出来的返回值,是[list],每一个记录是包含id的[dict]

    def read(self, page_num: int = None, page_size: int = None, filter: dict[str, Callable] = None):
        records = list(self.data.values())

        if filter is not None:
            records = [
                record for record in records
                if all(
                    func(record[key])
                    for key, func in filter.items()
                )
            ]

        if page_num is None or page_size is None:
            return {
                'page_num': None,
                'page_size': None,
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
            'data': deepcopy(records[start:end])
        }

    # 给出要创建的记录的[dict]
    # 返回新增的记录的[id]

    def create(self, record: dict):
        record = deepcopy(record)
        record['id'] = len(self.data) + 1

        self.data[record['id']] = record
        self._save()

        return record['id']

    # 给出要删除的记录的[id]

    def delete(self, id: int):
        if id not in self.data:
            return

        self.data.pop(id)

        self.data = {
            key - 1 if key > id else key: {
                **record,
                'id': key - 1 if key > id else key
            }
            for key, record in self.data.items()
        }

        self._save()

    # 给出要修改的记录的[id]和对应的[dict]

    def update(self, id: int, record: dict):
        if id not in self.data:
            return

        record = deepcopy(record)
        record['id'] = id

        self.data[id] = record
        self._save()
