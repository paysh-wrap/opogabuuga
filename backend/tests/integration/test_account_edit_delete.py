"""D202: edit a real account's Tradovate id; delete an account without history."""


def test_edit_tradovate_and_delete(authed):
    rid = authed.post("/api/accounts", json={"label": "R", "stage": "EVAL", "tradovate_account": "OLD1"}).json()["id"]
    pid = authed.post("/api/accounts", json={"label": "P", "stage": "EVAL"}).json()["id"]
    assert authed.patch(f"/api/accounts/{rid}", json={"tradovate_account": " NEW1 "}).status_code == 200
    from app.models import Account

    with authed.app.state.sessionmaker() as s:
        assert s.get(Account, rid).broker_account_id == "NEW1"
    assert authed.patch(f"/api/accounts/{pid}", json={"tradovate_account": "X"}).status_code == 422  # paper
    assert authed.patch(f"/api/accounts/{pid}", json={"armed": True}).status_code == 200
    assert authed.delete(f"/api/accounts/{pid}").status_code == 409  # armed
    assert authed.delete(f"/api/accounts/{rid}").json() == {"deleted": rid}
    assert authed.delete(f"/api/accounts/{rid}").status_code == 404
