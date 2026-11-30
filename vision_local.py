"""Local-only image analysis through Ollama. No mouse or keyboard actions."""
from __future__ import annotations

import base64
import io
from pathlib import Path

VISION_MODEL = "qwen3-vl:2b"
MAX_IMAGE_BYTES = 12_000_000
MAX_IMAGE_EDGE = 768
VISION_CONTEXT = 8192


def encode_image(path: Path) -> str:
    """Resize screenshot into a bounded JPEG and encode in memory for Ollama."""
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise RuntimeError("Instala Pillow no PowerShell: py -3 -m pip install pillow") from exc

    file = Path(path)
    if not file.is_file() or file.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError("Imagem inexistente ou demasiado grande (limite de 12 MB).")
    with Image.open(file) as original:
        if original.width * original.height > 35_000_000:
            raise ValueError("Resolução de imagem demasiado elevada.")
        picture = ImageOps.exif_transpose(original)
        picture.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE))
        out = io.BytesIO()
        picture.convert("RGB").save(out, format="JPEG", quality=78, optimize=True)
    return base64.b64encode(out.getvalue()).decode("ascii")


def vision_payload(model: str, question: str, image_base64: str) -> dict:
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": "Responde em português de Portugal. Descreve apenas o que consegues realmente observar na imagem. Não inventes pormenores ilegíveis nem afirmes ter executado ações. Se houver dúvidas, diz o que não é visível. Não reproduzas dados privados desnecessários."},
            {"role": "user", "content": question, "images": [image_base64]},
        ],
        "stream": False,
        "think": False,
        "options": {"num_ctx": VISION_CONTEXT, "num_predict": 768},
    }


def vision_diagnostics(response: dict) -> str:
    """Model/runtime counters, excluding the image and any private thinking text."""
    pieces = []
    for key, label in (("prompt_eval_count", "tokens de entrada"), ("eval_count", "tokens gerados"), ("done_reason", "motivo de paragem")):
        if key in response:
            pieces.append(f"{label}: {response[key]}")
    return ", ".join(pieces) or "sem métricas devolvidas pelo Ollama"
