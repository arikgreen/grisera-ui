"""Ładuje te same syntetyczne zbiory do MongoDB i Neo4j, korzystając z generatorów z repozytorium devops."""
import base64
import json
import sys
import time

import requests
from bson import ObjectId

sys.path.insert(0, "/devops")
import generate_grisera_high_volume as mongo_generator  # noqa: E402
import generate_grisera_high_volume_neo4j as neo4j_generator  # noqa: E402

from common import AUTH, DATA_DIR, DATASETS, KEYCLOAK, USER, admin_credentials, mongo_client, neo4j_driver, user_token  # noqa: E402

TEMPLATE = next(c for c in neo4j_generator.BASE_DATASETS_CONFIG.values() if c["name"] == "deap_synth")
BATCH = 5000

LABELS = {
    "activities": "Activity", "arrangements": "Arrangement", "channels": "Channel", "experiments": "Experiment",
    "life_activities": "LifeActivity", "measure_names": "MeasureName", "measures": "Measure",
    "modalities": "Modality", "participants": "Participant", "participations": "Participation",
    "recordings": "Recording", "registered_channels": "RegisteredChannel", "registered_data": "RegisteredData",
    "scenarios": "Scenario", "timeSeries": "SignalValue",
}


class OrderedNeo4jWriter(neo4j_generator.BulkNeo4jWriter):
    """Zapisuje węzły TimeSeries przed próbkami sygnału.

    Generator opróżnia bufor próbek, zanim zapisze należące do nich węzły TimeSeries; MATCH nie znajduje
    wtedy węzła i próbki są po cichu pomijane (dla profilu heavy zostaje 5 000 z 90 000).
    """

    def flush_signal_values(self):
        self.flush_label("TimeSeries")
        super().flush_signal_values()


neo4j_generator.BulkNeo4jWriter = OrderedNeo4jWriter


def configure_user() -> None:
    for _ in range(90):
        try:
            response = requests.post(f"{KEYCLOAK}/realms/master/protocol/openid-connect/token",
                                     data={"grant_type": "password", "client_id": "admin-cli", **admin_credentials()})
            if response.ok:
                break
        except requests.ConnectionError:
            pass
        time.sleep(2)
    response.raise_for_status()
    admin = requests.Session()
    admin.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
    realm = f"{KEYCLOAK}/admin/realms/grisera"
    client = admin.get(f"{realm}/clients", params={"clientId": "grisera-ui"}).json()[0]
    admin.put(f"{realm}/clients/{client['id']}", json={**client, "directAccessGrantsEnabled": True}).raise_for_status()
    created = admin.post(f"{realm}/users", json={
        "username": USER, "email": USER, "firstName": "Test", "lastName": "GRISERA", "enabled": True,
        "emailVerified": True, "credentials": [{"type": "password", "value": USER, "temporary": False}],
    })
    assert created.status_code in (201, 409), created.text

    token = user_token()
    payload = token.split(".")[1]
    user_id = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["sub"]
    for ids in DATASETS.values():
        for ds in ids:
            response = requests.post(f"{AUTH}/permissions", headers={"Authorization": f"Bearer {token}"},
                                     json={"userId": user_id, "datasetId": ds, "role": "Owner"})
            assert response.status_code in (201, 400), response.text


def main() -> None:
    configure_user()
    mongo, neo4j = mongo_client(), neo4j_driver()
    volumes = []
    for scale, ids in DATASETS.items():
        preset = neo4j_generator.SCALE_PRESETS[scale]
        assert preset == mongo_generator.SCALE_PRESETS[scale]
        for ds in ids:
            config = {**TEMPLATE, "name": f"{scale}-{int(ds[2:])}"}
            mongo_generator.populate_dataset(mongo[ds], ds, config, preset, BATCH)
            mongo["road"]["dataset"].replace_one({"_id": ObjectId(ds)}, {"name": config["name"]}, upsert=True)
            neo4j_generator.populate_dataset(neo4j, "neo4j", ds, config, preset, BATCH)

            with neo4j.session() as session:
                nodes = {r["label"]: r["n"] for r in session.run(
                    "MATCH (n) WHERE n.dataset_id = $ds RETURN labels(n)[0] AS label, count(*) AS n", ds=ds)}
            documents = {c: mongo[ds][c].count_documents({}) for c in LABELS}
            for collection, label in LABELS.items():
                assert documents[collection] == nodes.get(label, 0), (ds, collection, documents[collection], nodes.get(label))
            volumes.append({"scale": scale, "dataset_id": ds, "documents": documents, "nodes": nodes})
            print(f"[OK] {scale} {ds}: {sum(documents.values())} dokumentów, {sum(nodes.values())} węzłów", flush=True)

    mongo.admin.command("fsync")  # bez punktu kontrolnego dbStats podaje rozmiar sprzed zapisu danych na dysk
    for volume in volumes:
        stats = mongo[volume["dataset_id"]].command("dbStats")
        volume |= {"mongo_data_bytes": stats["dataSize"], "mongo_storage_bytes": stats["storageSize"] + stats["indexSize"]}
    with neo4j.session() as session:
        session.run("CALL db.awaitIndexes(300)").consume()
        session.run("CALL db.prepareForReplanning()").consume()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "wolumen.json").write_text(json.dumps(volumes, indent=1))


if __name__ == "__main__":
    main()
