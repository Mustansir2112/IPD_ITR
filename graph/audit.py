"""Project each committed stage into a reconnectable, non-financial audit log."""
from functools import wraps


def audited(stage, operation):
    @wraps(operation)
    def run(state):
        update = operation(state)
        if "audit_trail" not in update:
            return update
        action = stage.split("_", 1)[-1].replace("_", " ")
        detail = {
            "nb01_classify_business": update.get("taxpayer_type"),
            "n05_select_form": update.get("itr_form_type"),
            "n11_human_decision": update.get("user_chosen_regime"),
            "n14_generate_outputs": update.get("current_phase"),
        }.get(stage)
        if stage == "nb03_check_presumptive":
            detail = update.get("presumptive_scheme") if update.get("presumptive_opt_in") else "actual profit"
        if stage == "review_extraction":
            action = "reviewed extracted fields"
        if stage == "review_donation":
            action = "reviewed Section 80G donation"
        message = f"{action} · {detail}" if detail else action
        update["audit_trail"] = [*(state.get("audit_trail") or []), message]
        return update
    return run
