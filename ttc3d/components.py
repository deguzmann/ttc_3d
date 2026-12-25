"""Validate small declarative scene patches; LLM output is data, never Python."""
import copy
import json
import math
from pathlib import Path
import re

from .spec import RackSpec

KINDS = {"box", "panel_array", "speaker", "desk", "chair", "screen", "light", "microphone", "rack", "cylinder"}
MAX_MESHES = 1600
ROOM_DEFAULTS = {"size": [8, 12, 3.5], "wall_thickness": .15,
                 "floor_color": "#63544B", "wall_color": "#D6D1C7",
                 "ceiling_color": "#E4E2DC", "open_front": True, "ceiling": False}
COMPONENT_DEFAULTS = {"position": [0, 0, .5], "size": [1, 1, 1],
                      "rotation": 0, "color": "#555B63", "count": 1,
                      "axis": "x", "spacing": 1}

SCHEMA = """Ответ только JSON:
{"patch":{"room":{...},"upsert":[{...}],"remove":["id"]},"summary":"что изменено","assumptions":"допущения"}.
Новая студия: обязательно room.size=[ширина,глубина,высота] в метрах.
room: size, wall_thickness (0.05–0.6), floor_color, wall_color, ceiling_color,
open_front=true (разрез, открыта передняя стена -Y), ceiling=false. Стены по краям комнаты,
пол Z=0, центр комнаты X=Y=0. Стены сплошные, проёмы пока не поддерживаются.
Для стеллажей room не используется. upsert: новые компоненты или частичные изменения по id.
Компонент: id (латинская буква, затем буквы/цифры/_/-, до 48 символов),
kind: box|panel_array|speaker|desk|chair|screen|light|microphone|rack|cylinder,
position=[x,y,z] — центр габаритов, size=[ширина,глубина,высота], rotation — градусы вокруг Z,
color="#RRGGBB". Метры, Z вверх, передняя сторона -Y. Нижняя точка компонента должна быть >=0.
panel_array: size одного элемента, count=1..100, axis=x|y|z, spacing — шаг центров;
position задаёт центр первого элемента, ось и шаг локальные, поворачиваются вместе с компонентом.
cylinder: эллиптический цилиндр вдоль Z. speaker: корпус и динамики спереди -Y.
desk: столешница и ножки; chair: сиденье, спинка и ножки; screen: рамка и белый экран;
light: светящаяся панель; microphone: стойка с микрофоном. У остальных kind count=1.
rack: position, rotation, rack={поля RackSpec}; size вычисляется автоматически.
Цвета стеллажа задаются в rack, поле color для rack не используется.
При правке передавай только изменённые поля/компоненты; неизменённые сохраняются.
Удаляй только явно ненужные id через remove. Не меняй id существующих компонентов.
Не пиши Python, не добавляй неподдерживаемые поля, не имитируй неподдерживаемые детали
случайными блоками. Укажи ограничения и оценочные размеры в assumptions.
Повторения панелей описывай одним panel_array. Не добавляй окружение для демонстрации предмета.
"""


def number(value, name, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name}: число от {low} до {high}")
    return value


def vector(value, name, low, high):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{name}: массив из трёх чисел")
    return [number(x, name, low, high) for x in value]


def color(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise ValueError("Цвет: #RRGGBB")
    return value.upper()


def fields(value, allowed, name):
    if not isinstance(value, dict) or value.keys() - allowed:
        raise ValueError(f"{name}: ожидается объект с полями {', '.join(sorted(allowed))}")


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", value):
        raise ValueError("id: латинская буква, затем буквы/цифры/_/-, до 48 символов")
    return value


def validate_room(value):
    fields(value, ROOM_DEFAULTS.keys(), "room")
    room = {**copy.deepcopy(ROOM_DEFAULTS), **value}
    room["size"] = vector(room["size"], "room.size", 1, 100)
    number(room["wall_thickness"], "wall_thickness", .05, .6)
    for key in ("floor_color", "wall_color", "ceiling_color"):
        room[key] = color(room[key])
    for key in ("open_front", "ceiling"):
        if type(room[key]) is not bool:
            raise ValueError(f"{key}: true/false")
    return room


def validate_component(value):
    fields(value, COMPONENT_DEFAULTS.keys() | {"id", "kind", "rack"}, "component")
    item = {**copy.deepcopy(COMPONENT_DEFAULTS), **value}
    identifier(item.get("id"))
    if not isinstance(item.get("kind"),str) or item["kind"] not in KINDS:
        raise ValueError("Неизвестный kind компонента")
    item["position"] = vector(item["position"], "position", -200, 200)
    item["size"] = vector(item["size"], "size", .01, 100)
    number(item["rotation"], "rotation", -360, 360)
    item["color"] = color(item["color"])
    if type(item["count"]) is not int or not 1 <= item["count"] <= 100:
        raise ValueError("count: целое число 1–100")
    if item["axis"] not in ("x", "y", "z"):
        raise ValueError("axis: x, y или z")
    number(item["spacing"], "spacing", .01, 100)
    if item["kind"] != "panel_array" and item["count"] != 1:
        raise ValueError("Повторения count поддерживаются только для panel_array")
    if item["kind"] == "panel_array" and item["count"] > 1:
        axis = "xyz".index(item["axis"])
        if item["spacing"] < item["size"][axis]:
            raise ValueError("Панели пересекаются: spacing меньше размера по axis")
        if abs(item["position"][axis]) + item["spacing"] * (item["count"]-1) > 200:
            raise ValueError("Массив панелей выходит за предел 200 м")
    if item["kind"] == "rack":
        if not isinstance(item.get("rack", {}), dict):
            raise ValueError("rack: объект параметров RackSpec")
        spec = RackSpec().patch(item.get("rack", {}))
        item["rack"] = spec.to_dict()
        item["size"] = [spec.width_m, spec.depth_m, spec.height_m]
    elif "rack" in item:
        raise ValueError("Параметры rack допустимы только у kind=rack")
    if item["position"][2] - item["size"][2]/2 < -.001:
        raise ValueError(f"{item['id']}: нижняя точка должна быть не ниже Z=0")
    return item


def mesh_budget(item):
    if item["kind"] == "rack":
        r = item["rack"]
        braces = (2 + math.ceil(r["height_m"]/1.4)) if r["bracing"] else 0
        return (r["bays"]+1)*(2+braces) + r["bays"]*r["levels"]*(2+int(r["decking"]))
    return {"panel_array": item["count"], "speaker": 4, "desk": 5, "chair": 6,
            "screen": 2, "microphone": 3}.get(item["kind"], 1)


def apply_patch(base, patch, object_type, component_limit=96):
    """Return a normalized copy; a bad patch never mutates the saved description."""
    fields(patch, {"room", "upsert", "remove"}, "patch")
    scene = copy.deepcopy(base or {"schema_version": 1, "room": None, "components": []})
    if "room" in patch:
        if object_type != "studio":
            raise ValueError("room поддерживается только для помещения/студии")
        fields(patch["room"], ROOM_DEFAULTS.keys(), "room")
        if scene["room"] is None and "size" not in patch["room"]:
            raise ValueError("Для новой комнаты укажите room.size")
        scene["room"] = validate_room({**(scene["room"] or {}), **patch["room"]})
    if object_type == "studio" and scene["room"] is None:
        raise ValueError("Для студии необходимо описание room")
    upsert, remove = patch.get("upsert", []), patch.get("remove", [])
    if not isinstance(upsert, list) or not isinstance(remove, list):
        raise ValueError("upsert и remove: массивы")
    items = {item["id"]: item for item in scene["components"]}
    removed = set()
    for key in remove:
        identifier(key)
        if key not in items or key in removed:
            raise ValueError(f"Неизвестный или повторный id для удаления: {key}")
        removed.add(key)
    seen = set()
    for value in upsert:
        fields(value, COMPONENT_DEFAULTS.keys() | {"id", "kind", "rack"}, "component")
        key = identifier(value.get("id"))
        if key in seen or key in removed:
            raise ValueError(f"Повторный id в patch: {key}")
        seen.add(key)
        previous = items.get(key, {})
        merged = {**previous, **value}
        if "rack" in value and isinstance(value["rack"], dict):
            merged["rack"] = {**previous.get("rack", {}), **value["rack"]}
        items[key] = validate_component(merged)
        if object_type == "rack" and items[key]["kind"] != "rack":
            raise ValueError("В сценарии стеллажа используйте kind=rack")
    scene["components"] = [item for key, item in items.items() if key not in removed]
    if len(scene["components"]) > component_limit:
        raise ValueError(f"Не более {component_limit} компонентов; используйте panel_array")
    if not scene["components"] and scene["room"] is None:
        raise ValueError("Описание сцены не содержит геометрии")
    if 6 + sum(mesh_budget(item) for item in scene["components"]) > MAX_MESHES:
        raise ValueError(f"Сцена превышает предел {MAX_MESHES} мешей")
    return scene


def build_source(description):
    """Embed the trusted builder so the source remains portable and inspectable."""
    runtime = Path(__file__).with_name("component_geometry.py").read_text(encoding="utf-8")
    return runtime + "\n\napply_description(json.loads(" + repr(json.dumps(description, ensure_ascii=False)) + "))\n"
