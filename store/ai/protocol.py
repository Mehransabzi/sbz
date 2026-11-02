"""Adapt chat requests to the selected API without model-specific sampling options."""
import requests
from .client import post_gapgpt


class AIServiceError(RuntimeError):
    pass


def checked_json(response):
    if not 200 <= response.status_code < 300:
        status = response.status_code
        if status in (401, 403):
            message = "کلید API رد شد یا دسترسی به مدل ندارید؛ کلید و مجوز مدل را بررسی کنید."
        elif status == 404:
            message = "مسیر API یا شناسه مدل پیدا نشد؛ endpoint و فهرست مدل‌های سرویس را بررسی کنید."
        elif status in (400, 422):
            message = "سرویس قالب درخواست یا مدل را نپذیرفت؛ قالب API، مسیر چت و نحوه ارسال دستور راهنما را بررسی کنید."
        elif status == 429:
            message = "اعتبار سرویس یا سقف درخواست‌ها محدود شده است؛ وضعیت حساب سرویس را بررسی کنید."
        elif 300 <= status < 400:
            message = "آدرس API ریدایرکت می‌شود؛ آدرس نهایی سرویس را در تنظیمات ثبت کنید."
        else:
            message = "سرویس هوش مصنوعی فعلاً پاسخ موفق نداد؛ کمی بعد دوباره تلاش کنید."
        raise AIServiceError(f"{message} (HTTP {status})")
    try:
        data = response.json()
    except ValueError as exc:
        raise AIServiceError("پاسخ سرویس JSON معتبر نیست؛ آدرس API را بررسی کنید.") from exc
    if not isinstance(data, dict):
        raise AIServiceError("ساختار پاسخ سرویس هوش مصنوعی معتبر نیست.")
    return data


def message_payload(config, messages, model):
    role_mode = getattr(config, "ai_system_role", "auto")
    if role_mode == "auto":
        role_mode = "user" if "gemma" in model.casefold() else "system"
    rows = [dict(row) for row in messages]
    instructions = [r["content"] for r in rows if r.get("role") in {"system", "developer"}]
    rows = [r for r in rows if r.get("role") not in {"system", "developer"}]
    if role_mode == "user" and instructions:
        prefix = "\n\n".join(str(x) for x in instructions)
        if rows and rows[0].get("role") == "user" and isinstance(rows[0].get("content"), str):
            rows[0]["content"] = prefix + "\n\nپیام کاربر:\n" + rows[0]["content"]
        else:
            rows.insert(0, {"role": "user", "content": prefix})
    elif instructions:
        rows.insert(0, {"role": role_mode, "content": "\n\n".join(str(x) for x in instructions)})
    if role_mode == "user":
        merged = []
        for row in rows:
            if merged and merged[-1]["role"] == row["role"]:
                before, after = merged[-1]["content"], row["content"]
                if isinstance(before, str) and isinstance(after, str):
                    merged[-1]["content"] = before + "\n\n" + after
                else:
                    merged[-1]["content"] = (before if isinstance(before, list) else [{"type": "text", "text": before}]) + (after if isinstance(after, list) else [{"type": "text", "text": after}])
            else:
                merged.append(row)
        rows = merged
    api_format = getattr(config, "ai_api_format", "chat_completions")
    if api_format == "responses":
        converted = []
        for row in rows:
            content = row.get("content")
            if isinstance(content, list):
                content = [{"type": "input_text", "text": part.get("text", "")} if part.get("type") == "text" else {"type": "input_image", "image_url": part.get("image_url", {}).get("url", "")} for part in content if isinstance(part, dict) and part.get("type") in {"text", "image_url"}]
            converted.append({"role": row["role"], "content": content})
        return {"model": model, "input": converted, "stream": False}
    return {"model": model, "messages": rows, "stream": False}


def response_text(data, api_format):
    if api_format == "responses":
        if data.get("status") in {"failed", "incomplete", "cancelled"}:
            raise AIServiceError("مدل پاسخ را کامل نکرد؛ محدودیت خروجی یا وضعیت سرویس را بررسی کنید.")
        if isinstance(data.get("output_text"), str) and data["output_text"].strip():
            return data["output_text"].strip()
        parts = [part.get("text", "") for item in data.get("output", []) if isinstance(item, dict) and item.get("type") == "message" for part in item.get("content", []) if isinstance(part, dict) and part.get("type") == "output_text"]
        text = "\n".join(p for p in parts if isinstance(p, str))
    else:
        choices = data.get("choices") or []
        first = choices[0] if choices and isinstance(choices[0], dict) else {}
        content = (first.get("message") or {}).get("content", "")
        text = content if isinstance(content, str) else "".join(part.get("text", "") for part in content if isinstance(part, dict) and isinstance(part.get("text"), str)) if isinstance(content, list) else ""
    if not text.strip():
        raise AIServiceError("پاسخ متنی از مدل دریافت نشد؛ مدل باید چت متنی را پشتیبانی کند.")
    return text.strip()


def complete(config, messages, *, model=None, post=None, timeout=(8, 50)):
    key = config.get_ai_api_key()
    if not key:
        raise AIServiceError("کلید API هوش مصنوعی در بخش تنظیمات هوش مصنوعی ثبت نشده است.")
    model = model or config.ai_model
    payload = message_payload(config, messages, model)
    path = getattr(config, "ai_chat_endpoint", "/chat/completions")
    try:
        response = (post or post_gapgpt)(path, config=config, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, json=payload, timeout=timeout)
    except requests.Timeout as exc:
        raise AIServiceError("زمان پاسخ سرویس تمام شد؛ اتصال یا زمان پاسخ مدل را بررسی کنید.") from exc
    except requests.RequestException as exc:
        raise AIServiceError("ارتباط با سرویس هوش مصنوعی برقرار نشد؛ آدرس سرویس و اتصال سرور را بررسی کنید.") from exc
    try:
        return response_text(checked_json(response), getattr(config, "ai_api_format", "chat_completions"))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise AIServiceError("ساختار پاسخ با قالب انتخاب‌شده سازگار نیست؛ Chat Completions یا Responses را بررسی کنید.") from exc
