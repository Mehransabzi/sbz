"""HTTP transport shared by the configured AI integrations."""
import hashlib
import json
import requests
from django.conf import settings


def configuration_signature(config):
    names = ("ai_model", "ai_base_url", "ai_chat_endpoint", "ai_api_format", "ai_system_role", "ai_vision_model", "ai_embedding_endpoint", "ai_research_endpoint", "ai_research_model", "updated_at")
    return hashlib.sha256(json.dumps([str(getattr(config, n, "")) for n in names]).encode()).hexdigest()[:20]


def ai_url(path, config):
    base = (getattr(config, "ai_base_url", "") or settings.GAPGPT_API_BASE_URL).rstrip("/")
    return base + path


def request_gapgpt(method, path, *, config=None, **kwargs):
    if config is None:
        from store.controlpanel.models import SiteConfiguration
        config = SiteConfiguration.current()
    proxy = getattr(settings, "GAPGPT_PROXY_URL", "").strip()
    if proxy:
        kwargs.setdefault("proxies", {"http": proxy, "https": proxy})
    kwargs.setdefault("allow_redirects", False)
    return requests.request(method, ai_url(path, config), **kwargs)


def post_gapgpt(path, *, config=None, **kwargs):
    return request_gapgpt("POST", path, config=config, **kwargs)


def get_models(config):
    from .protocol import AIServiceError, checked_json
    key = config.get_ai_api_key()
    if not key:
        raise AIServiceError("ابتدا کلید API هوش مصنوعی را ثبت کنید.")
    try:
        response = request_gapgpt("GET", "/models", config=config, headers={"Authorization": "Bearer " + key}, timeout=(5, 20))
        data = checked_json(response)
    except requests.RequestException as exc:
        raise AIServiceError("دریافت فهرست مدل‌ها از سرویس انجام نشد؛ آدرس و اتصال را بررسی کنید.") from exc
    rows = data.get("data", [])
    if not isinstance(rows, list):
        raise AIServiceError("پاسخ فهرست مدل‌ها با قالب این سرویس سازگار نیست.")
    return sorted({r["id"] for r in rows if isinstance(r, dict) and isinstance(r.get("id"), str) and len(r["id"]) <= 150})[:500]
