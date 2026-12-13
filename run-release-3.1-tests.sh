#!/bin/bash
# Testy wydania 3.1 w izolowanym środowisku Docker (nie zmienia danych środowiska deweloperskiego).
# Wymaga obrazów grisera-ecosystem/* zbudowanych wcześniej przez ../devops/start-dev.sh start.

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

TEST_UID="$(id -u)"
TEST_GID="$(id -g)"
HOST_CPU="$(lscpu | sed -n 's/^Model name: *//p')"
HOST_KERNEL="$(uname -r)"
export TEST_UID TEST_GID HOST_CPU HOST_KERNEL

COMPOSE_FILES=(-f docker-compose.release-3.1.yaml)

dc() {
  docker compose "${COMPOSE_FILES[@]}" --profile functional --profile performance "$@"
}

usage() {
  cat <<EOF
Użycie: $(basename "$0") <polecenie> [argumenty]

  functional [args]   Testy funkcjonalne; argumenty trafiają do Playwright (np. -g UI-07)
  performance [args]  Dane testowe i pomiary od czystych baz (ok. 30–60 min);
                      argumenty trafiają do benchmark.py (np. --repetitions 5)
  cache [args]        Wpływ pamięci podręcznej: ustawienia domyślne i 2 GiB dla obu baz,
                      mierzone naprzemiennie na tych samych danych (ok. 1,5 godz.)
  report              Tabele, wykresy i raport z zapisanych wyników
  all                 Wszystkie powyższe kroki i usunięcie środowiska
  down                Usunięcie środowiska testowego wraz z danymi

Wyniki: release-3.1-report/
EOF
}

functional() {
  dc build -q functional-tests
  dc run --rm functional-tests "$@"
}

performance() {
  dc build -q performance-tests
  dc down -v
  dc run --rm performance-tests python load_data.py
  dc exec neo4j du -sb /data/databases/neo4j | cut -f1 > release-3.1-report/dane/neo4j-rozmiar.txt
  dc run --rm performance-tests python benchmark.py "$@"
}

neo4j_bytes_read() {
  # Bajty odczytane przez proces bazy z plików (i gniazd), czyli głównie strony spoza pamięci stron.
  dc exec -u neo4j neo4j sh -c 'for p in /proc/[0-9]*; do [ "$(cat $p/comm)" = java ] && grep rchar $p/io; done' | awk '{print $2}'
}

cache() {
  local block base=dane/pamiec-podreczna seed=31
  dc build -q performance-tests
  dc down -v
  mkdir -p "release-3.1-report/$base"
  RESULTS_DIR="$base" dc run --rm performance-tests python load_data.py
  # Kolejność ABBA równoważy powolne zmiany warunków; każdy blok zaczyna się od restartu usług.
  for block in 1-domyslna 2-2gib 3-2gib 4-domyslna; do
    COMPOSE_FILES=(-f docker-compose.release-3.1.yaml)
    [[ "$block" == *-2gib ]] && COMPOSE_FILES+=(-f docker-compose.release-3.1.cache-2g.yaml)
    dc stop api-ms api-ms-neo4j auth-ms
    dc up -d --wait --force-recreate --no-deps mongodb neo4j
    dc up -d --wait --no-deps api-ms api-ms-neo4j auth-ms
    export RESULTS_DIR="$base/$block"
    mkdir -p "release-3.1-report/$RESULTS_DIR"
    neo4j_bytes_read > "release-3.1-report/$RESULTS_DIR/neo4j-odczyt.txt"
    dc run --rm --no-deps performance-tests python benchmark.py "$@" --seed "$((seed++))"
    neo4j_bytes_read >> "release-3.1-report/$RESULTS_DIR/neo4j-odczyt.txt"
    unset RESULTS_DIR
  done
}

report() {
  dc build -q performance-tests
  dc run --rm --no-deps performance-tests python report.py
}

mkdir -p release-3.1-report/dane
command="${1:-}"
shift || true
case "$command" in
  functional|performance|cache) "$command" "$@" ;;
  report) report ;;
  down) dc down -v ;;
  all)
    functional
    performance
    cache
    report
    dc down -v
    ;;
  -h|--help) usage ;;
  *) usage >&2; exit 1 ;;
esac
