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

dc() {
  docker compose -f docker-compose.release-3.1.yaml --profile functional --profile performance "$@"
}

usage() {
  cat <<EOF
Użycie: $(basename "$0") <polecenie> [argumenty]

  functional [args]   Testy funkcjonalne; argumenty trafiają do Playwright (np. -g UI-07)
  performance [args]  Dane testowe i pomiary od czystych baz (ok. 30–60 min);
                      argumenty trafiają do benchmark.py (np. --repetitions 5)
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

report() {
  dc build -q performance-tests
  dc run --rm --no-deps performance-tests python report.py
}

mkdir -p release-3.1-report/dane
command="${1:-}"
shift || true
case "$command" in
  functional|performance) "$command" "$@" ;;
  report) report ;;
  down) dc down -v ;;
  all)
    functional
    performance
    report
    dc down -v
    ;;
  -h|--help) usage ;;
  *) usage >&2; exit 1 ;;
esac
