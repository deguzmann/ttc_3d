"""Analyze → model → render → independent review, with bounded revisions."""
import hashlib
import json
from pathlib import Path
import shutil
from typing import TypedDict
import uuid

from .context import make_context
from .generated import MAX_SOURCE, compile_scene


class State(TypedDict, total=False):
    observations: str
    plan: dict
    source: str
    review: dict
    audit: list
    attempt: int
    output: Path
    seq: int
    repair_failed: bool
    last_source: str
    last_plan: dict


def execute_generated(store,pid,base,request,selected_photos,model,runner,max_repairs=0,
                      history_turns=3,progress=lambda _:None):
    from langgraph.graph import StateGraph, START, END
    if not 0<=max_repairs<=2 or not 0<=history_turns<=3:
        raise ValueError("Недопустимый предел истории/итераций")
    if base and base["project_id"]!=pid:
        raise ValueError("Версия другого проекта")
    if any(p["project_id"]!=pid for p in selected_photos):
        raise ValueError("Фото другого проекта")
    photos=[(store.root/p["path"]).read_bytes() for p in selected_photos]
    names=[p["name"] for p in selected_photos]
    photo_ids=[p["id"] for p in selected_photos]
    parent=base["id"] if base else None
    context=make_context(request,base,store.branch_messages(pid,parent,history_turns),photos,names)
    payload=json.loads(context[0]["text"])
    if base and base["spec"].get("mode")=="generated":
        code=(store.artifact_dir(pid,parent)/"model.py").read_text(encoding="utf-8")
        if len(code)>MAX_SOURCE:
            raise ValueError("Исходник версии превышает лимит")
        payload["base_source"]=code
    vid=uuid.uuid4().hex
    folder=store.artifact_dir(pid,vid)
    work=folder.parent/(vid+".work")

    def analyze(state):
        cached=base["review"].get("observations") if base and base["photos"]==photo_ids else None
        if isinstance(cached,str) and cached.strip():
            progress("Аналитик: повторно использую наблюдения той же фотографии")
            observations=cached[:2400]
        elif photos:
            progress("Аналитик: изучаю исходные фотографии")
            observations=model.analyze_reference(photos,names)
        else:
            observations="Нет выбранных фотографий; используй текст запроса."
        return {"observations":observations}

    def generate(data, require_change=False):
        # Each modeling step has one bounded retry for malformed/invalid/unchanged code.
        current=data
        for attempt in range(2):
            result=None
            try:
                result=model.plan_generated([{"type":"text","text":json.dumps(current,ensure_ascii=False)},*context[1:]])
                compile_scene(result["source"])
                if require_change and result["source"]==data.get("base_source"):
                    raise ValueError("Сценарий не изменился")
                return result
            except ValueError as exc:
                if attempt:
                    raise
                progress("Моделировщик: повторная попытка исправить сценарий")
                current={**data,"validation_error":str(exc)[:500]}
                if result is not None:
                    current["invalid_source"]=result["source"]
                    # The invalid source is sufficient; keep the previous valid code
                    # only for the unchanged-source case.
                    if result["source"]!=data.get("base_source"):
                        current.pop("base_source",None)

    def plan(state):
        progress("Моделировщик: генерация Python-сценария")
        result=generate({**payload,"observations":state["observations"]})
        return {"plan":result,"source":result["source"],"attempt":0,"audit":[],"repair_failed":False}

    def render(state):
        progress(f"Blender: геометрия и четыре ракурса (попытка {state['attempt']+1})")
        output=work/f"attempt-{state['attempt']}"
        try:
            runner.build_generated(state["source"],output)
        except Exception as exc:
            if state["attempt"]==0:
                raise
            progress("Не удалось построить автоправку; сохраняется последняя рабочая модель")
            return {"source":state["last_source"],"plan":state["last_plan"],"attempt":state["attempt"]-1,
                    "repair_failed":True,"audit":state["audit"]+[{"repair_error":type(exc).__name__,"stage":"render","detail":"Blender не построил исправленный сценарий"}]}
        return {"output":output}

    def review(state):
        progress("Контролёр: сравнение фотографий, ракурсов и инвентаря геометрии")
        try:
            result=model.review_generated(request,photos,state["output"],state["observations"])
        except Exception as exc:
            result={"status":"unavailable","summary":f"Проверка не выполнена ({type(exc).__name__})."}
        entry={"attempt":state["attempt"],"source_sha256":hashlib.sha256(state["source"].encode()).hexdigest(),
               "status":result["status"],"summary":result["summary"]}
        return {"review":result,"audit":state["audit"]+[entry]}

    def route(state):
        return "repair" if state["review"]["status"]=="needs_changes" and state["attempt"]<max_repairs else "save"

    def repair(state):
        progress("Моделировщик: исправление замечаний независимого контролёра")
        data={"request":request,"reference_count":len(photos),"reference_names":names,
              "base_source":state["source"],"observations":state["observations"],
              "review_feedback":state["review"]["summary"]}
        try:
            result=generate(data,require_change=True)
        except Exception as exc:
            progress("Автоправка не принята; сохраняется последняя рабочая модель")
            detail=str(exc)[:500] if isinstance(exc,ValueError) else "Ошибка вызова моделировщика"
            return {"repair_failed":True,"audit":state["audit"]+[{"repair_error":type(exc).__name__,"stage":"generate","detail":detail}]}
        return {"last_source":state["source"],"last_plan":state["plan"],"plan":result,
                "source":result["source"],"attempt":state["attempt"]+1,"repair_failed":False}

    def save(state):
        progress("Сохранение неизменяемой версии Python-кода и модели")
        review={**state["review"],"audit":state["audit"],"assumptions":state["plan"]["assumptions"],
                "observations":state["observations"],"repair_limit":max_repairs,
                "repair_failed":state["repair_failed"],"repairs_completed":state["attempt"],
                "stop_reason":"repair_failed" if state["repair_failed"] else ("pass" if state["review"]["status"]=="pass" else ("review_unavailable" if state["review"]["status"]=="unavailable" else "limit_reached"))}
        for i in range(state["attempt"]):
            previous=work/f"attempt-{i}"/"model.py"
            if previous.is_file():
                (state["output"]/f"attempt-{i}.py").write_bytes(previous.read_bytes())
        spec={"mode":"generated","object_count":len(compile_scene(state["source"]))}
        answer=state["plan"]["summary"]+"\n\nПредположения: "+state["plan"]["assumptions"]+"\n\nПроверка: "+review["summary"]
        if state["attempt"]:
            answer+=f"\n\nАвтоматических корректировок: {state['attempt']}."
        if state["repair_failed"]:
            answer+="\n\nПоследняя автоправка не прошла проверку, сохранена предыдущая рабочая попытка."
        folder.parent.mkdir(parents=True,exist_ok=True)
        state["output"].rename(folder)
        try:
            seq=store.save_version(pid,vid,parent,spec,review,request,photo_ids,answer)
        except Exception:
            shutil.rmtree(folder,ignore_errors=True)
            raise
        return {"seq":seq}

    graph=StateGraph(State)
    for name,fn in (("analyze",analyze),("plan",plan),("render",render),("review",review),("repair",repair),("save",save)):
        graph.add_node(name,fn)
    graph.add_edge(START,"analyze")
    graph.add_edge("analyze","plan")
    graph.add_edge("plan","render")
    graph.add_conditional_edges("render",lambda s:"save" if s["repair_failed"] else "review",{"save":"save","review":"review"})
    graph.add_conditional_edges("review",route,{"repair":"repair","save":"save"})
    graph.add_conditional_edges("repair",lambda s:"save" if s["repair_failed"] else "render",{"save":"save","render":"render"})
    graph.add_edge("save",END)
    try:
        result=graph.compile().invoke({},config={"recursion_limit":25})
        return vid,result["seq"]
    finally:
        shutil.rmtree(work,ignore_errors=True)
