"""Mierzy czas wyszukiwania w MongoDB i Neo4j.

A. API:  POST /search obu backendów, czyli czas odczuwany przez użytkownika.
B. Baza: równoważne zapytania wykonane bezpośrednio sterownikiem – te same encje, pola i trafienia.
C. Współbieżność: przepustowość i opóźnienia API przy wielu równoczesnych klientach.
D. Wariant zapytania Cypher: warunek użyty w SearchServiceNeo4j kontra warunek na wskazanych polach.

W każdym powtórzeniu kolejność wszystkich wariantów (fraza × baza) jest losowa, aby chwilowe obciążenie
maszyny rozkładało się równo na obie bazy.
"""
import argparse
import csv
import json
import os
import platform
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from common import API, BACKENDS, DATA_DIR, DATASET_COUNTS, DATASETS, EQUIVALENT_PHRASES, PHRASES, SCALES, mongo_client, neo4j_driver, user_token

# Poziom B: wspólny zakres pól. W Neo4j additional_properties to JSON zapisany jako tekst.
FIELDS = {
    "activities": ("Activity", ["external_id", "activity"], True),
    "participants": ("Participant", ["external_id", "name"], False),
    "recordings": ("Recording", [], True),
    "scenarios": ("Scenario", [], True),
}
CONCURRENCY = [1, 2, 4, 8, 16]


class ApiClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.mount("http://", requests.adapters.HTTPAdapter(pool_maxsize=32))
        self.lock = threading.Lock()
        self.token, self.obtained = None, 0.0

    def authorization(self) -> dict:
        with self.lock:
            if time.monotonic() - self.obtained > 120:  # token jest ważny 300 s
                self.token, self.obtained = user_token(self.session), time.monotonic()
        return {"Authorization": f"Bearer {self.token}"}

    def search(self, backend: str, ids: list, text: str) -> tuple:
        headers = self.authorization()
        start = time.perf_counter()
        response = self.session.post(f"{API[backend]}/search", headers=headers,
                                     json={"dataset_ids": ids, "text": text, "page": 1, "limit": 10}, timeout=300)
        elapsed = (time.perf_counter() - start) * 1000
        response.raise_for_status()
        return elapsed, response.json()["total"]


class DatabaseClient:
    def __init__(self):
        self.mongo, self.neo4j = mongo_client(), neo4j_driver()

    @staticmethod
    def mongo_filter(collection: str, text: str) -> dict:
        _, fields, has_properties = FIELDS[collection]
        paths = fields + (["additional_properties.value"] if has_properties else [])
        return {"$or": [{path: {"$regex": re.escape(text), "$options": "i"}} for path in paths]}

    @staticmethod
    def cypher(collection: str) -> str:
        label, fields, has_properties = FIELDS[collection]
        properties = fields + (["additional_properties"] if has_properties else [])
        condition = " OR ".join(f"toLower(n.{p}) CONTAINS $text" for p in properties)
        return f"MATCH (n:{label}) WHERE n.dataset_id IN $ids AND ({condition}) RETURN n.id AS id"

    def search(self, backend: str, ids: list, text: str) -> tuple:
        start = time.perf_counter()
        total = 0
        if backend == "mongo":
            for ds in ids:
                for collection in FIELDS:
                    total += len(list(self.mongo[ds][collection].find(self.mongo_filter(collection, text), {"_id": 1})))
        else:
            with self.neo4j.session(database="neo4j") as session:
                for collection in FIELDS:
                    total += len(session.run(self.cypher(collection), ids=ids, text=text.lower()).values())
        return (time.perf_counter() - start) * 1000, total


def measure(client, level: str, experiment: str, configurations: dict, phrases: dict, repetitions: int, warmup: int, writer) -> None:
    for name, ids in configurations.items():
        variants = [(phrase, backend) for phrase in phrases for backend in BACKENDS]
        totals = {}
        for repetition in range(-warmup, repetitions):
            random.shuffle(variants)
            for phrase, backend in variants:
                elapsed, total = client.search(backend, ids, phrases[phrase])
                assert totals.setdefault((phrase, backend), total) == total, "Liczba trafień zmieniła się między powtórzeniami"
                if repetition >= 0:
                    writer.writerow([level, experiment, name, len(ids), phrase, backend, repetition, f"{elapsed:.3f}", total])
        for phrase in phrases:
            if level == "db" or phrase in EQUIVALENT_PHRASES:
                assert totals[phrase, "mongo"] == totals[phrase, "neo4j"], (level, name, phrase, totals)
        print(f"[{level}/{experiment}] {name}: {totals}", flush=True)


def measure_concurrency(client: ApiClient, ids: list, requests_per_level: int, writer) -> None:
    for backend in BACKENDS:
        client.search(backend, ids, PHRASES["F2"])
    runs = [(users, backend, series) for users in CONCURRENCY for backend in BACKENDS for series in range(3)]
    random.shuffle(runs)
    for users, backend, series in runs:
        with ThreadPoolExecutor(users) as pool:
            start = time.perf_counter()
            results = list(pool.map(lambda _: client.search(backend, ids, PHRASES["F2"])[0], range(requests_per_level)))
            duration = time.perf_counter() - start
        for elapsed in results:
            writer.writerow([users, backend, series, f"{elapsed:.3f}", f"{requests_per_level / duration:.3f}"])
    print("[współbieżność] OK", flush=True)


def measure_query_variant(client: DatabaseClient, repetitions: int, warmup: int, writer) -> None:
    """Izoluje koszt warunku WHERE: fraza bez trafień, te same węzły, ta sama baza."""
    predicates = {
        # Kopia warunku z grisera-core-neo4j/search/search_service_neo4j.py
        "wszystkie właściwości (API)": """ANY(prop IN keys(n) WHERE CASE
            WHEN toStringOrNull(n[prop]) IS NOT NULL THEN toLower(toStringOrNull(n[prop])) CONTAINS toLower($text)
            WHEN n[prop] IS NOT NULL THEN ANY(item IN n[prop] WHERE toLower(coalesce(toStringOrNull(item), '')) CONTAINS toLower($text))
            ELSE false END)""",
        "wskazane pole": "toLower(n.additional_properties) CONTAINS toLower($text)",
    }
    for scale in SCALES:
        for repetition in range(-warmup, repetitions):
            for name in random.sample(list(predicates), 2):
                query = f"MATCH (n:Recording) WHERE n.dataset_id IN $ids AND {predicates[name]} RETURN properties(n) AS props"
                with client.neo4j.session(database="neo4j") as session:
                    start = time.perf_counter()
                    rows = session.run(query, ids=DATASETS[scale][:1], text=PHRASES["F0"]).values()
                    elapsed = (time.perf_counter() - start) * 1000
                assert not rows
                if repetition >= 0:
                    writer.writerow([scale, name, repetition, f"{elapsed:.3f}"])
    print("[wariant zapytania] OK", flush=True)


def query_plans(client: DatabaseClient) -> dict:
    ids = DATASETS["heavy"][:1]
    text = PHRASES["F4"]
    explain = client.mongo[ids[0]].command(
        {"explain": {"find": "recordings", "filter": client.mongo_filter("recordings", text)}, "verbosity": "executionStats"})

    def operators(plan) -> list:
        own = {"operator": plan["operatorType"].split("@")[0], "rows": plan.get("rows"), "db_hits": plan.get("dbHits")}
        return [own] + [o for child in plan.get("children", []) for o in operators(child)]

    with client.neo4j.session() as session:
        result = session.run("PROFILE " + client.cypher("recordings"), ids=ids, text=text.lower())
        result.values()  # profil jest dostępny dopiero po odczytaniu wszystkich wierszy
        summary = result.consume()
    stats = explain["executionStats"]
    stage = stats["executionStages"]
    while "inputStage" in stage:
        stage = stage["inputStage"]
    return {
        "mongo": {"stage": stage["stage"], "docs_examined": stats["totalDocsExamined"], "returned": stats["nReturned"]},
        "neo4j": operators(summary.profile),
    }


def environment(client: DatabaseClient) -> dict:
    with client.neo4j.session() as session:
        component = session.run("CALL dbms.components() YIELD name, versions, edition RETURN name, versions[0] AS v, edition").single()
        settings = {r["name"]: r["value"] for r in session.run(
            "SHOW SETTINGS YIELD name, value WHERE name IN ['server.memory.heap.max_size', 'server.memory.pagecache.size'] RETURN name, value")}
    memory = next(int(line.split()[1]) for line in open("/proc/meminfo") if line.startswith("MemTotal"))
    cache = client.mongo.admin.command("serverStatus")["wiredTiger"]["cache"]["maximum bytes configured"]
    return {
        "date": time.strftime("%Y-%m-%d"), "cpu": os.environ.get("HOST_CPU"), "threads": os.cpu_count(),
        "memory_gib": round(memory / 1024 ** 2, 1), "kernel": os.environ.get("HOST_KERNEL") or platform.release(),
        "mongodb": client.mongo.server_info()["version"], "mongodb_cache_gib": round(cache / 1024 ** 3, 1),
        "neo4j": f"{component['v']} ({component['edition']})", "neo4j_settings": settings,
    }


def save_cache_usage(client: DatabaseClient) -> None:
    """Zajętość pamięci podręcznej MongoDB po pomiarach; Neo4j Community nie udostępnia takiej statystyki."""
    cache = client.mongo.admin.command("serverStatus")["wiredTiger"]["cache"]
    usage = {key: cache[key] for key in ("maximum bytes configured", "bytes currently in the cache", "pages read into cache")}
    (DATA_DIR / "pamiec-mongodb.json").write_text(json.dumps(usage, indent=1))


def save_metadata(client: DatabaseClient, args) -> None:
    parameters = {name: value for name, value in vars(args).items() if name != "only"}
    metadata = {"parameters": parameters, "environment": environment(client), "plans": query_plans(client)}
    (DATA_DIR / "srodowisko.json").write_text(json.dumps(metadata, indent=1, default=str, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=30)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--concurrency-requests", type=int, default=48)
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--only", choices=["metadata", "variant"], help="wykonaj tylko jeden z krótkich etapów")
    args = parser.parse_args()
    random.seed(args.seed)

    api, database = ApiClient(), DatabaseClient()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if args.only != "variant":
        save_metadata(database, args)
    if args.only != "metadata":
        with open(DATA_DIR / "wariant-zapytania.csv", "w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["configuration", "variant", "repetition", "time_ms"])
            measure_query_variant(database, args.repetitions, args.warmup, writer)
    if args.only:
        return

    by_scale = {scale: DATASETS[scale][:1] for scale in SCALES}
    by_count = {str(n): DATASETS["heavy"][:n] for n in DATASET_COUNTS}
    with open(DATA_DIR / "pomiary.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["level", "experiment", "configuration", "datasets", "phrase", "backend", "repetition", "time_ms", "total"])
        for level, client in (("db", database), ("api", api)):
            measure(client, level, "scale", by_scale, PHRASES, args.repetitions, args.warmup, writer)
            measure(client, level, "datasets", by_count, PHRASES, args.repetitions, args.warmup, writer)
        # Pusta lista zbiorów pomija bazę: zostaje koszt HTTP, weryfikacji tokenu i pobrania uprawnień.
        for repetition in range(-args.warmup, args.repetitions):
            for backend in random.sample(BACKENDS, 2):
                elapsed, total = api.search(backend, [], PHRASES["F2"])
                if repetition >= 0:
                    writer.writerow(["api", "overhead", "-", 0, "F2", backend, repetition, f"{elapsed:.3f}", total])
    with open(DATA_DIR / "wspolbieznosc.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["users", "backend", "series", "time_ms", "requests_per_second"])
        measure_concurrency(api, DATASETS["medium"], args.concurrency_requests, writer)
    save_cache_usage(database)


if __name__ == "__main__":
    main()
