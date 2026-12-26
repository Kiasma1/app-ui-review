"""Check the bytes behind a local assertion without copying private logs into reports."""
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path, PureWindowsPath
import stat

# Text and static image attachments only. Never execute, embed or follow a URL.
IMAGES = {'.png': 'PNG', '.jpeg': 'JPEG', '.jpg': 'JPEG', '.webp': 'WEBP'}
TEXT = {'.txt', '.log', '.md', '.csv', '.json', '.jsonl'}
MAX_BYTES = 16 * 1024 * 1024


def local_bytes(root, relative, limit=MAX_BYTES):
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError('缺少证据文件')
    parts = PureWindowsPath(relative)
    if parts.anchor or ':' in relative or '..' in parts.parts or '\x00' in relative:
        raise ValueError('证据只允许目录内的相对路径')
    root = Path(root).resolve(strict=True)
    path = root
    for part in Path(relative).parts:
        path = path / part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('证据路径不能包含链接')
    if root not in path.resolve(strict=True).parents or not path.is_file():
        raise ValueError('证据须为目录内的普通文件')
    if info.st_nlink != 1:
        raise ValueError('证据文件不能有硬链接')
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(info, opened):
            raise ValueError('读取时证据文件已变化')
        data = stream.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError('证据文件为空或过大')
    return data


def validate(data, suffix):
    if suffix in IMAGES:
        from PIL import Image
        try:
            with Image.open(BytesIO(data), formats=[IMAGES[suffix]]) as image:
                if image.width * image.height > 24_000_000 or getattr(image, 'is_animated', False):
                    raise ValueError('仅支持不超过 2400 万像素的静态图片')
                image.load()
        except (Image.DecompressionBombError, SyntaxError, OSError) as exc:
            raise ValueError('图片损坏或格式与扩展名不同') from exc
    elif suffix in TEXT:
        text = data.decode('utf-8-sig')
        if not text.strip() or '\x00' in text:
            raise ValueError('文本证据为空或包含无效字符')
        if suffix in {'.json', '.jsonl'}:
            for record in ([text] if suffix == '.json' else text.splitlines()):
                if json.loads(record) in (None, "", {}, []):
                    raise ValueError('缺少有效 JSON 记录')
    else:
        raise ValueError('不支持该证据格式')


def inspect_file(root, name, sha256=None):
    try:
        data = local_bytes(root, name)
        digest = hashlib.sha256(data).hexdigest()
        if sha256 is not None and (not isinstance(sha256, str) or sha256.lower() != digest):
            raise ValueError('附件摘要已变化')
        validate(data, Path(name).suffix.lower())
        return digest
    except (OSError, RuntimeError, ImportError) as exc:
        raise ValueError('无法读取或验证附件') from exc
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('文本编码或 JSON 格式无效') from exc
