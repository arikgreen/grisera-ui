"""Wspólna konfiguracja testów wydajnościowych wyszukiwania MongoDB i Neo4j."""
import os
from pathlib import Path

import requests
from neo4j import GraphDatabase
from pymongo import MongoClient

REPORT_DIR = Path("/report")
DATA_DIR = REPORT_DIR / os.environ.get("RESULTS_DIR", "dane")

API = {"mongo": "http://api-ms", "neo4j": "http://api-ms-neo4j"}
BACKENDS = list(API)
KEYCLOAK = "http://keycloak:8080"
AUTH = "http://auth-ms:3000/api"
USER = "performance@example.com"  # konto tylko w jednorazowym Keycloaku środowiska testowego

SCALES = ["small", "medium", "heavy", "extreme"]
DATASET_COUNTS = [1, 2, 4, 8]


def dataset_id(scale: str, index: int = 1) -> str:
    """Identyfikator poprawny jako ObjectId; ten sam w obu bazach, więc generatory tworzą te same dane.

    Zaczyna się literą, bo model SearchIn zamienia identyfikatory z samych cyfr na liczby.
    """
    return f"d{SCALES.index(scale) + 1}{index:022d}"


# Każda skala ma jeden zbiór; skala "heavy" ma ich osiem, aby zbadać wpływ liczby zbiorów.
DATASETS = {scale: [dataset_id(scale, i) for i in range(1, (9 if scale == "heavy" else 2))] for scale in SCALES}

# F0–F3 dają w obu backendach te same trafienia; F4 ujawnia różnicę zakresu przeszukiwanych pól.
PHRASES = {
    "F0": "brak-takiej-frazy",
    "F1": "(Block 15)",
    "F2": "Participant_",
    "F3": "session block",
    "F4": "Clip_01_Joy",
}
EQUIVALENT_PHRASES = ["F0", "F1", "F2", "F3"]


def mongo_client() -> MongoClient:
    return MongoClient("mongodb://user:password@mongodb:27017/?authSource=admin")


def neo4j_driver():
    return GraphDatabase.driver("bolt://neo4j:7687", auth=("neo4j", "testpassword"))


def user_token(session=requests) -> str:
    response = session.post(
        f"{KEYCLOAK}/realms/grisera/protocol/openid-connect/token",
        data={"grant_type": "password", "client_id": "grisera-ui", "scope": "openid", "username": USER, "password": USER},
    )
    response.raise_for_status()
    return response.json()["access_token"]


def admin_credentials() -> dict:
    return {"username": os.environ["KEYCLOAK_ADMIN"], "password": os.environ["KEYCLOAK_ADMIN_PASSWORD"]}
