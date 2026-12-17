import ast
from decimal import Decimal
from pathlib import Path

import pytest

from app.config import settings
from app.tools import maps
from app.tools.cost import CostItem, estimate_trip_cost
from app.tools.registry import TOOLS, call_tool, export_gemini_declarations


def test_estimate_trip_cost_breakdown_contingency_and_variance() -> None:
    items = [
        CostItem(category="flight", unit_cost=Decimal("5000.00"), per_traveller=True, quantity=1),
        CostItem(category="hotel", unit_cost=Decimal("4000.00"), per_traveller=False, quantity=2),
    ]
    est = estimate_trip_cost(items=items, travellers=2, budget_total=Decimal("25000.00"))
    assert est.breakdown["flight"] == Decimal("10000.00")
    assert est.breakdown["hotel"] == Decimal("8000.00")
    assert est.subtotal == Decimal("18000.00")
    assert est.contingency == Decimal("1800.00")
    assert est.total == Decimal("19800.00")
    assert est.budget_variance == Decimal("5200.00")


def test_registry_exports_valid_gemini_declarations(monkeypatch: pytest.MonkeyPatch) -> None:
    maps._CACHE.clear()
    monkeypatch.setattr(settings, "google_maps_api_key", "")
    decls = export_gemini_declarations()
    assert len(decls) == len(TOOLS)
    for decl in decls:
        assert decl["name"] in TOOLS
        assert isinstance(decl["description"], str) and decl["description"]
        params = decl["parameters"]
        assert params["type"] == "object"
        assert "$defs" not in str(params)
        assert "$ref" not in str(params)

    res = call_tool("nearby_amenities", {"lat": 15.49, "lng": 73.82})
    assert res["source"] == "fixture"
    maps._CACHE.clear()


def test_no_tool_imports_llm_sdk() -> None:
    tools_dir = Path(__file__).resolve().parents[1] / "app" / "tools"
    for py_file in tools_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("google")
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("google")
