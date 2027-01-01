"""Print parts tab: the 3D-print STLs of the project's product, to examine one at a time."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.api.deps import get_project
from app.models import Project
from app.services import print_parts as pp

router = APIRouter(prefix="/api/projects/{project_id}", tags=["print-parts"])


@router.get("/print-parts")
def list_print_parts(project: Project = Depends(get_project)):
    return {"sets": pp.print_sets(project)}


@router.get("/print-parts/{set_key}/{file:path}")
def print_part_file(set_key: str, file: str, project: Project = Depends(get_project)):
    try:
        path = pp.stl_path(project, set_key, file)
    except pp.PrintPartsError as e:
        raise HTTPException(404, str(e)) from e
    return FileResponse(path, media_type="model/stl", filename=path.name)
