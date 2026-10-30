"""Shared review, progress and file utilities for guided workflows."""
import asyncio
import json
import os
import uuid
from pathlib import Path
from backend.utils import create_envelope

reviews = {}


def respond(task_id, token, response):
    entry = reviews.get(task_id)
    if entry and entry[0] == token and not entry[1].done():
        entry[1].set_result(response)


async def review(send, task_id, kind, **payload):
    token = uuid.uuid4().hex
    future = asyncio.get_running_loop().create_future()
    reviews[task_id] = (token, future)
    try:
        await send(create_envelope('workflow:review', dict(taskId=task_id, token=token, kind=kind, **payload)))
        return await asyncio.wait_for(future, 600)
    except asyncio.TimeoutError as exc:
        raise RuntimeError('Review expired after ten minutes. Start the workflow again.') from exc
    finally:
        reviews.pop(task_id, None)
        await send(create_envelope('workflow:review:closed', dict(taskId=task_id, token=token)))


async def progress(send, task_id, index, total, description, screenshot=None):
    await send(create_envelope('workflow:progress', dict(taskId=task_id, index=index, total=total, description=description, screenshot=screenshot)))


def resolve_path(value):
    if not value or not str(value).strip():
        raise ValueError('A file or folder path is required.')
    path = Path(value).expanduser()
    if not path.is_absolute():
        from backend.automation.desktop import get_system_path
        path = Path(get_system_path('desktop')) / path
    return path.resolve()


def resolve_workbook_path(value):
    """Resolve an Excel workbook, including paths typed without their hidden extension."""
    path = resolve_path(value)
    if path.is_file():
        return path
    if path.suffix:
        return path
    for extension in ('.xlsx', '.xlsm', '.xltx', '.xltm'):
        candidate = path.with_suffix(extension)
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"Excel workbook not found at '{path}'. Checked the exact path and common Excel extensions (.xlsx, .xlsm, .xltx, .xltm)."
    )


def output_directory(value, prefix):
    from backend.config import APP_DATA_DIR
    base = resolve_path(value) if value else APP_DATA_DIR / 'workflow_outputs'
    result = base / f'{prefix}-{uuid.uuid4().hex[:10]}'
    result.mkdir(parents=True, exist_ok=False)
    return result


def save_json(path, data):
    path = Path(path)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temp, path)


def workbook_rows(path):
    from openpyxl import load_workbook
    path = resolve_workbook_path(path)
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        iterator = book.active.iter_rows(values_only=True)
        headers = [str(h or '').strip() for h in next(iterator, [])]
        if not headers or any(not h for h in headers) or len({h.casefold() for h in headers}) != len(headers):
            raise ValueError('Use nonempty, unique column headings in the first row.')
        rows = [(n, dict(zip(headers, [str(v) if v is not None else '' for v in row]))) for n, row in enumerate(iterator, 2) if any(v is not None for v in row)]
        if not rows or len(rows) > 100:
            raise ValueError('Use a workbook with 1 to 100 data rows.')
        return headers, rows
    finally:
        book.close()
