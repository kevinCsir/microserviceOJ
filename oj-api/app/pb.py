import json
import zlib


def _varint(value: int) -> bytes:
    result = bytearray()
    while value > 127:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


def _field(number: int, data: bytes) -> bytes:
    return _varint((number << 3) | 2) + _varint(len(data)) + data


def _read_varint(data: bytes, position: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        current = data[position]
        position += 1
        value |= (current & 127) << shift
        if current < 128:
            return value, position
        shift += 7


def _read_fields(data: bytes) -> dict[int, bytes | int]:
    fields = {}
    position = 0
    while position < len(data):
        key, position = _read_varint(data, position)
        number, wire_type = key >> 3, key & 7
        if wire_type == 0:
            fields[number], position = _read_varint(data, position)
        elif wire_type == 2:
            length, position = _read_varint(data, position)
            fields[number] = data[position:position + length]
            position += length
        else:
            raise ValueError("unsupported protobuf wire type")
    return fields


def encode_user_info(
    birthday: str = "", signature: str = "", display_name: str = "", avatar: str = ""
) -> bytes:
    return (
        _varint(8) + _varint(1)
        + _field(2, birthday.encode())
        + _field(3, signature.encode())
        + _field(4, display_name.encode())
        + _field(5, avatar.encode())
    )


def decode_user_info(data: bytes | None) -> dict[str, str]:
    fields = _read_fields(data or b"")
    profile = {}
    for number, name in ((2, "birthday"), (3, "signature"), (4, "display_name"), (5, "avatar")):
        value = fields.get(number)
        profile[name] = value.decode() if isinstance(value, bytes) else ""
    return profile


def encode_task_info(description: str, tests: list[dict]) -> bytes:
    compressed = zlib.compress(json.dumps(tests, ensure_ascii=False).encode())
    return _varint(8) + _varint(1) + _field(2, description.encode()) + _field(3, compressed)


def decode_task_info(data: bytes) -> tuple[str, list[dict]]:
    fields = _read_fields(data)
    description = fields.get(2, b"").decode()
    compressed = fields.get(3, b"")
    tests = json.loads(zlib.decompress(compressed).decode()) if compressed else []
    return description, tests


def encode_record_info(test_results: list[dict]) -> bytes:
    compressed = zlib.compress(json.dumps(test_results, ensure_ascii=False).encode())
    return _varint(8) + _varint(1) + _field(2, compressed)


def decode_record_info(data: bytes) -> list[dict]:
    fields = _read_fields(data)
    compressed = fields.get(2, b"")
    return json.loads(zlib.decompress(compressed).decode()) if compressed else []


def encode_contest_info(description: str, task_ids: list[int], rule: dict) -> bytes:
    packed = b"".join(_varint(task_id) for task_id in task_ids)
    score = (
        _varint(16) + _varint(rule["penalty_minutes"])
        + _varint(24) + _varint(int(rule["penalize_compile_error"]))
    )
    return (
        _varint(8) + _varint(1) + _field(2, description.encode())
        + _field(3, packed) + _field(4, score)
    )


def decode_contest_info(data: bytes) -> tuple[str, list[int], dict]:
    fields = _read_fields(data)
    packed = fields.get(3, b"")
    task_ids = []
    position = 0
    while position < len(packed):
        task_id, position = _read_varint(packed, position)
        task_ids.append(task_id)
    score = _read_fields(fields.get(4, b""))
    return fields.get(2, b"").decode(), task_ids, {
        "score_mode": "ACM",
        "penalty_minutes": score.get(2, 20),
        "penalize_compile_error": bool(score.get(3, 0)),
    }
