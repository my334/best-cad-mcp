from types import SimpleNamespace

import pytest

from src.cad_controller import bound_drawing, require_document
from src.cad_tools import dimension_tools, polyline_tools
from src.cad_understanding import plan


def test_bulge_and_projected_dimension_bind_to_native_tools():
    steps = [
        dict(step_id="outline", op="draw_polyline", args=dict(points=[0, 0, 3, 0, 3, 1], closed=True),
             save_as="$poly"),
        dict(step_id="arc", op="polyline_set_bulge", args=dict(handle="$poly", index=1, bulge=1),
             depends_on=["outline"]),
        dict(step_id="width", op="add_rotated_dimension",
             args=dict(x1=0, y1=0, x2=3, y2=1, text_x=0, text_y=-2, rotation=0)),
    ]
    result = plan.dry_run_cad_plan({"steps": steps})
    assert result["ok"]
    assert result["data"]["steps"][-1]["expected_entity_type"] == "AcDbRotatedDimension"
    dispatch = plan._tool_dispatch()
    assert dispatch["polyline_set_bulge"] is polyline_tools.polyline_set_bulge
    assert dispatch["add_rotated_dimension"] is dimension_tools.add_rotated_dimension
    for step in steps[1:]:
        invalid = {**step, "args": {**step["args"], "unused": 5}}
        assert not plan.validate_cad_plan({"steps": [steps[0], invalid]})["ok"]


def test_bound_drawing_stops_writes_and_undo_after_a_document_switch(tmp_path):
    owned = SimpleNamespace(FullName=str(tmp_path / "candidate.dwg"))
    other = SimpleNamespace(FullName=str(tmp_path / "customer.dwg"))
    app = SimpleNamespace(ActiveDocument=owned, Documents=SimpleNamespace(Count=2))
    ctrl = SimpleNamespace(acad=app, doc=None, _ensure_connected=lambda: None)

    @require_document
    def target(controller):
        return controller.doc

    with bound_drawing(owned):
        assert target(ctrl) is owned
        app.ActiveDocument = other
        with pytest.raises(RuntimeError, match="drawing changed"):
            target(ctrl)
    assert target(ctrl) is other
