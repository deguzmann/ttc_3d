import base64
from pathlib import Path

ASSETS=Path(__file__).resolve().parents[1]/"assets"


def viewer_html(glb):
    """Inline GLB and trusted, local Three.js bundle; no external requests."""
    data=base64.b64encode(Path(glb).read_bytes()).decode("ascii")
    bundle=ASSETS/"viewer.bundle.js"
    if not bundle.is_file():
        raise FileNotFoundError("Нет локальной сборки Three.js. Выполните npm install и npm run build.")
    js=bundle.read_text(encoding="utf-8")
    scripts="<script>"+js.replace("</script","<\\/script")+"</script>"
    return """<!doctype html><html lang="ru"><meta charset="utf-8"><style>
html,body{margin:0;height:100%;font:13px system-ui;color:#25364b}body{display:flex;flex-direction:column;background:#eef2f6;border-radius:12px;overflow:hidden}
nav{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:10px 12px;background:#f8fafc;border-bottom:1px solid #dce3eb}
button{font:inherit;border:1px solid #cbd5e1;background:white;padding:7px 11px;border-radius:7px;color:#25364b;cursor:pointer}button:hover{background:#e2e8f0}
#viewport{position:relative;flex:1;min-height:0;overflow:hidden}canvas{display:block}
#status{position:absolute;top:12px;left:12px;right:12px;pointer-events:none;color:#526479;z-index:2}
footer{padding:8px 12px;color:#526479;background:#f8fafc}
</style><nav><button id="iso">Объём</button><button id="front">Спереди</button><button id="side">Сбоку</button><button id="top">Сверху</button></nav>
<div id="viewport"><span id="status">Загрузка Three.js и модели… Если загрузка не завершается, проверьте поддержку WebGL.</span></div>
<footer>Вращение: левая кнопка · Масштаб: колесо · Панорама: правая кнопка</footer>
<script id="glb-data" type="application/octet-stream">"""+data+"</script>"+scripts+"</html>"
