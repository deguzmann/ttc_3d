"""Interpret a small, bounded Python modeling language. Never exec model source."""
import ast
import math
import operator
import re

MAX_SOURCE = 16000
MAX_OBJECTS = 1600
MAX_STEPS = 50000
API = """
Python-сценарий выполняется ограниченным интерпретатором, без import, bpy, файлов, атрибутов,
функций Python, while, comprehensions и системных команд. Используй переменные, числа, строки,
списки, кортежи, индексацию, арифметику + - * / // %, if, for ... in range(...) или списке.
Разрешены тернарное выражение a if condition else b, простые f-строки без форматирования и список.append(value).
Доступны range, len, abs, min, max, round, sin, cos, sqrt, pi.
Оси: X ширина, Y глубина, Z вверх, метры. Пол Z=0. Цвет #RRGGBB.
Команды (позиционные аргументы):
box(name, (x,y,z), (width,depth,height), color [, metallic]) — параллелепипед по центру.
beam(name, (x1,y1,z1), (x2,y2,z2), (width,depth), color [, metallic]) — прямоугольный профиль от точки до точки.
cylinder(name, (x1,y1,z1), (x2,y2,z2), radius, color [, metallic]) — цилиндр между точками.
mesh(name, [вершины (x,y,z)], [грани (индексы с 0)], color [, metallic]) — произвольная полигональная геометрия.
metallic по умолчанию 0.25, диапазон 0..1. До 1600 объектов, до 16000 символов кода.
Скрипт описывает только предмет, без камеры/света/пола. Не имитируй отверстия чёрными точками, если
требуются реальные отверстия: составляй профили из частей либо используй mesh.
Пример:
gray = "#909090"
for x in [-1, 1]:
    for y in [-0.4, 0.4]:
        box("post", (x,y,1.5), (0.07,0.07,3), gray)
for z in [1.4, 2.7]:
    for y in [-0.4, 0.4]:
        box("beam", (0,y,z), (1.93,0.07,0.1), "#C84A20")
"""


def _number(v, bound=1000000):
    if type(v) not in (int, float) or not math.isfinite(v) or abs(v)>bound:
        raise ValueError("Число вне допустимого диапазона")
    return v


def _vec(v, n, positive=False):
    if not isinstance(v,(tuple,list)) or len(v)!=n:
        raise ValueError(f"Ожидается вектор из {n} чисел")
    out=[_number(x,100) for x in v]
    if positive and any(x<.001 for x in out):
        raise ValueError("Размер должен быть >= 0.001 м")
    return out


def compile_scene(source):
    if not isinstance(source,str) or not source.strip() or len(source)>MAX_SOURCE:
        raise ValueError(f"Сценарий: 1–{MAX_SOURCE} символов")
    try:
        tree=ast.parse(source)
    except (SyntaxError, RecursionError) as exc:
        raise ValueError(f"Синтаксис Python: {exc}") from None
    if sum(1 for _ in ast.walk(tree))>5000:
        raise ValueError("Слишком сложный сценарий")
    objects=[]
    env={"pi":math.pi}
    budget=MAX_STEPS
    vertices_total=0

    def tick():
        nonlocal budget
        budget-=1
        if budget<0:
            raise ValueError("Превышен лимит операций сценария")

    def obj(kind,name,*args):
        nonlocal vertices_total
        count={"box":3,"beam":4,"cylinder":4,"mesh":3}[kind]
        if len(args) not in (count,count+1):
            raise ValueError(f"Неверное число аргументов {kind}")
        if not isinstance(name,str) or not name or len(name)>80:
            raise ValueError("Имя объекта: 1–80 символов")
        color=args[count-1]
        metal=_number(args[count],1) if len(args)>count else .25
        if not isinstance(color,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",color) or metal<0:
            raise ValueError("Цвет #RRGGBB, metallic 0..1")
        if len(objects)>=MAX_OBJECTS:
            raise ValueError("Слишком много объектов")
        if kind=="box":
            data=[_vec(args[0],3),_vec(args[1],3,True)]
        elif kind in ("beam","cylinder"):
            a,b=_vec(args[0],3),_vec(args[1],3)
            if math.dist(a,b)<.001:
                raise ValueError("Длина профиля/цилиндра слишком мала")
            size=_vec(args[2],2,True) if kind=="beam" else _number(args[2],100)
            if kind=="cylinder" and size<.001:
                raise ValueError("Радиус слишком мал")
            data=[a,b,size]
        else:
            vs,fs=args[:2]
            if not isinstance(vs,(tuple,list)) or not 3<=len(vs)<=1000 or not isinstance(fs,(tuple,list)) or not 1<=len(fs)<=1000:
                raise ValueError("mesh: 3–1000 вершин и 1–1000 граней")
            vertices_total+=len(vs)
            if vertices_total>20000:
                raise ValueError("Слишком много вершин")
            faces=[]
            for face in fs:
                if not isinstance(face,(tuple,list)) or not 3<=len(face)<=32 or any(type(i)!=int or not 0<=i<len(vs) for i in face) or len(set(face))!=len(face):
                    raise ValueError("Некорректная грань mesh")
                faces.append(list(face))
            data=[[_vec(v,3) for v in vs],faces]
        objects.append({"kind":kind,"name":name,"data":data,"color":color,"metallic":metal})

    def expr(n):
        tick()
        if isinstance(n,ast.Constant) and type(n.value) in (int,float,str,bool):
            return n.value[:512] if isinstance(n.value,str) else (_number(n.value) if type(n.value)!=bool else n.value)
        if isinstance(n,ast.JoinedStr):
            parts=[]
            for part in n.values:
                if isinstance(part,ast.Constant) and isinstance(part.value,str):
                    parts.append(part.value)
                elif isinstance(part,ast.FormattedValue) and part.format_spec is None and part.conversion==-1:
                    v=expr(part.value)
                    if type(v) not in (str,int,float,bool):
                        raise ValueError("f-строка: только простые значения")
                    parts.append(str(v))
                else:
                    raise ValueError("f-строка: форматирование не поддерживается")
            result="".join(parts)
            if len(result)>512:
                raise ValueError("Строка слишком длинная")
            return result
        if isinstance(n,ast.Name) and n.id in env:
            return env[n.id]
        if isinstance(n,(ast.List,ast.Tuple)):
            if len(n.elts)>1000: raise ValueError("Слишком длинный список")
            return [expr(x) for x in n.elts]
        if isinstance(n,ast.Subscript):
            seq=expr(n.value); idx=expr(n.slice)
            if not isinstance(seq,(list,tuple,range)) or type(idx)!=int: raise ValueError("Требуется индекс списка")
            return seq[idx]
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd,ast.Not)):
            v=expr(n.operand)
            return not v if isinstance(n.op,ast.Not) else _number((-1 if isinstance(n.op,ast.USub) else 1)*_number(v))
        if isinstance(n,ast.BinOp):
            a,b=expr(n.left),expr(n.right)
            if isinstance(n.op,ast.Add) and isinstance(a,str) and isinstance(b,str):
                if len(a)+len(b)>512: raise ValueError("Строка слишком длинная")
                return a+b
            a,b=_number(a),_number(b)
            ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod}
            if type(n.op) in ops: return _number(ops[type(n.op)](a,b))
        if isinstance(n,ast.IfExp):
            return expr(n.body if expr(n.test) else n.orelse)
        if isinstance(n,ast.Compare) and len(n.ops)==1:
            a,b=expr(n.left),expr(n.comparators[0])
            ops={ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge}
            if type(n.ops[0]) in ops: return ops[type(n.ops[0])](a,b)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and not n.keywords:
            name=n.func.id; args=[expr(x) for x in n.args]
            if name=="range":
                if not 1<=len(args)<=3 or any(type(x)!=int for x in args): raise ValueError("range: целые числа")
                r=range(*args)
                if len(r)>1600: raise ValueError("Слишком длинный range")
                return r
            if name=="len" and len(args)==1 and isinstance(args[0],(list,range,tuple)): return len(args[0])
            funcs={"abs":abs,"min":min,"max":max,"round":round,"sin":math.sin,"cos":math.cos,"sqrt":math.sqrt}
            if name in funcs:
                return _number(funcs[name](*[_number(x) for x in args]))
        raise ValueError(f"Недопустимое выражение: {type(n).__name__}, строка {getattr(n,'lineno','?')}")

    def assign(target,value):
        if not isinstance(target,ast.Name) or target.id.startswith("_") or target.id in {"pi","box","beam","cylinder","mesh"} or len(env)>200:
            raise ValueError("Недопустимое имя переменной")
        env[target.id]=value

    def statements(nodes):
        for n in nodes:
            tick()
            if isinstance(n,ast.Assign) and len(n.targets)==1:
                assign(n.targets[0],expr(n.value))
            elif isinstance(n,ast.For) and not n.orelse:
                seq=expr(n.iter)
                if not isinstance(seq,(list,tuple,range)): raise ValueError("for: ожидается список или range")
                for value in seq:
                    tick(); assign(n.target,value); statements(n.body)
            elif isinstance(n,ast.If):
                statements(n.body if expr(n.test) else n.orelse)
            elif isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute):
                call=n.value
                if call.func.attr!="append" or not isinstance(call.func.value,ast.Name) or len(call.args)!=1 or call.keywords:
                    raise ValueError("Разрешён только список.append(value)")
                seq=expr(call.func.value)
                if not isinstance(seq,list) or len(seq)>=1000:
                    raise ValueError("Недопустимое добавление в список")
                value=expr(call.args[0])
                # No mutable nested aliases/cycles; permit only flat scalar lists (vertices and faces).
                if type(value) not in (str,int,float,bool) and not (isinstance(value,list) and all(type(v) in (str,int,float,bool) for v in value)):
                    raise ValueError("append: только скаляр или плоский список")
                seq.append(value[:] if isinstance(value,list) else value)
            elif isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id in ("box","beam","cylinder","mesh") and not n.value.keywords:
                obj(n.value.func.id,*[expr(x) for x in n.value.args])
            else:
                raise ValueError(f"Недопустимая команда: {type(n).__name__}, строка {getattr(n,'lineno','?')}")
    try:
        statements(tree.body)
    except (TypeError,IndexError,ArithmeticError,RecursionError) as exc:
        raise ValueError(f"Ошибка сценария: {exc}") from None
    if not objects:
        raise ValueError("Сценарий не создал геометрию")
    return objects
