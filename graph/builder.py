from functools import lru_cache

from langgraph.graph import END, StateGraph

from graph.audit import audited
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
from graph.nodes.review_extraction import review_extraction
from graph.nodes.review_claims import review_claims
from graph.nodes.review_donation import review_donation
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
    """Select the final computation after the deduction profile and TDS checks."""
    taxpayer_type = state.get("taxpayer_type") or "salaried"
    if taxpayer_type in ("business", "professional", "mixed"):
        return "nb04_compute_business"
    return "n09_compute_taxes"


@lru_cache(maxsize=1)
def get_graph():
    # pyrefly rejects every TypedDict against StateGraph's StateT bound,
    # including a minimal three-field one, so this is a checker limitation
    # rather than a problem with ITRState -- a TypedDict is LangGraph's own
    # documented state type and the graph compiles and runs correctly.
    # pyrefly: ignore [bad-specialization]
    b = StateGraph(ITRState)

    def add(name, operation):
        b.add_node(name, audited(name, operation))

    # -- Nodes ---------------------------------------------------------------
    add("n01_ingest", ingest_documents)
    add("n02_classify", classify_documents)
    add("n03_parse", parse_documents)
    add("review_extraction", review_extraction)
    add("n04_verify", verify_identity)
    add("nb01_classify_business", classify_business)
    add("n05_select_form", select_itr_form)
    add("n06_discover_deductions", discover_deductions)
    add("nb02_parse_financials", parse_financials)
    add("nb03_check_presumptive", check_presumptive)
    add("nb04_compute_business", compute_business_tax)
    add("nb05_business_discovery", business_discovery)
    add("n07_build_profile", build_deduction_profile)
    add("n08_reconcile_tds", reconcile_tds)
    add("review_claims", review_claims)
    add("review_donation", review_donation)
    add("n09_compute_taxes", compute_taxes)
    add("n10_optimize", optimize_taxes)
    add("n11_human_decision", human_decision)
    add("n12_generate_json", generate_json)
    add("n13_validate", validate_output)
    add("n14_generate_outputs", generate_outputs)

    # -- Entry and common ingestion -------------------------------------------
    b.set_entry_point("n01_ingest")
    b.add_conditional_edges("n01_ingest", lambda state: END if state.get("current_phase") == "validation_blocked"
                            else "n02_classify", [END, "n02_classify"])
    b.add_edge("n02_classify", "n03_parse")
    b.add_conditional_edges("n03_parse", lambda state: END if state.get("current_phase") == "validation_blocked"
                            else "review_extraction", [END, "review_extraction"])
    b.add_edge("review_extraction", "n04_verify")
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
    b.add_edge("nb03_check_presumptive", "nb05_business_discovery")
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
    b.add_edge("n07_build_profile", "review_claims")
    b.add_edge("review_claims", "n08_reconcile_tds")
    b.add_edge("n08_reconcile_tds", "review_donation")
    b.add_conditional_edges(
        "review_donation",
        _route_after_reconcile,
        {
            "n09_compute_taxes": "n09_compute_taxes",
            "nb04_compute_business": "nb04_compute_business",
        },
    )
    b.add_edge("nb04_compute_business", "n10_optimize")
    b.add_edge("n09_compute_taxes", "n10_optimize")

    # -- Common completion ----------------------------------------------------
    b.add_edge("n10_optimize", "n11_human_decision")
    b.add_edge("n11_human_decision", "n12_generate_json")
    b.add_edge("n12_generate_json", "n13_validate")
    b.add_edge("n13_validate", "n14_generate_outputs")
    b.add_edge("n14_generate_outputs", END)

    return b.compile(checkpointer=get_checkpointer())
