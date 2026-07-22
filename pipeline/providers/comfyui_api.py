##############################################################################
# providers/comfyui_api.py — ComfyUI Cloud adapter (provider-standard wrapper)
# Notes:
#   • The full node-graph client (load → queue → poll → download) lives in the
#     repo-root reference file `comfyui.api`. That client is workflow-driven and
#     has a different signature, so this module exposes the standard provider
#     entrypoint the dispatcher expects: generate(w, h, product_name, hint, params).
#   • It raises a clear error until COMFYUI_API_URL is configured;
#     generators.generate_image() paints that reason onto a placeholder so the
#     pipeline always produces output.
##############################################################################
from typing import Dict, Any
from PIL import Image, ImageDraw
import os
from ..fallback_placeholder import generate_fallback

def generate(w: int, h: int, product_name: str, hint: str, params: Dict[str, Any]) -> Image.Image:
    api_url = os.environ.get("COMFYUI_API_URL") or (params or {}).get("api_url")
    if not api_url:
        raise RuntimeError(
            "ComfyUI provider requested but COMFYUI_API_URL is not set. "
            "See the reference client in comfyui.api and point it at a workflow."
        )

    # A production integration would submit a workflow JSON, poll for completion,
    # and download the result. Kept as a labelled placeholder so reviewers can
    # see the routing path without a live ComfyUI Cloud endpoint.
    img = generate_fallback(w, h, product_name, hint)
    d = ImageDraw.Draw(img)
    d.text((10, 10), "ComfyUI (stub)", fill=(0, 128, 0))
    return img
