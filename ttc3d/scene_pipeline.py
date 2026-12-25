"""LangGraph: photo analysis -> stateful bpy tool agent -> review -> repair -> save."""
import json
from pathlib import Path
import shutil
from time import perf_counter
from typing import TypedDict
import uuid

from .blender_session import BlenderSession, MAX_CODE
from .context import make_context, image_block, normalize_image
from .object_types import GENERATION_PROFILES, STRUCTURED_TYPES, check_options

MAX_TOOL_TURNS=10


class State(TypedDict,total=False):
    observations:str
    output:Path
    attempt:int
    audit:list
    review:dict
    summary:str
    repair_failed:bool
    seq:int
    scene_description:dict
    assumptions:str


def execute_scene(store,pid,base,request,selected_photos,model,runner,max_repairs=0,
                  history_turns=3,progress=lambda _:None,session_factory=BlenderSession,
                  object_type=None,generation_profile=None):
    from langgraph.graph import StateGraph, START, END
    if not 0<=max_repairs<=2 or not 0<=history_turns<=3:
        raise ValueError("Недопустимый предел истории/итераций")
    if base and (base["project_id"]!=pid or base["spec"].get("mode")!="bpy"):
        raise ValueError("Для полноценного bpy выберите новую модель или версию bpy")
    object_type=object_type or (base["spec"].get("object_type","generic") if base else "generic")
    generation_profile=generation_profile or (base["spec"].get("generation_profile","standard") if base else "standard")
    check_options(object_type,generation_profile)
    if base and object_type!=base["spec"].get("object_type","generic"):
        raise ValueError("Тип объекта сохраняется в ветке; для смены типа выберите новую модель")
    profile=GENERATION_PROFILES[generation_profile]
    structured=object_type in STRUCTURED_TYPES
    if structured and base and not base["spec"].get("scene_description"):
        raise ValueError("В версии отсутствует описание компонентов")
    if any(p["project_id"]!=pid for p in selected_photos):
        raise ValueError("Фото другого проекта")
    photos=[(store.root/p["path"]).read_bytes() for p in selected_photos]
    names=[p["name"] for p in selected_photos]
    parent=base["id"] if base else None
    payload=json.loads(make_context(request,base,store.branch_messages(pid,parent,history_turns),photos,names)[0]["text"])
    if structured:
        payload["base_spec"]={"mode":"bpy","object_type":object_type}
    vid=uuid.uuid4().hex
    folder=store.artifact_dir(pid,vid)
    work=folder.parent/(vid+".work")
    session=session_factory(work/"session",runner.executable,runner.timeout,
                            parent=store.artifact_dir(pid,parent) if parent else None)
    tool_audit=[]
    started=perf_counter()
    timings={"reference_analysis_seconds":0.0,"attempts":[]}
    stage_checkpoint="initial_parent"
    if parent: session.save_checkpoint(stage_checkpoint)

    def analyze(state):
        cached=base["review"].get("observations") if base and base["photos"]==[p["id"] for p in selected_photos] else None
        use_cache=bool(photos and isinstance(cached,str) and cached.strip())
        progress("Аналитик: использую сохранённый анализ фотографий" if use_cache else "Аналитик: изучаю фотографии")
        start=perf_counter()
        observations=cached[:2400] if use_cache else (model.analyze_reference(photos,names) if photos else "Используй запрос.")
        timings["reference_analysis_seconds"]=round(perf_counter()-start,3)
        timings["reference_analysis_cached"]=use_cache
        return {"observations":observations,
                "attempt":0,"audit":[],"repair_failed":False,
                "scene_description":base["spec"].get("scene_description") if base else None}

    def component_modeling(state):
        from .components import apply_patch, build_source
        attempt=state["attempt"]
        progress(f"Компоненты: этап {attempt+1}, планировка и параметры")
        stage={"attempt":attempt,"model_calls":0,"model_seconds":0.0,"tool_seconds":0.0,
               "export_seconds":0.0,"review_seconds":0.0,"status":"incomplete"}
        timings["attempts"].append(stage)
        data={**payload,"observations":state["observations"],"scene_description":state["scene_description"],
              "object_type":object_type,"review_feedback":state.get("review",{}).get("summary")}
        for step in range(2):
            plan=None
            content=[{"type":"text","text":json.dumps(data,ensure_ascii=False)}]
            if step==0:
                content.extend(image_block(x) for x in photos)
            entry={"attempt":attempt,"step":step,"tool":"component_patch","model_seconds":0.0,"tool_seconds":0.0}
            try:
                stage["model_calls"]+=1
                start=perf_counter()
                try:
                    plan=model.plan_components(content,object_type,generation_profile)
                finally:
                    entry["model_seconds"]=round(perf_counter()-start,3)
                    stage["model_seconds"]+=entry["model_seconds"]
                description=apply_patch(state["scene_description"],plan["patch"],object_type,profile["component_limit"])
                source=build_source(description)
                if len(source)>MAX_CODE:
                    raise ValueError("Слишком большое описание: сократите компоненты или используйте повторения")
            except ValueError as exc:
                tool_audit.append({**entry,"status":"error","detail":str(exc)[:1800]})
                if step:
                    raise
                data={**data,"validation_error":str(exc)[:800]}
                if plan is not None:
                    data["invalid_patch"]=plan.get("patch")
                progress("Проверка параметров: исправляю описание компонентов")
                continue
            progress("Blender: сборка изменённых компонентов")
            start=perf_counter()
            try:
                session.call("execute_blender_code",{"code":source})
            finally:
                entry["tool_seconds"]=round(perf_counter()-start,3)
                stage["tool_seconds"]+=entry["tool_seconds"]
            tool_audit.append({**entry,"status":"ok","finalize":True,
                               "upsert_ids":[x["id"] for x in plan["patch"].get("upsert",[])],
                               "removed_ids":plan["patch"].get("remove",[])})
            out=work/f"attempt-{attempt}"
            progress("Blender: экспорт и контрольные ракурсы")
            start=perf_counter()
            try:
                session.export_model(out)
            finally:
                stage["export_seconds"]=round(perf_counter()-start,3)
            session.save_checkpoint(f"auto_{attempt}")
            stage["status"]="exported"
            return {"output":out,"summary":plan["summary"],"assumptions":plan.get("assumptions",""),
                    "scene_description":description}

    def modeling(state):
        if structured:
            return component_modeling(state)
        attempt=state["attempt"]
        progress(f"Blender API: этап {attempt+1}, подготовка комплексного bpy-сценария")
        stage={"attempt":attempt,"model_calls":0,"model_seconds":0.0,"tool_seconds":0.0,
               "export_seconds":0.0,"review_seconds":0.0,"status":"incomplete"}
        timings["attempts"].append(stage)
        trace=[]
        last_image=None
        failed_code=None
        changed=False
        summary=""
        turn_limit=min(MAX_TOOL_TURNS,profile["tool_turns"])
        for step in range(turn_limit):
            # Keep observations and recent results; resend images only initially or for visual inspection.
            scene=session.get_scene_info()
            inventory_limit=profile["inventory_limit"]
            compact={"object_count":scene["object_count"],"objects":[
                {k:o.get(k) for k in ("name","type","dimensions","location","materials","modifiers")}
                for o in scene.get("objects",[])[:inventory_limit]],"truncated":scene.get("truncated",False) or len(scene.get("objects",[]))>inventory_limit}
            data={**payload,"observations":state["observations"],"scene":compact,
                  "review_feedback":state.get("review",{}).get("summary"),
                  "checkpoint_names":list(session.checkpoints),
                  "recent_tool_results":trace[-3:],"remaining_turns":turn_limit-step,
                  "object_type":object_type,"generation_profile":generation_profile,
                  "phase":"repair" if attempt else "build",
                  "reference_images_included":bool(photos and (step==0 or last_image is not None))}
            if failed_code is not None:
                data["failed_code"]=failed_code
            content=[{"type":"text","text":json.dumps(data,ensure_ascii=False)}]
            if data["reference_images_included"]:
                content.extend(image_block(x) for x in photos)
            if last_image is not None:
                content.extend([{"type":"text","text":"Последний запрошенный рендер сцены"},
                                image_block(last_image)])
            entry={"attempt":attempt,"step":step,"model_seconds":0.0,"tool_seconds":0.0}
            tool=None
            args={}
            try:
                stage["model_calls"]+=1
                start=perf_counter()
                try:
                    if object_type=="generic" and generation_profile=="standard":
                        action=model.choose_scene_action(content)
                    else:
                        action=model.choose_scene_action(content,object_type,generation_profile)
                finally:
                    entry["model_seconds"]=round(perf_counter()-start,3)
                    stage["model_seconds"]+=entry["model_seconds"]
                tool=action.get("tool")
                entry["tool"]=tool
                if tool=="done":
                    if not changed: raise ValueError("Сначала выполните изменение сцены")
                    summary=str(action.get("summary","Модель создана"))[:1400]
                    tool_audit.append({**entry,"status":"ok"})
                    break
                args=action.get("args",{})
                progress(f"Инструмент: {tool}")
                start=perf_counter()
                try:
                    result=session.call(tool,args)
                finally:
                    entry["tool_seconds"]=round(perf_counter()-start,3)
                    stage["tool_seconds"]+=entry["tool_seconds"]
                if tool=="execute_blender_code":
                    changed=True
                    failed_code=None
                    last_image=None
                    result={"object_count":result["object_count"],"objects":[o["name"] for o in result["objects"][:60]]}
                elif tool=="restore_checkpoint":
                    last_image=None
                elif tool=="render_scene":
                    last_image=normalize_image(result.read_bytes())
                    result={"view":args["view"]}
                elif tool=="export_model":
                    result={"exported":True}
                trace.append({"tool":tool,"result":json.dumps(result,ensure_ascii=False)[:4500]})
                finalize=(tool=="execute_blender_code" and action.get("finalize") is True
                          and session.get_scene_info()["object_count"]>0)
                tool_audit.append({**entry,"status":"ok","finalize":finalize})
                progress(f"Запрос модели: {entry['model_seconds']:.1f} с · инструмент: {entry['tool_seconds']:.1f} с")
                if finalize:
                    summary=str(action.get("summary","Модель создана"))[:1400]
                    break
            except Exception as exc:
                # The model receives only bounded local Blender diagnostics, not API bodies or credentials.
                detail=str(exc)[:1800] if isinstance(exc,(ValueError,RuntimeError,SyntaxError)) else type(exc).__name__
                if tool=="execute_blender_code" and isinstance(args,dict) and isinstance(args.get("code"),str):
                    failed_code=args["code"][:MAX_CODE]
                trace.append({"tool":"error","result":detail})
                tool_audit.append({**entry,"status":"error","detail":detail})
        if not changed or not session.get_scene_info()["object_count"]:
            raise RuntimeError("Агент не создал рабочую геометрию")
        if not summary:
            summary="Достигнут лимит вызовов инструментов; сохранена рабочая сцена."
        out=work/f"attempt-{attempt}"
        progress("Blender: экспорт модели и создание контрольных рендеров")
        start=perf_counter()
        try:
            session.export_model(out)
        finally:
            stage["export_seconds"]=round(perf_counter()-start,3)
        session.save_checkpoint(f"auto_{attempt}")
        stage["status"]="exported"
        return {"output":out,"summary":summary}

    def build(state):
        return modeling(state)

    def review(state):
        progress("Контролёр: сравнение исходных фото и рендеров Blender")
        start=perf_counter()
        try:
            if structured and hasattr(model,"review_components"):
                result=model.review_components(request,photos,names,state["output"],state["observations"],
                                               state["scene_description"],generation_profile)
            elif hasattr(model,"review_bpy"):
                result=model.review_bpy(request,photos,names,state["output"],state["observations"])
            else:
                result=model.review_generated(request,photos,state["output"],state["observations"])
        except Exception as exc:
            status=getattr(exc,"status_code",None)
            result={"status":"unavailable","summary":f"Проверка не выполнена ({type(exc).__name__}"+(f", HTTP {status}" if isinstance(status,int) else "")+")."}
        finally:
            timings["attempts"][-1]["review_seconds"]=round(perf_counter()-start,3)
        return {"review":result,"audit":state["audit"]+[{"attempt":state["attempt"],**result}]}

    def repair(state):
        next_attempt=state["attempt"]+1
        try:
            result=modeling({**state,"attempt":next_attempt})
            return {**result,"attempt":next_attempt}
        except Exception as exc:
            timings["attempts"][-1]["status"]="repair_failed"
            session.restore_checkpoint(f"auto_{state['attempt']}")
            progress("Правка не удалась: восстановлена контрольная точка")
            detail=str(exc)[:800] if isinstance(exc,(ValueError,RuntimeError,SyntaxError)) else type(exc).__name__
            return {"repair_failed":True,"audit":state["audit"]+[{"repair_error":type(exc).__name__,"detail":detail}]}

    def save(state):
        progress("Сохраняю сцену, рендеры, исходники и журнал инструментов")
        result=state["review"]
        timings["total_seconds"]=round(perf_counter()-started,3)
        review={**result,"observations":state["observations"],"audit":state["audit"],
                "timings":timings,
                "tool_audit":tool_audit,"repair_limit":max_repairs,"repairs_completed":state["attempt"],
                "repair_failed":state["repair_failed"],
                "stop_reason":"repair_failed" if state["repair_failed"] else ("pass" if result["status"]=="pass" else "review_unavailable" if result["status"]=="unavailable" else "limit_reached")}
        if structured:
            review["assumptions"]=state.get("assumptions","")
        spec={"mode":"bpy","object_count":session.get_scene_info()["object_count"]}
        if object_type!="generic" or generation_profile!="standard":
            spec.update(object_type=object_type,generation_profile=generation_profile)
        if structured:
            spec["scene_description"]=state["scene_description"]
            (state["output"]/"scene_description.json").write_text(json.dumps(state["scene_description"],ensure_ascii=False,indent=2),encoding="utf-8")
        (state["output"]/"spec.json").write_text(json.dumps(spec),encoding="utf-8")
        folder.parent.mkdir(parents=True,exist_ok=True)
        state["output"].rename(folder)
        try:
            seq=store.save_version(pid,vid,parent,spec,review,request,[p["id"] for p in selected_photos],
                                   state["summary"]+"\n\nПроверка: "+result["summary"])
        except Exception:
            shutil.rmtree(folder,ignore_errors=True)
            raise
        return {"seq":seq}

    g=StateGraph(State)
    for n,f in (("analyze",analyze),("build",build),("review",review),("repair",repair),("save",save)):
        g.add_node(n,f)
    g.add_edge(START,"analyze")
    g.add_edge("analyze","build")
    g.add_edge("build","review")
    g.add_conditional_edges("review",lambda s:"repair" if s["review"]["status"]=="needs_changes" and s["attempt"]<max_repairs else "save")
    g.add_conditional_edges("repair",lambda s:"save" if s["repair_failed"] else "review")
    g.add_edge("save",END)
    try:
        return vid,g.compile().invoke({},config={"recursion_limit":25})["seq"]
    finally:
        shutil.rmtree(work,ignore_errors=True)
