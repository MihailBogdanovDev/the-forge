"""OCP core shared by the in-process converter and the subprocess worker (imports OCP lazily-heavy)."""
from __future__ import annotations

import math
from pathlib import Path

from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.Message import Message_ProgressRange
from OCP.RWGltf import RWGltf_CafWriter
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.BRep import BRep_Builder
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.collections import (
    IndexedDataMap_TCollection_AsciiString_TCollection_AsciiString,
    Sequence_TDF_Label,
)
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

LINEAR_DEFLECTION_MM = 0.05
ANGULAR_DEFLECTION_RAD = 0.3
MAX_COARSEN = 2
COARSEN_FACTOR = 4.0


def new_doc() -> TDocStd_Document:
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    app = XCAFApp_Application.GetApplication_s()
    app.NewDocument(TCollection_ExtendedString("MDTV-XCAF"), doc)
    app.InitDocument(doc)
    return doc


def read_step_doc(src: Path) -> TDocStd_Document:
    doc = new_doc()
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    reader.SetColorMode(True)
    reader.SetLayerMode(True)
    if not reader.ReadFile(str(src)):
        raise RuntimeError(f"cannot read STEP file {src}")
    if not reader.Transfer(doc):
        raise RuntimeError(f"cannot transfer STEP file {src}")
    return doc


def _axis_rot(axis: tuple[float, float, float], deg: float) -> gp_Trsf:
    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*axis)), math.radians(deg))
    return t


def base_transform(rotate_deg) -> gp_Trsf:
    """rotate_deg (X, then Y, then Z) in the CAD frame, then CAD (x,y,z) -> scene (x, z, -y)."""
    rx, ry, rz = (list(rotate_deg) + [0, 0, 0])[:3]
    rot = _axis_rot((0, 0, 1), rz).Multiplied(_axis_rot((0, 1, 0), ry)).Multiplied(_axis_rot((1, 0, 0), rx))
    return _axis_rot((1, 0, 0), -90).Multiplied(rot)


def _free_labels(shape_tool) -> list[TDF_Label]:
    seq = Sequence_TDF_Label()
    shape_tool.GetFreeShapes(seq)
    return [seq.Value(i) for i in range(1, seq.Length() + 1)]


def _count_triangles(shape) -> int:
    n = 0
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        tri = BRep_Tool.Triangulation_s(TopoDS.Face(exp.Current()), TopLoc_Location())
        if tri is not None:
            n += tri.NbTriangles()
        exp.Next()
    return n


def convert_doc(doc: TDocStd_Document, dst: Path, rotate_deg, budget: int) -> dict:
    """Mesh, transform, recentre and write the XCAF doc to a binary GLB at dst (units: mm)."""
    shape_tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    labels = _free_labels(shape_tool)
    if not labels:
        raise RuntimeError("no shapes found in document")

    # Bounding box of the content after rotation + axis map, to get the recentring translation.
    t0 = base_transform(rotate_deg)
    builder = BRep_Builder()
    comp = TopoDS_Compound()
    builder.MakeCompound(comp)
    for lab in labels:
        builder.Add(comp, shape_tool.GetShape_s(lab).Moved(TopLoc_Location(t0)))
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(comp, box, False, False)
    if box.IsVoid():
        raise RuntimeError("document has no geometry")
    lo, hi = box.CornerMin(), box.CornerMax()
    x0, y0, z0, x1, y1, z1 = lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()
    centre = gp_Vec((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    tr = gp_Trsf()
    tr.SetTranslation(centre.Reversed())
    total = tr.Multiplied(t0)

    # Put everything under one assembly whose location is the transform (colours stay on the part labels).
    root = shape_tool.NewShape()
    for lab in labels:
        shape_tool.AddComponent(root, lab, TopLoc_Location(total))
    shape_tool.UpdateAssemblies()
    root_shape = shape_tool.GetShape_s(root)

    warnings: list[str] = []
    lin = LINEAR_DEFLECTION_MM
    for lab in labels:
        BRepMesh_IncrementalMesh(shape_tool.GetShape_s(lab), lin, False, ANGULAR_DEFLECTION_RAD, True)
    tris = _count_triangles(root_shape)
    for _ in range(MAX_COARSEN):
        if tris <= budget:
            break
        lin *= COARSEN_FACTOR
        for lab in labels:
            s = shape_tool.GetShape_s(lab)
            BRepTools.Clean_s(s)
            BRepMesh_IncrementalMesh(s, lin, False, ANGULAR_DEFLECTION_RAD, True)
        tris = _count_triangles(root_shape)
        warnings.append(f"mesh coarsened: deflection {lin:g} mm")
    if tris > budget:
        warnings.append(f"{tris} triangles exceeds budget {budget}")

    # Units: the doc length unit is mm (STEP reader / build123d); the writer converts to metres unless told otherwise.
    writer = RWGltf_CafWriter(TCollection_AsciiString(str(dst)), True)
    conv = writer.CoordinateSystemConverter()
    conv.SetOutputLengthUnit(0.001)
    writer.SetCoordinateSystemConverter(conv)
    writer.SetParallel(False)
    index_map = IndexedDataMap_TCollection_AsciiString_TCollection_AsciiString()
    if not writer.Perform(doc, index_map, Message_ProgressRange()):
        raise RuntimeError("glTF writer failed")

    return {"bbox_mm": [x1 - x0, y1 - y0, z1 - z0], "triangles": tris, "warnings": warnings}
