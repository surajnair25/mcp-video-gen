"""CogVideoX provider (BigModel / Zhipu AI) - cogvideox-flash is free, unlimited."""

from __future__ import annotations
import os
import httpx
from . import BaseProvider, VideoResult

API_BASE = "https://open.bigmodel.cn/api/paas/v4"


class CogVideoXProvider(BaseProvider):
    MODELS = {
        "cogvideox-flash": {"name": "CogVideoX Flash", "resolution": "up to 4K", "pricing": "Free, unlimited"},
        "cogvideox-3": {"name": "CogVideoX 3", "resolution": "up to 4K", "pricing": "Paid"},
        "cogvideox-2": {"name": "CogVideoX 2", "resolution": "up to 4K", "pricing": "Paid"},
    }

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._default_model = os.getenv("COGVIDEOX_MODEL", "cogvideox-flash")

    @property
    def name(self) -> str:
        return "cogvideox"

    @property
    def description(self) -> str:
        return "CogVideoX (BigModel / Zhipu AI) - cogvideox-flash is free and unlimited"

    @property
    def free_tier_info(self) -> str:
        return "cogvideox-flash is free, unlimited (no credits needed); cogvideox-3/2 are paid"

    @property
    def models(self) -> dict:
        return self.MODELS

    @property
    def default_model(self) -> str:
        return self._default_model

    async def generate(
        self,
        prompt: str,
        duration: int = 5,
        aspect_ratio: str = "16:9",
        image_url: str | None = None,
        model: str | None = None,
    ) -> VideoResult:
        model = model or self._default_model

        size_map = {
            "16:9": "1920x1080",
            "9:16": "1080x1920",
            "1:1": "1024x1024",
        }
        size = size_map.get(aspect_ratio, "1920x1080")

        body = {
            "model": model,
            "prompt": prompt,
            "quality": "speed",
            "with_audio": True,
            "size": size,
            "fps": 30,
        }
        if image_url:
            body["image_url"] = image_url

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{API_BASE}/videos/generations",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=30.0,
            )
            try:
                data = resp.json()
            except Exception:
                return VideoResult(task_id="", status="failed", error=f"HTTP {resp.status_code}")

            if resp.status_code != 200:
                msg = data.get("error", {}).get("message", "Unknown error") if isinstance(data.get("error"), dict) else data.get("message", "Unknown error")
                return VideoResult(task_id="", status="failed", error=f"CogVideoX API error: {msg}")

            task_id = data.get("id", "")
            if not task_id:
                return VideoResult(task_id="", status="failed", error="No task id returned")
            return VideoResult(task_id=task_id, status="processing")

    async def query(self, task_id: str) -> VideoResult:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{API_BASE}/async-result/{task_id}",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                },
                timeout=30.0,
            )
            try:
                data = resp.json()
            except Exception:
                return VideoResult(task_id=task_id, status="failed", error=f"HTTP {resp.status_code}")

            status = data.get("task_status", "")

            if status == "SUCCESS":
                results = data.get("video_result", [])
                url = results[0].get("url", "") if results else ""
                return VideoResult(task_id=task_id, status="success", video_url=url)
            elif status == "FAIL":
                msg = data.get("error", {}).get("message", "Video generation failed") if isinstance(data.get("error"), dict) else "Video generation failed"
                return VideoResult(task_id=task_id, status="failed", error=msg)
            else:
                return VideoResult(task_id=task_id, status="processing")
