# Tests für die Fachgebiets-Endpunkte (/specialties).
# Jeder Test startet mit einer leeren Datenbank (siehe conftest.py).


def test_create_specialty(client):
    response = client.post(
        "/specialties", json={"name": "Dermatologie", "description": "Haut"}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Dermatologie"
    assert data["description"] == "Haut"
    assert isinstance(data["id"], int)


def test_create_specialty_duplicate_name_gives_409(client, cardiology):
    response = client.post("/specialties", json={"name": "Kardiologie"})
    assert response.status_code == 409


def test_create_specialty_empty_name_gives_422(client):
    response = client.post("/specialties", json={"name": ""})
    assert response.status_code == 422


def test_list_specialties_sorted_by_name(client):
    client.post("/specialties", json={"name": "Neurologie"})
    client.post("/specialties", json={"name": "Augenheilkunde"})
    response = client.get("/specialties")
    assert response.status_code == 200
    assert [s["name"] for s in response.json()] == ["Augenheilkunde", "Neurologie"]


def test_get_specialty(client, cardiology):
    response = client.get(f"/specialties/{cardiology['id']}")
    assert response.status_code == 200
    assert response.json()["name"] == "Kardiologie"


def test_get_unknown_specialty_gives_404(client):
    response = client.get("/specialties/999")
    assert response.status_code == 404


def test_update_specialty(client, cardiology):
    response = client.patch(
        f"/specialties/{cardiology['id']}", json={"description": "Herz und Kreislauf"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["description"] == "Herz und Kreislauf"
    assert data["name"] == "Kardiologie"  # nicht mitgeschickt -> bleibt gleich


def test_update_specialty_to_existing_name_gives_409(client, cardiology):
    other = client.post("/specialties", json={"name": "Neurologie"}).json()
    response = client.patch(f"/specialties/{other['id']}", json={"name": "Kardiologie"})
    assert response.status_code == 409


def test_update_specialty_keeps_own_name(client, cardiology):
    response = client.patch(f"/specialties/{cardiology['id']}", json={"name": "Kardiologie"})
    assert response.status_code == 200


def test_delete_specialty(client, cardiology):
    response = client.delete(f"/specialties/{cardiology['id']}")
    assert response.status_code == 204
    assert client.get(f"/specialties/{cardiology['id']}").status_code == 404


def test_delete_specialty_with_doctors_gives_409(client, cardiology):
    client.post(
        "/doctors",
        json={"first_name": "Anna", "last_name": "Herz", "specialty_id": cardiology["id"]},
    )
    response = client.delete(f"/specialties/{cardiology['id']}")
    assert response.status_code == 409
