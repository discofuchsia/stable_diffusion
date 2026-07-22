##############################################################################
# pipeline/adapters.py — Provider dispatcher
# Central place to:
#   • Read GEN_PROVIDER from env (or brief)
#   • Route to the correct provider impl
#     (sdxl, stability, comfyui, firefly, placeholder)
#
# Provider modules are imported lazily inside generate_with_provider() so that
# a missing optional dependency (e.g. torch for sdxl) or an unconfigured
# provider never breaks importing this dispatcher — only selecting it does.
##############################################################################
import os
from typing import Optional, Dict, Any
from PIL import Image

# Every provider the dispatcher knows how to route to.
_VALID_PROVIDERS = {"sdxl", "stability", "comfyui", "firefly", "placeholder"}

def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    """Helper to read environment variables with a default."""
    return os.environ.get(name, default)

def choose_provider(name: Optional[str]) -> str:
    """Resolve provider from explicit name → env → default."""
    n = (name or _env("GEN_PROVIDER") or "placeholder").strip().lower()
    if n in _VALID_PROVIDERS:
        return n
    return "placeholder"

def generate_with_provider(
    provider: str, w: int, h: int, product_name: str, hint: str, params: Dict[str, Any]
) -> Image.Image:
    """Call into the chosen provider module (imported lazily on demand)."""
    if provider == "sdxl":
        from .providers import sdxl_diffusers
        return sdxl_diffusers.generate(w, h, product_name, hint, params=params)
    elif provider == "stability":
        from .providers import stability_api
        return stability_api.generate(w, h, product_name, hint, params=params)
    elif provider == "comfyui":
        from .providers import comfyui_api
        return comfyui_api.generate(w, h, product_name, hint, params=params)
    elif provider == "firefly":
        from .providers import firefly_api
        return firefly_api.generate(w, h, product_name, hint, params=params)
    else:
        # Default local placeholder (no network, no heavy deps)
        from .fallback_placeholder import generate_fallback
        return generate_fallback(w, h, product_name, hint)
