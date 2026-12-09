from dataclasses import dataclass
from hashlib import sha256
import json


def encode(body):
    return json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=True)


def fingerprint(body):
    result = sha256()
    encoder = json.JSONEncoder(sort_keys=True,separators=(',',':'),ensure_ascii=True)
    for part in encoder.iterencode(body):
        result.update(part.encode())
    return result.hexdigest()


@dataclass(frozen=True, slots=True)
class Entry:
    family: str
    name: str
    body: dict

    @classmethod
    def deserialize(cls,family,name,wire):
        return cls(family,name,json.loads(wire))

    def row(self):
        return self.family,self.name,encode(self.body)
