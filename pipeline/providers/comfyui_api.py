##############################################################################
# providers/comfyui_api.py — ComfyUI Cloud adapter (provider-standard wrapper)
# Notes:
#   • The full node-graph client (load → queue → poll → download) lives in the
#     repo-root reference file `comfyui.api`. That client is workflow-driven and
#     has a different signature, so this module exposes the standard provider
#     entrypoint the dispatcher expects: generate(w, h, product_name, hint, params).
#   • Until the live call is implemented this always raises a clear error —
#     missing COMFYUI_API_URL, or "not implemented" when it is set — rather than
#     faking a result. generators.generate_image() catches it and paints the
#     reason onto a placeholder, so the pipeline still produces visible output.
##############################################################################
from typing import Dict, Any
from PIL import Image
import os

def generate(w: int, h: int, product_name: str, hint: str, params: Dict[str, Any]) -> Image.Image:
    api_url = os.environ.get("COMFYUI_API_URL") or (params or {}).get("api_url")
    if not api_url:
        raise RuntimeError(
            "ComfyUI provider requested but COMFYUI_API_URL is not set. "
            "See the reference client in comfyui.api and point it at a workflow."
        )

    # A production integration would submit a workflow JSON, poll for completion,
    # and download the result. Until that lands we RAISE rather than silently
    # returning a placeholder — otherwise a configured endpoint would look like a
    # successful generation while producing a stub image, and generate_image()
    # could never detect the failure. Raising lets the caller fall back with a
    # visible reason painted on the image.
    raise NotImplementedError(
        "ComfyUI live integration is not implemented yet "
        f"(COMFYUI_API_URL={api_url!r}). Wire up the client in comfyui.api."
    )
