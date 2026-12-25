"""Object workflows and explicit inference budgets, independent of provider/model names."""

OBJECT_TYPES = {
    "generic": "Универсальный объект",
    "studio": "Помещение / студия",
    "rack": "Стеллаж",
    "product": "Отдельный предмет",
}
TYPE_HELP = {
    "generic": "Свободная геометрия и полный Blender API для нестандартных задач.",
    "studio": "Планировка, акустические панели, мебель и оборудование из готовых компонентов. По умолчанию — открытый вид в разрезе.",
    "rack": "Параметрические стойки, балки, настил и раскосы. Можно разместить несколько стеллажей.",
    "product": "Свободная геометрия с акцентом на силуэт, составные части и материалы предмета.",
}
GENERATION_PROFILES = {
    "compact": {"label": "Компактный (локальная модель)", "tool_turns": 4,
                "inventory_limit": 24, "max_tokens": 6000, "component_limit": 48},
    "standard": {"label": "Полный", "tool_turns": 10,
                 "inventory_limit": 55, "max_tokens": None, "component_limit": 96},
}
STRUCTURED_TYPES = {"studio", "rack"}


def check_options(object_type, generation_profile):
    if object_type not in OBJECT_TYPES or generation_profile not in GENERATION_PROFILES:
        raise ValueError("Неизвестный тип объекта или профиль генерации")


def category_instruction(object_type):
    if object_type == "product":
        return ("Моделируй отдельный предмет: сначала силуэт и пропорции, затем составные части "
                "и характерные детали. Дай частям устойчивые имена для адресных правок. ")
    return "Моделируй объект или помещение, указанные пользователем. "
