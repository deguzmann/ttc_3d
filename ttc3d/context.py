"""Explicit bounded context: no full conversation, no old renders by default."""
from io import BytesIO
import base64
import json

MAX_PHOTOS = 4
MAX_REQUEST = 4000
MAX_HISTORY_CHARS = 2200


def normalize_image(data):
    from PIL import Image, ImageOps
    if len(data) > 20 * 1024 * 1024:
        raise ValueError("Фото больше 20 МБ")
    with Image.open(BytesIO(data)) as image:
        if image.width * image.height > 40_000_000:
            raise ValueError("Фото больше 40 мегапикселей")
        if image.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Поддерживаются JPEG, PNG, WebP")
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((1280, 1280))
        out = BytesIO()
        image.save(out, "JPEG", quality=83)
        return out.getvalue()


def image_block(data, mime="image/jpeg"):
    return {"type":"image_url", "image_url":{"url":f"data:{mime};base64,"+base64.b64encode(data).decode("ascii")}}


def make_context(request, base, history, photos, photo_names=None):
    if not request.strip() or len(request) > MAX_REQUEST:
        raise ValueError(f"Запрос: 1–{MAX_REQUEST} символов")
    if len(photos) > MAX_PHOTOS:
        raise ValueError(f"Выберите максимум {MAX_PHOTOS} фото")
    budget = MAX_HISTORY_CHARS
    chosen = []
    for row in reversed(history[-6:]):
        if budget <= 0:
            break
        content = row["content"][:min(600, budget)]
        chosen.append({"role": row["role"], "content": content})
        budget -= len(content)
    payload = {"request":request, "base_spec":base["spec"] if base else None,
               "previous_review": ({
                   "status":base["review"].get("status"),
                   "summary":str(base["review"].get("summary",""))[:800],
                   "assumptions":str(base["review"].get("assumptions",""))[:800],
               } if base else None), "recent_branch_messages":list(reversed(chosen)),
               "reference_count":len(photos), "reference_names":[str(x)[:200] for x in (photo_names or [])]}
    return [{"type":"text","text":json.dumps(payload, ensure_ascii=False)}] + [image_block(p) for p in photos]
