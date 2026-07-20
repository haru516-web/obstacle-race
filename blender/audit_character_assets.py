"""Audit exported character GLBs against the canonical turnaround contract."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy


PROJECT_ROOT = Path(sys.argv[sys.argv.index("--") + 1]).resolve() if "--" in sys.argv else Path.cwd()
MODEL_DIR = PROJECT_ROOT / "public" / "models"
OUTPUT_FILE = PROJECT_ROOT / "blender" / "output" / "character_audit.json"

CONTRACTS = {
    "komugi": {
        "reference": "references/characters/komugi-turnaround.png",
        "approved_views": {"front", "right", "back"},
        "required": {
            "model", "body", "head", "leftEar", "rightEar", "innerL", "innerR",
            "maskL", "maskR", "eyeL", "eyeR", "browL", "browR", "nose",
            "armL", "armR", "footL", "footR", "tail", "tailPivot",
        },
        "forbidden_meshes": {
            "neckRuff", "chestRuff", "eyeIrisL", "eyeIrisR", "eyePupilL",
            "eyePupilR", "tailCreamTip", "stripeBack0", "stripeBack1", "stripeBack2",
        },
        "triangle_budget": 80000,
    },
    "mochiushi": {
        "reference": "references/characters/mochiushi-turnaround.png",
        "approved_views": {"front", "right", "back"},
        "required": {
            "model", "body", "head", "belly", "earL", "earR", "hornL", "hornR",
            "cheekL", "cheekR", "eyeL", "eyeR", "armL", "armR", "footL",
            "footR", "tail",
        },
        "forbidden_meshes": {
            "eyeIrisL", "eyeIrisR", "eyePupilL", "eyePupilR", "headBlend",
            "rearHoofL", "rearHoofR", "tailTuft",
        },
        "triangle_budget": 80000,
    },
    "mofujii": {
        "reference": "references/characters/mofujii-front-reference.png",
        "approved_views": {"front"},
        "required": {
            "model", "body", "head", "beard", "hornL", "hornR", "earL", "earR",
            "eyeL", "eyeR", "browL", "browR", "armL", "armR", "footL",
            "footR", "cane",
        },
        "forbidden_meshes": {"eyeIrisL", "eyeIrisR", "eyePupilL", "eyePupilR"},
        "triangle_budget": 80000,
    },
}


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def audit(name: str, contract: dict) -> dict:
    clear_scene()
    path = MODEL_DIR / f"{name}.glb"
    bpy.ops.import_scene.gltf(filepath=str(path))
    objects = list(bpy.context.scene.objects)
    names = {obj.name for obj in objects}
    meshes = [obj for obj in objects if obj.type == "MESH"]
    mesh_names = {obj.name for obj in meshes}
    triangles = sum(sum(max(0, len(poly.vertices) - 2) for poly in obj.data.polygons) for obj in meshes)
    materials = {slot.material.name for obj in meshes for slot in obj.material_slots if slot.material}
    root = next((obj for obj in objects if obj.name == "model"), None)
    approved = set(filter(None, str(root.get("approved_views", "")).split(","))) if root else set()
    reference = str(root.get("reference", "")) if root else ""
    missing = sorted(contract["required"] - names)
    forbidden = sorted(contract["forbidden_meshes"] & mesh_names)
    checks = {
        "file_exists": path.exists(),
        "required_nodes": not missing,
        "forbidden_visible_meshes": not forbidden,
        "reference_path": reference == contract["reference"],
        "approved_views": approved == contract["approved_views"],
        "triangle_budget": triangles <= contract["triangle_budget"],
    }
    return {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "missing_nodes": missing,
        "forbidden_meshes": forbidden,
        "design_version": str(root.get("design_version", "")) if root else "",
        "reference": reference,
        "approved_views": sorted(approved),
        "meshes": len(meshes),
        "materials": len(materials),
        "triangles": triangles,
        "bytes": path.stat().st_size,
    }


results = {name: audit(name, contract) for name, contract in CONTRACTS.items()}
payload = {
    "status": "PASS" if all(item["status"] == "PASS" for item in results.values()) else "FAIL",
    "characters": results,
}
OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False, indent=2))
if payload["status"] != "PASS":
    raise SystemExit(1)
