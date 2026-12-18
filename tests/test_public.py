

def test_lot_verification_lookup(client):
    assert client.get("/verify").status_code == 200
    assert client.get("/verify?lot=NOPE-0000").status_code == 404
