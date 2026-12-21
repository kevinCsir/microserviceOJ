import json
import zlib


def _varint(value: int) -> bytes:
    result = bytearray()
    while value > 127:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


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


def decode_task_info(data: bytes) -> tuple[str, list[dict]]:
    fields = _read_fields(data)
    description = fields.get(2, b"").decode()
    compressed = fields.get(3, b"")
    return description, json.loads(zlib.decompress(compressed).decode())


def encode_record_info(test_results: list[dict]) -> bytes:
    compressed = zlib.compress(json.dumps(test_results, ensure_ascii=False).encode())
    return _varint(8) + _varint(1) + _varint(18) + _varint(len(compressed)) + compressed
