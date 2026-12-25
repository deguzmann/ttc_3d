import streamlit as st

from ttc3d.config import Settings
from ttc3d.storage import Store
from ttc3d.context import normalize_image, MAX_PHOTOS, MAX_REQUEST
from ttc3d.blender import BlenderRunner, find_blender
from ttc3d.llm import VisionModel
from ttc3d.pipeline import execute
from ttc3d.generated_pipeline import execute_generated
from ttc3d.scene_pipeline import execute_scene
from ttc3d.spec import RackSpec
from ttc3d.viewer import viewer_html, ASSETS
from ttc3d.object_types import OBJECT_TYPES, TYPE_HELP, GENERATION_PROFILES, STRUCTURED_TYPES

st.set_page_config(page_title="TTC 3D",page_icon="📐",layout="wide",initial_sidebar_state="expanded")
st.markdown("""<style>
.block-container{padding-top:2rem;max-width:1600px}
[data-testid="stSidebar"]{border-right:1px solid rgba(100,116,139,.18)}
[data-testid="stMetric"]{border:1px solid rgba(100,116,139,.22);padding:12px;border-radius:10px}
</style>""",unsafe_allow_html=True)
try:
    settings=Settings.load()
    store=Store(settings.data_dir)
except Exception as exc:
    st.error(f"Ошибка конфигурации: {exc}")
    st.stop()

with st.sidebar:
    st.title("TTC 3D")
    st.caption("Рабочая область моделирования")
    with st.form("new_project",clear_on_submit=True):
        new_name=st.text_input("Название проекта",placeholder="Стеллаж склада",max_chars=100)
        if st.form_submit_button("Создать проект",width="stretch"):
            try:
                st.session_state["project"]=store.create_project(new_name)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    projects=store.projects()
    if not projects:
        st.info("Создайте первый проект.")
        st.stop()
    names={p["id"]:p["name"] for p in projects}
    pid=st.selectbox("Проект",list(names),format_func=names.get,key="project")
    st.divider()
    st.subheader("Фотографии")
    uploads=st.file_uploader("Добавить референсы",type=["jpg","jpeg","png","webp"],
                             accept_multiple_files=True,key=f"uploads-{pid}")
    if uploads and st.button("Сохранить фото",width="stretch"):
        added=[]
        for upload in uploads:
            try:
                added.append(store.add_photo(pid,upload.name,normalize_image(upload.getvalue()))["id"])
            except Exception as exc:
                st.error(f"{upload.name}: {exc}")
        if added:
            key=f"refs-{pid}"
            st.session_state[key]=list(dict.fromkeys(added+st.session_state.get(key,[])))[:MAX_PHOTOS]
            st.success(f"Фото сохранены: {len(added)}")
    photos=store.photos(pid)
    photo_map={p["id"]:p for p in photos}
    refs_key=f"refs-{pid}"
    if refs_key not in st.session_state:
        st.session_state[refs_key]=list(photo_map)[-MAX_PHOTOS:]
    selected=st.multiselect("Передать модели в следующем запросе",list(photo_map),format_func=lambda p:photo_map[p]["name"],
                            max_selections=MAX_PHOTOS,key=f"refs-{pid}")
    if selected:
        for col, photo in zip(st.columns(len(selected)),selected):
            col.image(str(store.root/photo_map[photo]["path"]),width="stretch")
    st.caption("Фото отправляются на настроенный API. Максимум 4 за запрос.")
    st.divider()
    st.subheader("Контекст")
    history_turns=st.slider("Предыдущих пар сообщений",0,3,3,key=f"history-{pid}")
    repair=st.checkbox("Разрешить автоматическое исправление по рендерам",
                       value=False,disabled=settings.max_repairs==0,key=f"repair-{pid}",
                       help="ИИ может изменить параметры; проверьте результат. Предел из .env.")
    st.caption(f"Лимит автоправок из .env: {settings.max_repairs}. Активный лимит: {settings.max_repairs if repair else 0}.")
    with st.expander("Состояние окружения"):
        try:
            blender_executable=find_blender(settings.blender_path)
            st.success("Blender найден")
            st.caption(blender_executable)
        except FileNotFoundError as exc:
            st.warning(str(exc))
        if not settings.model or settings.model=="your-vision-model":
            st.warning("Укажите OPENAI_MODEL в .env")
        else:
            st.caption(f"Модель: {settings.model}")
        st.caption(f"API: {settings.base_url}")
        st.caption("Three.js: "+("локальная сборка" if (ASSETS/"viewer.bundle.js").is_file() else "локальная сборка отсутствует"))

st.title(names[pid])
versions=store.versions(pid)
by_id={v["id"]:v for v in versions}
version_key=f"version-{pid}"
pending_key=f"pending-version-{pid}"
if pending_key in st.session_state:
    st.session_state[version_key]=st.session_state.pop(pending_key)
if version_key not in st.session_state:
    st.session_state[version_key]=versions[0]["id"] if versions else "new"
parent=st.sidebar.selectbox("Версия для просмотра и правки",
                           [v["id"] for v in versions]+["new"],
                           format_func=lambda v:f"v{by_id[v]['seq']} · {by_id[v]['request'][:45]}" if v!="new" else "Новая модель",
                           key=version_key)
base=by_id.get(parent)
base_mode=base["spec"].get("mode") if base else None
generated_base=base_mode in ("generated","bpy")
with st.sidebar:
    modes=["Полный Blender API (bpy)","Генеративное (Python)","Параметрическое (стеллаж)"]
    mode=st.radio("Способ моделирования",modes,index={"bpy":0,"generated":1}.get(base_mode,2 if base else 0),
                  key=f"mode-{pid}-{parent}",disabled=bool(base),
                  help="Полный bpy работает с текущей сценой; ограниченный Python и прежние версии сохраняются.")
    full_bpy=mode.startswith("Полный")
    stored_type=base["spec"].get("object_type","generic") if base else "generic"
    if full_bpy:
        object_type=st.selectbox("Тип объекта",list(OBJECT_TYPES),format_func=OBJECT_TYPES.get,
                                index=list(OBJECT_TYPES).index(stored_type),
                                key=f"object-type-{pid}-{parent}",disabled=bool(base),
                                help="Тип сохраняется в версии и определяет сценарий построения. Для другого типа выберите «Новая модель».")
        st.caption(TYPE_HELP[object_type])
        stored_profile=base["spec"].get("generation_profile","standard") if base else "compact"
        generation_profile=st.selectbox("Профиль генерации",list(GENERATION_PROFILES),
                                       format_func=lambda x:GENERATION_PROFILES[x]["label"],
                                       index=list(GENERATION_PROFILES).index(stored_profile),
                                       key=f"generation-profile-{pid}-{parent}",
                                       help="Компактный: короче ответы, меньше контекст и число шагов агента. Полный: больше бюджет для сложной геометрии. Модель API остаётся выбранной в .env.")
    else:
        object_type="generic" if mode.startswith("Генеративное") else "rack"
        st.selectbox("Тип объекта",[object_type],format_func=OBJECT_TYPES.get,
                     key=f"legacy-object-type-{pid}-{parent}-{object_type}",disabled=True,
                     help="Выбор категорий доступен в режиме «Полный Blender API (bpy)» для новой модели.")
    structured=full_bpy and object_type in STRUCTURED_TYPES
    trusted=False
    if full_bpy and not structured:
        st.warning("Без песочницы: сгенерированный Python выполняется с правами вашего пользователя.")
        trusted=st.checkbox("Разрешаю выполнение доверенного Python-кода",key=f"trust-{pid}")
left,right=st.columns([1,1.65],gap="large")

with left:
    st.subheader("Чат моделирования")
    st.caption("Правки создают новую версию. Выбор старой версии создаёт новую ветку.")
    messages=store.branch_messages(pid,base["id"],3) if base else []
    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    if not messages:
        examples={
            "studio":"Создай студию 8 × 12 м, высота 3,5 м: акустические панели на боковых стенах, стол, кресло и две колонки. Покажи помещение в разрезе.",
            "rack":"Создай стеллаж из 3 секций шагом 2 м, высотой 3 м, с 4 ярусами и оранжевыми балками.",
            "product":"Создай предмет по фотографиям. Сохрани силуэт, пропорции, характерные детали и цвета.",
            "generic":"Создай 3D-модель по фотографиям и описанию. Сохрани пропорции, количество деталей и материалы.",
        }
        st.info("Загрузите фотографии или опишите объект: размеры, составные части, расположение и цвета.")
        st.markdown("**Пример:** "+examples[object_type])
    with st.form(f"request-{pid}",clear_on_submit=True):
        request=st.text_area("Запрос или правка",placeholder="Опишите объект или изменения текущей модели…",
                             max_chars=MAX_REQUEST,height=105)
        submit=st.form_submit_button("Построить модель" if not base else "Создать новую версию",
                                     type="primary",width="stretch")
    if submit:
        if full_bpy and not structured and not trusted:
            st.warning("Подтвердите выполнение доверенного Python-кода в боковой панели.")
        elif not request.strip():
            st.warning("Введите запрос.")
        else:
            status=st.status("Создание 3D-модели",expanded=True)
            try:
                find_blender(settings.blender_path)
                model=VisionModel(settings)
                workflow=execute_scene if full_bpy else (execute_generated if mode.startswith("Генеративное") else execute)
                vid,seq=workflow(store,pid,base,request,[photo_map[x] for x in selected],model,
                                BlenderRunner(settings.blender_path,settings.blender_timeout),
                                max_repairs=settings.max_repairs if repair else 0,
                                history_turns=history_turns,progress=lambda s:status.write(s),
                                **({"object_type":object_type,"generation_profile":generation_profile} if full_bpy else {}))
                # Widget value may only be changed before next widget instantiation.
                st.session_state[f"pending-version-{pid}"]=vid
                status.update(label=f"Версия v{seq} готова",state="complete")
                st.rerun()
            except Exception as exc:
                status.update(label="Не удалось построить модель",state="error")
                # Avoid echoing API keys, request body or base64 from exceptions.
                message=str(exc) if isinstance(exc,(ValueError,FileNotFoundError,RuntimeError)) else type(exc).__name__
                st.error(message[:3000].replace(settings.api_key,"[ключ]") if settings.api_key else message[:3000])

with right:
    st.subheader("3D-модель")
    if not base:
        st.info("После построения здесь появится вращаемая модель, размеры и визуальная проверка.")
    else:
        folder=store.root/base["path"]
        if generated_base:
            st.metric("Объекты геометрии",base["spec"]["object_count"])
            saved_type=base["spec"].get("object_type","generic")
            st.caption(OBJECT_TYPES[saved_type]+" · Габариты ориентировочные.")
        else:
            spec=RackSpec(**base["spec"])
            cols=st.columns(4)
            for col,label,value in zip(cols,("Ширина","Глубина","Высота","Секции / ярусы"),
                                       (f"{spec.width_m:.2f} м",f"{spec.depth_m:.2f} м",f"{spec.height_m:.2f} м",f"{spec.bays} / {spec.levels}")):
                col.metric(label,value)
        component_description=base["spec"].get("scene_description")
        view_tab, render_tab, spec_tab=st.tabs(["Интерактивный GLB","Рендеры и проверка","Описание сцены" if component_description else ("Python-код" if generated_base else "Параметры")])
        with view_tab:
            if (folder/"rack.glb").is_file():
                try:
                    st.iframe(viewer_html(folder/"rack.glb"),height=550)
                except FileNotFoundError as exc:
                    st.warning(str(exc))
            else:
                st.error("Файл модели не найден.")
            files=[("rack.glb","model/gltf-binary"),("rack.blend","application/octet-stream"),("spec.json","application/json")]
            if generated_base:
                files.append(("model.py","text/x-python"))
            if base_mode=="bpy":
                files.append(("scene.blend","application/octet-stream"))
            if component_description:
                files.append(("scene_description.json","application/json"))
            links=st.columns(len(files))
            for c,(filename,mime) in zip(links,files):
                if (folder/filename).is_file():
                    c.download_button(filename,(folder/filename).read_bytes(),file_name=filename,mime=mime,width="stretch")
        with render_tab:
            for col,file,label in zip(st.columns(2),("front.png","angle.png"),("Фронтальный вид","Перспектива")):
                if (folder/file).is_file():
                    col.image(str(folder/file),caption=label,width="stretch")
            if generated_base:
                for col,file,label in zip(st.columns(2),("side.png","top.png"),("Боковой вид","Вид сверху")):
                    if (folder/file).is_file():
                        col.image(str(folder/file),caption=label,width="stretch")
                if (folder/"scene_inventory.json").is_file():
                    import json
                    with st.expander("Фактический инвентарь Blender"):
                        st.json(json.loads((folder/"scene_inventory.json").read_text(encoding="utf-8")))
            if base_mode=="bpy" and (folder/"back.png").is_file():
                st.image(str(folder/"back.png"),caption="Вид сзади",width="stretch")
            review=base["review"]
            if review.get("observations"):
                with st.expander("Наблюдения аналитика"):
                    st.write(review["observations"])
            if review.get("repair_limit") is not None:
                completed=review.get("repairs_completed",max((x.get("attempt",0) for x in review.get("audit",[]) if "attempt" in x),default=0))
                st.caption(f"Автоправки: {completed} из {review['repair_limit']} · визуальных проверок: {sum('status' in x for x in review.get('audit',[]))}")
            if review.get("repair_failed"):
                st.warning("Автоправка не прошла проверку; сохранена последняя рабочая попытка.")
                error=next((x for x in reversed(review.get("audit",[])) if x.get("repair_error")), {})
                if error:
                    st.caption(f"Причина остановки: {error.get('detail',error['repair_error'])}")
            if review["status"]=="pass":
                st.success("Визуальная проверка пройдена")
            elif review["status"]=="needs_changes":
                st.warning("ИИ обнаружил отличия — требуется проверка")
            else:
                st.warning("Визуальная проверка не выполнена")
            st.write(review.get("summary",""))
            st.caption("Оценка ИИ не является инженерной проверкой.")
            if review.get("assumptions"):
                st.write("Предположения:",review["assumptions"])
            with st.expander("Журнал итераций"):
                st.json(review.get("audit",[]))
            if review.get("tool_audit"):
                with st.expander("Действия агента Blender"):
                    st.json(review["tool_audit"])
            if review.get("timings"):
                timings=review["timings"]
                attempts=timings["attempts"]
                st.caption(f"До сохранения: {timings['total_seconds']:.1f} с · запросов агента: {sum(x['model_calls'] for x in attempts)}")
                with st.expander("Производительность Blender API"):
                    st.write(f"Анализ фотографий: {timings['reference_analysis_seconds']:.1f} с")
                    st.table([{"Этап":x["attempt"]+1,"Запросы агента":x["model_calls"],
                               "Модель, с":round(x["model_seconds"],1),"Инструменты, с":round(x["tool_seconds"],1),
                               "Экспорт/рендеры, с":round(x["export_seconds"],1),
                               "Контроль, с":round(x["review_seconds"],1)} for x in attempts])
                    st.caption("Время запросов агента не включает отдельные запросы анализа фото и визуального контролёра.")
        with spec_tab:
            if component_description:
                st.caption("Планировка и компоненты. Правки меняют параметры выбранных частей сцены.")
                st.json(component_description)
                if (folder/"model.py").is_file():
                    with st.expander("Код сборки Blender"):
                        st.code((folder/"model.py").read_text(encoding="utf-8"),language="python")
            elif generated_base:
                if (folder/"model.py").is_file():
                    if base_mode=="bpy":
                        st.caption("Журнал Python-команд текущей версии. Для продолжения используется scene.blend.")
                    st.code((folder/"model.py").read_text(encoding="utf-8"),language="python")
                else:
                    st.error("Исходник модели отсутствует.")
            else:
                st.json(spec.to_dict())
            parent_label=by_id.get(base["parent_id"],{}).get("seq")
            st.caption(f"v{base['seq']} · родитель: "+(f"v{parent_label}" if parent_label else "нет"))
            if base["photos"]:
                st.caption("Референсы этой версии: "+", ".join(photo_map[x]["name"] for x in base["photos"] if x in photo_map))
