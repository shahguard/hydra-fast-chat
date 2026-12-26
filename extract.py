"""
extract.py — Multimodal Vision Data Extractor (Phase 12)
=========================================================
Extracts glass sizes, dimensional measurements, and structural site data from images
using NVIDIA NIM multimodal vision endpoints with normalized schema validation.

Security: Reads API key from NVIDIA_API_KEY environment variable without exposing secrets.
"""

import os
import sys
import json
import base64
from typing import Dict, Any, Optional, List


def get_nvidia_client():
    """Lazily initialize NVIDIA NIM client."""
    api_key = os.environ.get("NVIDIA_API_KEY", "")
    if not api_key:
        raise ValueError("NVIDIA_API_KEY environment variable is not set. Run: set NVIDIA_API_KEY=nvapi-...")

    from openai import OpenAI
    return OpenAI(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=api_key,
    )


def encode_image_to_base64(image_path: str) -> str:
    """Read an image file and return base64-encoded string."""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")


def parse_normalized_vision_data(raw_text: str, project_name: str = "Default Site") -> Dict[str, Any]:
    """
    Parse model output into normalized schema, clearly distinguishing AI-detected values
    from verified measurements.
    """
    items = []
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]

    for line in lines:
        parts = [p.strip() for p in line.split(",") if p.strip()]
        if len(parts) >= 6:
            site, width, height, glass_type, qty, status = parts[:6]
            try:
                w_mm = float(width.replace("mm", "").replace("px", "").strip())
            except ValueError:
                w_mm = 0.0
            try:
                h_mm = float(height.replace("mm", "").replace("px", "").strip())
            except ValueError:
                h_mm = 0.0
            try:
                q_val = int(qty.strip())
            except ValueError:
                q_val = 1

            items.append({
                "site": site,
                "type": glass_type,
                "width_mm": w_mm,
                "height_mm": h_mm,
                "quantity": q_val,
                "glass": glass_type,
                "profile": "Standard Aluminium",
                "status": status,
                "confidence": 0.85,
                "ai_detected": True,
                "verified": False,
            })

    return {
        "project": project_name,
        "drawing_type": "Site Measurement",
        "items": items,
        "raw_output": raw_text,
        "status": "extracted",
    }


def extract_glass_data_from_site(image_path: str, project_name: str = "Site Project") -> Dict[str, Any]:
    """
    Extract glass size, measurement, and structural data from an image.
    """
    client = get_nvidia_client()
    base64_image = encode_image_to_base64(image_path)

    response = client.chat.completions.create(
        model="moonshotai/kimi-k2.6",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Identify glass sizes, dimensional measurements, "
                            "thickness details, and structural site data from this image. "
                            "Output strictly as a comma-separated row: "
                            "Site Name, Width, Height, Glass Type, Quantity, Status"
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}"
                        },
                    },
                ],
            }
        ],
    )
    raw_content = response.choices[0].message.content or ""
    return parse_normalized_vision_data(raw_content, project_name=project_name)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract.py <image_path>")
        sys.exit(1)
    
    img_path = sys.argv[1]
    if not os.path.exists(img_path):
        print(f"[!] Error: File not found: {img_path}")
        sys.exit(1)

    try:
        result = extract_glass_data_from_site(img_path)
        print(json.dumps(result, indent=2))
    except Exception as err:
        print(f"[!] Extraction failed: {err}")
        sys.exit(1)
