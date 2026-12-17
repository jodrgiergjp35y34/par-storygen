"""Local ComfyUI image provider using a saved frontend workflow graph."""
from __future__ import annotations
import asyncio, json, os
from pathlib import Path
from collections.abc import Awaitable, Callable
from typing import Any
import httpx
from storygen.images.base import ReferencePortrait
from storygen.images.prompts import build_portrait_prompt, build_scene_prompt
DEFAULT_BASE_URL = "http://127.0.0.1:8188"
DEFAULT_MODEL = "ComfyUI workflow"
PORTRAIT_SIZE = (512, 768)
SCENE_SIZE = (768, 512)

class ComfyUIImageProvider:
    """Generate images through a locally running ComfyUI server."""
    supports_reference_images = False
    def __init__(self, *, model: str = DEFAULT_MODEL, api_key: str | None = None,
                 base_url: str | None = None, workflow_path: str | None = None,
                 http_client: httpx.AsyncClient | None = None,
                 on_ref_loss: Callable[[], None] | None = None) -> None:
        del model, api_key
        self._base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._workflow_path = Path(workflow_path or os.environ.get("STORYGEN_COMFYUI_WORKFLOW")
                                   or Path.cwd() / "assets" / "comfyui" / "workflow.json")
        self._http = http_client
        self._on_ref_loss = on_ref_loss
        self._ref_loss_fired = False

    async def _generate(self, prompt: str, negative: str, size: tuple[int, int]) -> bytes:
        if not self._workflow_path.is_file():
            raise RuntimeError(f"ComfyUI workflow not found: {self._workflow_path}. "
                               "Set STORYGEN_COMFYUI_WORKFLOW or copy it to assets/comfyui/workflow.json.")
        try:
            graph = json.loads(self._workflow_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Could not read ComfyUI workflow: {exc}") from exc
        api_graph = _to_api_prompt(graph, prompt, negative, size)
        own_client = self._http is None
        client = self._http or httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=5.0))
        try:
            try:
                response = await client.post(f"{self._base_url}/prompt", json={"prompt": api_graph})
                response.raise_for_status()
            except httpx.ConnectError as exc:
                raise RuntimeError(f"Cannot connect to ComfyUI at {self._base_url}. Start ComfyUI Desktop first.") from exc
            prompt_id = response.json().get("prompt_id")
            if not prompt_id:
                raise RuntimeError(f"ComfyUI rejected the workflow: {response.text}")
            for _ in range(600):
                await asyncio.sleep(1)
                poll = await client.get(f"{self._base_url}/history/{prompt_id}")
                poll.raise_for_status()
                history = poll.json().get(prompt_id, {})
                images = [im for out in history.get("outputs", {}).values() for im in out.get("images", [])]
                if images:
                    item = images[0]
                    result = await client.get(f"{self._base_url}/view",
                        params={"filename": item["filename"], "subfolder": item.get("subfolder", ""),
                                "type": item.get("type", "output")})
                    result.raise_for_status()
                    return bytes(result.content)
                status = history.get("status", {})
                if status.get("completed") or status.get("status_str") == "error":
                    raise RuntimeError(f"ComfyUI generation failed: {status}")
            raise TimeoutError("ComfyUI image generation timed out after 10 minutes")
        finally:
            if own_client:
                await client.aclose()

    async def generate_portrait(self, description: str, *, transparent: bool,
            art_style: str = "children's story book",
            on_partial: Callable[[bytes], Awaitable[None]] | None = None,
            reference_image: bytes | None = None) -> bytes:
        del on_partial, reference_image
        prompt = build_portrait_prompt(description, transparent=transparent, art_style=art_style)
        return await self._generate(prompt, "blurry, photograph, realistic, text, watermark, low quality", PORTRAIT_SIZE)

    async def generate_scene(self, prompt: str, *, reference_portraits: list[ReferencePortrait],
            art_style: str = "children's story book",
            on_partial: Callable[[bytes], Awaitable[None]] | None = None) -> bytes:
        del on_partial
        if reference_portraits and not self._ref_loss_fired:
            self._ref_loss_fired = True
            if self._on_ref_loss:
                self._on_ref_loss()
        return await self._generate(build_scene_prompt(prompt, art_style=art_style),
            "blurry, photograph, realistic, text, watermark, low quality", SCENE_SIZE)

def _to_api_prompt(graph: dict[str, Any], positive: str, negative: str,
                   size: tuple[int, int]) -> dict[str, dict[str, Any]]:
    """Convert a saved ComfyUI frontend graph into /prompt API format."""
    nodes, links = graph.get("nodes"), graph.get("links")
    if not isinstance(nodes, list) or not isinstance(links, list):
        raise RuntimeError("Unsupported ComfyUI workflow: expected nodes and links arrays")
    link_map = {link[0]: [str(link[1]), link[2]] for link in links
                if isinstance(link, list) and len(link) >= 6}
    widget_maps: dict[str, list[str | None]] = {
        "CheckpointLoaderSimple": ["ckpt_name"], "CLIPTextEncode": ["text"],
        "EmptyLatentImage": ["width", "height", "batch_size"],
        "KSampler": ["seed", None, "steps", "cfg", "sampler_name", "scheduler", "denoise"],
        "SaveImage": ["filename_prefix"]}
    result: dict[str, dict[str, Any]] = {}
    clip_index = 0
    for node in nodes:
        node_id, class_type = str(node["id"]), node["type"]
        inputs: dict[str, Any] = {}
        for socket in node.get("inputs", []):
            link_id = socket.get("link")
            if link_id is not None:
                if link_id not in link_map:
                    raise RuntimeError(f"Workflow link {link_id} is missing")
                inputs[socket["name"]] = link_map[link_id]
        values = list(node.get("widgets_values") or [])
        for index, name in enumerate(widget_maps.get(class_type, [])):
            if name is not None and index < len(values) and name not in inputs:
                inputs[name] = values[index]
        if class_type == "CLIPTextEncode":
            inputs["text"] = positive if clip_index == 0 else negative
            clip_index += 1
        elif class_type == "EmptyLatentImage":
            inputs["width"], inputs["height"], inputs["batch_size"] = size[0], size[1], 1
        elif class_type == "KSampler":
            inputs["seed"] = int.from_bytes(os.urandom(8), "big") % (2**63 - 1)
        result[node_id] = {"class_type": class_type, "inputs": inputs}
    if clip_index < 2:
        raise RuntimeError("Workflow must contain two CLIP text encoders (positive and negative)")
    return result
