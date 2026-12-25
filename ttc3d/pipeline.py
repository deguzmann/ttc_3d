"""Bounded LangGraph workflow. Render candidates are separate until committed."""
from pathlib import Path
from typing import TypedDict
import shutil
import uuid

from .context import make_context
from .spec import RackSpec


class State(TypedDict, total=False):
    spec: RackSpec
    plan: dict
    review: dict
    audit: list
    attempt: int
    output: Path
    seq: int


def execute(store, pid, base, request, selected_photos, model, runner, max_repairs=0, history_turns=3, progress=lambda _:None):
    from langgraph.graph import StateGraph, START, END
    if not 0 <= max_repairs <= 2 or not 0 <= history_turns <= 3:
        raise ValueError("Некорректный предел итераций/истории")
    if base and base["project_id"] != pid:
        raise ValueError("Версия другого проекта")
    if any(p["project_id"] != pid for p in selected_photos):
        raise ValueError("Фото другого проекта")
    photos=[(store.root/p["path"]).read_bytes() for p in selected_photos]
    parent=base["id"] if base else None
    context=make_context(request,base,store.branch_messages(pid,parent,history_turns),photos,[p["name"] for p in selected_photos])
    vid=uuid.uuid4().hex
    folder=store.artifact_dir(pid,vid)
    work=folder.parent/(vid+".work")

    def plan(state):
        progress("Анализ запроса и выбранных фотографий")
        result=model.plan(context)
        spec=RackSpec(**base["spec"]) if base else RackSpec()
        spec=spec.patch(result["patch"])
        spec.level_heights()
        return {"spec":spec,"plan":result,"attempt":0,"audit":[]}

    def render(state):
        progress(f"Blender: построение и рендеры (попытка {state['attempt']+1})")
        output=work/f"attempt-{state['attempt']}"
        runner.build(state["spec"],output)
        return {"output":output}

    def review(state):
        progress("Мультимодальная визуальная проверка")
        try:
            result=model.review(state["spec"],request,state["plan"],photos,state["output"])
        except Exception as exc:
            # Do not claim review passed if endpoint unavailable or returned invalid JSON.
            result={"status":"unavailable","summary":f"Визуальная проверка не выполнена ({type(exc).__name__}).","patch":{}}
        return {"review":result,"audit":state["audit"]+[{"attempt":state["attempt"],"spec":state["spec"].to_dict(),"review":result}]}

    def route(state):
        review=state["review"]
        if review["status"]=="needs_changes" and review["patch"] and state["attempt"]<max_repairs:
            try:
                candidate=state["spec"].patch(review["patch"])
                candidate.level_heights()
                if candidate!=state["spec"]:
                    return "repair"
            except (ValueError,TypeError):
                pass
        return "save"

    def repair(state):
        return {"spec":state["spec"].patch(state["review"]["patch"]),"attempt":state["attempt"]+1}

    def save(state):
        progress("Сохранение версии и материалов")
        review={**state["review"],"audit":state["audit"],"assumptions":state["plan"]["assumptions"]}
        answer=(state["plan"]["summary"]+"\n\nПредположения: "+state["plan"]["assumptions"]+
                "\n\nПроверка: "+review["summary"])
        if state["attempt"]:
            answer += f"\n\nАвтоматических корректировок: {state['attempt']}."
        folder.parent.mkdir(parents=True,exist_ok=True)
        state["output"].rename(folder)
        try:
            seq=store.save_version(pid,vid,parent,state["spec"].to_dict(),review,request,
                                   [p["id"] for p in selected_photos],answer)
        except Exception:
            shutil.rmtree(folder,ignore_errors=True)
            raise
        return {"seq":seq}

    graph=StateGraph(State)
    for name,fn in (("plan",plan),("render",render),("review",review),("repair",repair),("save",save)):
        graph.add_node(name,fn)
    graph.add_edge(START,"plan")
    graph.add_edge("plan","render")
    graph.add_edge("render","review")
    graph.add_conditional_edges("review",route,{"repair":"repair","save":"save"})
    graph.add_edge("repair","render")
    graph.add_edge("save",END)
    try:
        result=graph.compile().invoke({},config={"recursion_limit":20})
        return vid,result["seq"]
    finally:
        shutil.rmtree(work,ignore_errors=True)
