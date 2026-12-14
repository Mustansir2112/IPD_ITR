from graph.nodes._income import derive_gross_salary
from graph.state import ITRState
from tax.forms import candidate_form


def select_itr_form(state: ITRState) -> dict:
    """Provisional salary-track form, finalized against the chosen regime in n11."""
    gross, _ = derive_gross_salary(state)
    form = candidate_form(gross, state.get("capital_gains"))
    return {"itr_form_type": form, "current_phase": "form_selected",
            "audit_trail": [*state["audit_trail"], f"n05_select_form: provisional {form}"]}
