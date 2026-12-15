"""Exercise the HTTP contract, real checkpoint interrupts, and downloadable drafts."""
import asyncio
from collections.abc import AsyncGenerator
import json

import httpx
import pymupdf
import pytest

from api import routes
from config import settings
from demo.fixtures import SAMPLES


@pytest.fixture
def demo(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "APP_MODE", "demo")
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(settings, "OUTPUT_DIR", tmp_path / "outputs")
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=routes.app), base_url="http://test")


async def start(client, names, tax_period="FY2024-25"):
    files = [("files", (name, (SAMPLES / name).read_bytes(), "application/pdf")) for name in names]
    response = await client.post("/sessions/start", data={"tax_period": tax_period}, files=files)
    assert response.status_code == 200, response.text
    return response.json()["session_id"]


async def settle(sid):
    task = routes._running_tasks.get(sid)
    if task:
        await asyncio.wait_for(asyncio.shield(task), 10)


async def event(sid):
    # The stream stays open at an interrupt. Read only its first message.
    stream = (await routes.stream_events(sid)).body_iterator
    assert isinstance(stream, AsyncGenerator)
    try:
        message = await anext(stream)
        assert isinstance(message, str)
        return json.loads(message.removeprefix("data: "))
    finally:
        await stream.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(("tax_period", "year"), [
    ("FY2024-25", "2024"), ("FY2025-26", "2025"), ("TY2026-27", "2026"),
])
async def test_business_example_matches_selected_period(demo, tax_period, year):
    names = [f"business_profit_loss_{year}.pdf", f"business_bank_statement_{year}.pdf"]
    async with demo as client:
        sid = await start(client, names, tax_period)
        await settle(sid)
        current = await event(sid)
        assert current["policy"]["tax_period"] == tax_period
        assert current["status"] == "waiting_for_input", current
        assert current["interrupt_data"]["type"] == "presumptive_opt_in"


@pytest.mark.asyncio
@pytest.mark.parametrize("names,opt_in,correct,regime,expected", [
    (["salaried_form16.pdf", "salaried_form26as.pdf"], None, None, "new", 130000),
    (["salaried_form16.pdf", "mismatch_form26as.pdf"], None, None, "new", 130000),
    (["salaried_form16.pdf", "dated_equity_gains.pdf"], None, None, "new", 150800),
    # Old taxable = 15L - 50k - 2400 - 150k - 10k. Tax = (112500 + 30% x 287600) x 1.04.
    (["salaried_form16.pdf"], None, None, "old", 206731.2),
    (["correction_form16.pdf", "salaried_form26as.pdf"], None, 1000000, "new", 44200),
    (["business_profit_loss.pdf", "business_bank_statement.pdf"], True, None, "new", 0),
    (["professional_profit_loss.pdf"], True, None, "new", 301600),
    (["professional_profit_loss.pdf", "salaried_form16.pdf"], True, None, "new", 746200),
    # Old taxable = 18L - 10k. Tax = (112500 + 30% x 790000) x 1.04.
    (["business_profit_loss.pdf"], False, None, "old", 363480),
])
async def test_demo_outputs(demo, names, opt_in, correct, regime, expected):
    async with demo as client:
        sid = await start(client, names)
        pending_types = []
        for _ in range(6):
            await settle(sid)
            current = await event(sid)
            if current["status"] != "waiting_for_input":
                break
            question = current["interrupt_data"]["type"]
            pending_types.append(question)
            assert await event(sid) == current
            answer = {"deduction_discovery": "10000", "regime_selection": {"chosen_regime": regime},
                      "confidence_confirmation": {"form16b.gross_salary": correct},
                      "presumptive_opt_in": {"opt_in": opt_in}}[question]
            url = f"/sessions/{sid}/resume"
            body = {"interrupt_id": current["interrupt_id"], "user_input": answer}
            assert (await client.post(url, json={"user_input": answer})).status_code == 422
            assert (await client.post(url, json={**body, "interrupt_id": "stale"})).status_code == 409
            if question == "confidence_confirmation":
                blank = await client.post(url, json={**body, "user_input": {}})
                assert blank.status_code == 422
            replies = await asyncio.gather(client.post(url, json=body), client.post(url, json=body))
            assert sorted(r.status_code for r in replies) == [200, 409], [r.text for r in replies]
        short_credit = "mismatch_form26as.pdf" in names
        assert current["status"] == ("blocked" if short_credit else "complete"), current
        assert pending_types == (["confidence_confirmation"] if correct else []) + (
            ["presumptive_opt_in"] if opt_in is not None else []) + ["deduction_discovery", "regime_selection"]
        result = (await client.get(f"/sessions/{sid}/results")).json()
        if "professional_profit_loss.pdf" in names:
            assert result["taxpayer_type"] == ("mixed" if len(names) > 1 else "professional")
        selected = result["final_tax_breakdown"]
        if short_credit:
            assert selected["salary_tds"] == 100000
            assert selected["net_payable_or_refund"] == 30000
            assert any(flag["field"] == "tds_credit" for flag in result["validation_flags"])
        if "dated_equity_gains.pdf" in names:
            assert selected["capital_gains_tax"] == 20000
            assert result["itr_form_type"] == "ITR-2"
        assert selected == result[regime + "_regime"]
        assert selected["total_tax_liability"] == pytest.approx(expected)
        assert result["old_regime"]["chapter_via"]["education_loan_interest"] == 10000
        if short_credit:
            assert not result["final_outputs_ready"]
            assert result["itr_json_payload"] is None
            for artifact in ("pdf", "json"):
                assert (await client.get(f"/sessions/{sid}/download/{artifact}")).status_code == 409
            return
        payload = (await client.get(f"/sessions/{sid}/download/json")).json()
        assert payload == result["itr_json_payload"]
        assert payload["TaxComputation"]["TotalTaxLiability"] == pytest.approx(expected)
        assert payload["IncomeDetails"]["StandardDeductionSection16ia"] == selected["standard_deduction"]
        pdf = await client.get(f"/sessions/{sid}/download/pdf")
        assert pdf.status_code == 200
        from graph.nodes.n14_generate_outputs import _rupees
        with pymupdf.open(stream=pdf.content, filetype="pdf") as report:
            assert "Draft Tax Computation" in report[0].get_text()
            assert _rupees(expected) in report[0].get_text()


@pytest.mark.asyncio
async def test_unknown_and_invalid_batch(demo):
    async with demo as client:
        assert (await client.get("/sessions/unknown/events")).status_code == 404
        files = [("files", ("one.pdf", (SAMPLES / "salaried_form16.pdf").read_bytes())),
                 ("files", ("two.pdf", b"invalid"))]
        assert (await client.post("/sessions/start", files=files)).status_code == 400
        assert list(settings.UPLOAD_DIR.iterdir()) == []


@pytest.mark.asyncio
async def test_failure_closes_events_and_denies_download(demo, monkeypatch):
    async def fail(*args, **kwargs):
        raise RuntimeError("private failure details")

    monkeypatch.setattr(routes.get_graph(), "ainvoke", fail)
    async with demo as client:
        sid = await start(client, ["salaried_form16.pdf"])
        await settle(sid)
        response = await client.get(f"/sessions/{sid}/events")
        assert json.loads(response.text.removeprefix("data: "))["status"] == "error"
        assert "private failure details" not in response.text
        assert (await client.get(f"/sessions/{sid}/download/pdf")).status_code == 409

@pytest.mark.asyncio
async def test_conflicting_business_identity_blocks_both_artifacts(demo):
    async with demo as client:
        sid = await start(client, ["salaried_form16.pdf", "business_profit_loss.pdf"])
        for _ in range(5):
            await settle(sid)
            current = await event(sid)
            if current["status"] == "blocked":
                break
            answer = {"deduction_discovery": "0", "regime_selection": {"chosen_regime": "new"},
                      "presumptive_opt_in": {"opt_in": False}}[current["interrupt_data"]["type"]]
            reply = await client.post(f"/sessions/{sid}/resume", json={
                "interrupt_id": current["interrupt_id"], "user_input": answer})
            assert reply.status_code == 200, reply.text
        result = (await client.get(f"/sessions/{sid}/results")).json()
        assert result["status"] == "blocked"
        assert not result["final_outputs_ready"]
        assert result["itr_json_payload"] is None
        assert any(f["field"] == "user_pan" and f["severity"] == "error" for f in result["validation_flags"])
        for artifact in ("pdf", "json"):
            assert (await client.get(f"/sessions/{sid}/download/{artifact}")).status_code == 409


@pytest.mark.asyncio
async def test_extraction_provider_outage_terminates_session(demo, monkeypatch):
    from demo import fixtures

    def unavailable(text, template):
        raise TimeoutError("private provider context")

    monkeypatch.setattr(fixtures, "extracted_fields", unavailable)
    async with demo as client:
        sid = await start(client, ["salaried_form16.pdf"])
        await settle(sid)
        packet = await event(sid)
        assert packet["status"] == "error"
        assert "private provider context" not in json.dumps(packet)
        assert (await client.get(f"/sessions/{sid}/download/json")).status_code == 409


@pytest.mark.asyncio
async def test_wrong_session_interrupt_leaves_other_session_pending(demo):
    async with demo as client:
        first = await start(client, ["salaried_form16.pdf"])
        second = await start(client, ["salaried_form16.pdf"])
        await asyncio.gather(settle(first), settle(second))
        left, right = await asyncio.gather(event(first), event(second))
        reply = await client.post(f"/sessions/{second}/resume", json={
            "interrupt_id": left["interrupt_id"], "user_input": "0"})
        assert reply.status_code == 409
        assert await event(second) == right


@pytest.mark.asyncio
@pytest.mark.parametrize("regime,exclude,expected", [
    ("old", False, 5000), ("new", False, 0), ("old", True, 0),
])
async def test_reopen_blocked_donation(demo, regime, exclude, expected):
    from graph.nodes.n14_generate_outputs import _rupees

    async with demo as client:
        sid = await start(client, ["salaried_form16.pdf", "salaried_form26as.pdf"])
        await settle(sid)
        root = f"/sessions/{sid}"
        assert (await client.post(root + "/review-donation")).status_code == 409
        # Reproduce a checkpoint written by the previous validation rule.
        await routes.get_graph().aupdate_state(routes._config(sid), {
            "current_phase": "validation_blocked",
            "deduction_profile": {"donations_80g": 90000, "total_80c": 150000},
            "user_chosen_regime": "old", "final_tax_breakdown": {"total_tax_liability": 1},
            "validation_flags": [{"field": "80G", "severity": "error", "issue": "Manual review"}],
        }, as_node="n14_generate_outputs")
        assert (await client.get(root + "/results")).json()["can_review_donation"]
        requests = await asyncio.gather(client.post(root + "/review-donation"),
                                        client.post(root + "/review-donation"))
        assert sorted(r.status_code for r in requests) == [200, 409]
        await settle(sid)
        pending = await event(sid)
        assert pending["interrupt_data"]["reported_amount"] == 90000
        assert pending["interrupt_data"]["type"] == "donation_review"
        cleared = (await client.get(root + "/results")).json()
        assert cleared["user_chosen_regime"] is None and cleared["final_tax_breakdown"] is None
        assert (await client.get(root + "/download/json")).status_code == 409
        answer = {"action": "claim", "category": "D", "amount": 10000,
                  "confirmed": True, "payment_mode": "non_cash"}
        body = {"interrupt_id": pending["interrupt_id"], "user_input": {**answer, "payment_mode": "cash"}}
        assert (await client.post(root + "/resume", json=body)).status_code == 422
        assert await event(sid) == pending
        body["user_input"] = {"action": "exclude"} if exclude else answer
        assert (await client.post(root + "/resume", json=body)).status_code == 200
        await settle(sid)
        choice = await event(sid)
        assert choice["interrupt_data"]["type"] == "regime_selection"
        old = choice["interrupt_data"]["old_regime_summary"]
        assert old["taxable_income"] == (1297600 if exclude else 1292600)
        assert choice["interrupt_data"]["new_regime_summary"]["total_tax_liability"] == 130000
        assert (await client.post(root + "/resume", json={
            "interrupt_id": choice["interrupt_id"], "user_input": {"chosen_regime": regime},
        })).status_code == 200
        await settle(sid)
        result = (await client.get(root + "/results")).json()
        assert result["status"] == "complete"
        assert (await client.post(root + "/review-donation")).status_code == 409
        draft = (await client.get(root + "/download/json")).json()
        assert draft["DeductionsVI_A"]["Section80G_Donations"] == expected
        pdf = await client.get(root + "/download/pdf")
        with pymupdf.open(stream=pdf.content, filetype="pdf") as document:
            assert "80G donations\n" + _rupees(expected) in document[1].get_text()


@pytest.mark.asyncio
async def test_period_api_rejects_unknown_and_duplicates(demo):
    name = "salary_2026.pdf"
    files = [("files", (name, (SAMPLES / name).read_bytes(), "application/pdf"))]
    async with demo as client:
        reply = await client.post("/sessions/start", files=files, data={"tax_period": "AY2027-28"})
        assert reply.status_code == 422
        default = (await client.get("/policies")).json()
        assert default["default"] == "TY2026-27"
        reply = await client.post("/sessions/start", files=files * 2)
        assert reply.status_code == 400 and "twice" in reply.json()["detail"]
        mismatch = [("files", ("credits_2025.pdf", (SAMPLES / "credits_2025.pdf").read_bytes(), "application/pdf"))]
        reply = await client.post("/sessions/start", files=files + mismatch)
        assert reply.status_code == 200
        sid = reply.json()["session_id"]
        await settle(sid)
        result = (await client.get(f"/sessions/{sid}/results")).json()
        assert result["status"] == "blocked" and not result["final_outputs_ready"]
        assert result["policy"]["tax_period"] == "TY2026-27"
        assert result["old_regime"] is result["new_regime"] is None
