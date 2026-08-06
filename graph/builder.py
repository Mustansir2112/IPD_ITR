from langgraph.graph import END, StateGraph

from graph.nodes.business.nb01_classify_business import classify_business
from graph.nodes.business.nb02_parse_financials import parse_financials
from graph.nodes.business.nb03_check_presumptive import check_presumptive
from graph.nodes.business.nb04_compute_business_tax import compute_business_tax
from graph.nodes.business.nb05_business_discovery import business_discovery
from graph.nodes.n01_ingest import ingest_documents
from graph.nodes.n02_classify import classify_documents
from graph.nodes.n03_parse import parse_documents
from graph.nodes.n04_verify import verify_identity
from graph.nodes.n05_select_form import select_itr_form
from graph.nodes.n06_discover_deductions import discover_deductions
from graph.nodes.n07_build_deduction_profile import build_deduction_profile
from graph.nodes.n08_reconcile_tds import reconcile_tds
from graph.nodes.n09_compute_taxes import compute_taxes
from graph.nodes.n10_optimize import optimize_taxes
from graph.nodes.n11_human_decision import human_decision
from graph.nodes.n12_generate_json import generate_json
from graph.nodes.n13_validate import validate_output
from graph.nodes.n14_generate_outputs import generate_outputs
from graph.state import ITRState
from storage.checkpointer import get_checkpointer


def _route_by_taxpayer(state: ITRState) -> str:
    """Anyone with business income takes the business track.

    "mixed" belongs here, not on the salaried track. The architecture document
    routes "salaried" or "mixed" to n05_select_form, but a mixed taxpayer sent
    that way never reaches nb02/nb03/nb04, so their gross receipts and net
    profit are never parsed and n09 taxes the salary alone -- silently dropping
    the entire business income from the return. nb04 already adds salary on top
    of business income, so the business track handles a mixed taxpayer
    correctly while the salaried track cannot.
    """
    taxpayer_type = state.get("taxpayer_type") or "salaried"
    if taxpayer_type in ("business", "professional", "mixed"):
        return "nb02_parse_financials"
    return "n05_select_form"


def _route_discovery(state: ITRState) -> str:
    if state.get("deduction_discovery_complete"):
        return "n07_build_profile"
    return "n06_discover_deductions"


def _route_business_discovery(state: ITRState) -> str:
    if state.get("deduction_discovery_complete"):
        return "n07_build_profile"
    return "nb05_business_discovery"


def _route_after_reconcile(state: ITRState) -> str:
    """Every track passes through n08 -- it only compares TDS figures and writes
    validation flags, never a tax computation, so it is harmless where there is
    no Form 16 and genuinely useful for a mixed taxpayer who has one.

    n09 is the salary-only computation, so only the salaried track may run it.
    The business and mixed tracks already have their liability from nb04, and
    n09 would overwrite that with a figure excluding all business income.
    """
    taxpayer_type = state.get("taxpayer_type") or "salaried"
    if taxpayer_type in ("business", "professional", "mixed"):
        return "n10_optimize"
    return "n09_compute_taxes"


def _route_validate(state: ITRState) -> str:
    """n13 interrupts inside the node when it needs the user to confirm
    low-confidence fields. Routing back into n13 lets it re-run with
    user_confirmed_low_confidence set, which is what stops the loop."""
    has_low_confidence = bool(state.get("low_confidence_fields"))
    already_confirmed = state.get("user_confirmed_low_confidence", False)
    if has_low_confidence and not already_confirmed:
        return "n13_validate"
    return "n14_generate_outputs"


def build_graph():
    # pyrefly rejects every TypedDict against StateGraph's StateT bound,
    # including a minimal three-field one, so this is a checker limitation
    # rather than a problem with ITRState -- a TypedDict is LangGraph's own
    # documented state type and the graph compiles and runs correctly.
    # pyrefly: ignore [bad-specialization]
    b = StateGraph(ITRState)

    # -- Nodes ---------------------------------------------------------------
    b.add_node("n01_ingest", ingest_documents)
    b.add_node("n02_classify", classify_documents)
    b.add_node("n03_parse", parse_documents)
    b.add_node("n04_verify", verify_identity)
    b.add_node("nb01_classify_business", classify_business)
    b.add_node("n05_select_form", select_itr_form)
    b.add_node("n06_discover_deductions", discover_deductions)
    b.add_node("nb02_parse_financials", parse_financials)
    b.add_node("nb03_check_presumptive", check_presumptive)
    b.add_node("nb04_compute_business", compute_business_tax)
    b.add_node("nb05_business_discovery", business_discovery)
    b.add_node("n07_build_profile", build_deduction_profile)
    b.add_node("n08_reconcile_tds", reconcile_tds)
    b.add_node("n09_compute_taxes", compute_taxes)
    b.add_node("n10_optimize", optimize_taxes)
    b.add_node("n11_human_decision", human_decision)
    b.add_node("n12_generate_json", generate_json)
    b.add_node("n13_validate", validate_output)
    b.add_node("n14_generate_outputs", generate_outputs)

    # -- Entry and common ingestion -------------------------------------------
    b.set_entry_point("n01_ingest")
    b.add_edge("n01_ingest", "n02_classify")
    b.add_edge("n02_classify", "n03_parse")
    b.add_edge("n03_parse", "n04_verify")
    b.add_edge("n04_verify", "nb01_classify_business")

    # -- Track router ---------------------------------------------------------
    b.add_conditional_edges(
        "nb01_classify_business",
        _route_by_taxpayer,
        {
            "n05_select_form": "n05_select_form",
            "nb02_parse_financials": "nb02_parse_financials",
        },
    )

    # -- Salaried track -------------------------------------------------------
    b.add_edge("n05_select_form", "n06_discover_deductions")
    b.add_conditional_edges(
        "n06_discover_deductions",
        _route_discovery,
        {
            "n06_discover_deductions": "n06_discover_deductions",
            "n07_build_profile": "n07_build_profile",
        },
    )

    # -- Business track -- nb04 has an explicit incoming edge, not floating ----
    b.add_edge("nb02_parse_financials", "nb03_check_presumptive")
    b.add_edge("nb03_check_presumptive", "nb04_compute_business")
    b.add_edge("nb04_compute_business", "nb05_business_discovery")
    b.add_conditional_edges(
        "nb05_business_discovery",
        _route_business_discovery,
        {
            "nb05_business_discovery": "nb05_business_discovery",
            "n07_build_profile": "n07_build_profile",
        },
    )

    # -- Both tracks merge at n07 and share TDS reconciliation, then split so
    #    only the salaried track runs the salary-only tax computation ---------
    b.add_edge("n07_build_profile", "n08_reconcile_tds")
    b.add_conditional_edges(
        "n08_reconcile_tds",
        _route_after_reconcile,
        {
            "n09_compute_taxes": "n09_compute_taxes",
            "n10_optimize": "n10_optimize",
        },
    )
    b.add_edge("n09_compute_taxes", "n10_optimize")

    # -- Common completion ----------------------------------------------------
    b.add_edge("n10_optimize", "n11_human_decision")
    b.add_edge("n11_human_decision", "n12_generate_json")
    b.add_edge("n12_generate_json", "n13_validate")
    b.add_conditional_edges(
        "n13_validate",
        _route_validate,
        {
            "n13_validate": "n13_validate",
            "n14_generate_outputs": "n14_generate_outputs",
        },
    )
    b.add_edge("n14_generate_outputs", END)

    return b.compile(checkpointer=get_checkpointer())


# Compiled once at module load and imported by api/routes.py.
graph = build_graph()
