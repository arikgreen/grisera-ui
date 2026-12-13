---
title: "GRISERA 3.1 – raport z testów wyszukiwania w wielu zbiorach danych i obsługi bazy Neo4j"
date: "{{date}}"
---

# Podsumowanie

Przetestowano dwie funkcje wydania 3.1: wyszukiwanie tekstu w wielu zbiorach danych jednocześnie oraz obsługę bazy Neo4j obok MongoDB.

- **Testy funkcjonalne.** Wykonano {{tests_total}} testów: {{tests_passed}} zaliczono, a {{tests_defect}} wykazało łącznie {{defects}} defekty aplikacji (tabela 2). Nieoczekiwanych błędów: {{tests_unexpected}}.
- **Wydajność API.** W obecnej implementacji wyszukiwanie jest szybsze w MongoDB we wszystkich zbadanych konfiguracjach. Mediana czasu odpowiedzi Neo4j była od {{api.scale.ratio_min}} do {{api.scale.ratio_max}} raza większa zależnie od rozmiaru zbioru i frazy.
- **Wydajność samych baz.** Dla równoważnych zapytań obraz jest inny. Neo4j jest szybszy dla dużych danych i małej liczby trafień (dla frazy bez trafień w ośmiu zbiorach mediany wynoszą {{db.datasets.8.F0.neo4j}} ms w Neo4j i {{db.datasets.8.F0.mongo}} ms w MongoDB), a MongoDB dla małych zbiorów i przy dużej liczbie trafień.
- **Przyczyna różnicy.** Znaczną część narzutu w API Neo4j powoduje warunek zapytania Cypher, który sprawdza wszystkie właściwości węzła. Na tych samych danych jest on {{variant.extreme}} raza wolniejszy niż warunek na wskazanym polu (tabela 10).
- **Pamięć podręczna.** Wyrównanie jej do 2 GiB w obu bazach nie zmieniło wniosków. Ta sama baza była szybsza w {{cache.same}} z {{cache.total}} konfiguracji (tabela 13).

Wyników API nie należy więc interpretować jako ogólnej przewagi MongoDB nad Neo4j. Opisują one obecną implementację wyszukiwania w systemie GRISERA.

# Testy funkcjonalne

## Metoda

Testy napisano w Playwright {{playwright}}. Część sprawdza interfejs w przeglądarce Chromium, a część bezpośrednio REST API. Testy działają na rzeczywistych usługach (interfejs, oba backendy, Keycloak, MongoDB, Neo4j), bez atrap. Każdy przebieg tworzy przez API te same encje w obu bazach i oznacza je unikalną frazą, więc oczekiwana liczba trafień jest z góry znana. Dane obejmują dwa zbiory testera oraz jeden zbiór innego użytkownika, który służy do sprawdzenia uprawnień.

## Wyniki

Tabela 1. Wyniki testów funkcjonalnych (API – testy REST API, NEO – obsługa Neo4j, UI – interfejs wyszukiwarki; „–” oznacza, że test nie dotyczy danej bazy)

{{table.testy_funkcjonalne}}

NEO-08 wykonano osobno dla czterech typów encji: eksperymentów, uczestników, czynności i kanałów. Dla kanałów nie sprawdzano usuwania, ponieważ API go nie udostępnia.

## Wykryte defekty

Tabela 2. Defekty wykryte w wydaniu 3.1

{{table.defekty}}

Testy opisujące defekty sprawdzają zachowanie oczekiwane i są oznaczone jako „oczekiwane niepowodzenie”. Po naprawie defektu zestaw zgłosi, że oznaczenie należy usunąć.

Podczas przygotowania danych znaleziono ponadto dwa problemy spoza zakresu testów funkcjonalnych:

- Model `SearchIn` deklaruje `dataset_ids` jako `Union[int, str]`. Identyfikator złożony z samych cyfr może zostać zamieniony na liczbę i utracić wiodące zera, a wyszukiwanie zwraca wtedy pusty wynik. Dla losowych identyfikatorów szesnastkowych jest to bardzo mało prawdopodobne.
- Generator `generate_grisera_high_volume_neo4j.py` zapisuje próbki sygnału przed węzłami `TimeSeries`, do których należą. Próbki są wtedy pomijane bez komunikatu: w profilu `heavy` zostaje 5 000 z 90 000. W testach użyto poprawionej kolejności zapisu.

# Testy wydajnościowe

## Cel i metoda

Celem było porównanie czasu wyszukiwania w MongoDB i Neo4j w zależności od rozmiaru zbioru, liczby przeszukiwanych zbiorów i liczby równoczesnych klientów. Pomiary wykonano na dwóch poziomach:

1. **Poziom API:** żądanie `POST /search` wysłane do każdego backendu. Czas obejmuje weryfikację tokenu, pobranie uprawnień, zapytania do bazy i budowę odpowiedzi.
2. **Poziom bazy:** równoważne zapytania wysłane bezpośrednio przez sterownik. Obie bazy przeszukują te same pola czynności, uczestników, nagrań i scenariuszy oraz zwracają same identyfikatory.

Drugi poziom jest konieczny, ponieważ backendy przeszukują różny zakres pól (defekt D-4). Samo porównanie API łączyłoby wpływ bazy z wpływem różnic w implementacji.

Dla każdej konfiguracji wykonano {{warmup}} powtórzeń rozgrzewających i {{repetitions}} mierzonych, łącznie {{measurements}} pomiarów. W każdym powtórzeniu kolejność fraz i baz była losowa, aby chwilowe obciążenie komputera rozkładało się równo. Program sprawdzał, czy liczba trafień jest stała, oraz czy jest jednakowa w obu bazach dla wszystkich zapytań na poziomie bazy i dla fraz F0–F3 na poziomie API.

Jako miarę główną przyjęto medianę, a dla najwolniejszych odpowiedzi 95. percentyl (p95). Iloraz median podano z 95-procentowym przedziałem ufności z metody bootstrap (5 000 prób). Istotność różnic oceniono testem Manna–Whitneya z poprawką Holma na poziomie 0,05. Średnie, odchylenia standardowe, wartości p i wielkość efektu (delta Cliffa) zawiera plik `tabele/statystyki-pelne.csv`.

## Środowisko

Tabela 3. Środowisko testowe

| Element | Wartość |
|:--|:--|
| Procesor | {{cpu}} ({{threads}} wątki) |
| Pamięć RAM | {{memory_gib}} GiB |
| System | Linux {{kernel}}, kontenery Docker |
| MongoDB | {{mongodb}}, pamięć podręczna WiredTiger {{mongodb_cache_gib}} GiB (wartość domyślna) |
| Neo4j | {{neo4j}}, pamięć stron {{neo4j_pagecache}}, sterta o rozmiarze domyślnym |
| Backendy | FastAPI 0.94.1, jeden proces uvicorn na backend |
| Sterowniki | pymongo 4.3.3, neo4j 5.11.0 |

## Dane

Dane utworzono generatorami z repozytorium `devops` według szablonu DEAP. Identyfikator zbioru i ziarno generatora były takie same dla obu baz, a zgodność liczby encji sprawdzono po załadowaniu dla każdego typu. Łącznie MongoDB zawierało {{documents}} mln dokumentów ({{mongo_storage_mb}} MB na dysku), a Neo4j {{nodes}} mln węzłów ({{neo4j_storage_mb}} MB). Węzłów jest więcej, ponieważ część danych zagnieżdżonych w dokumentach MongoDB jest w Neo4j osobnymi węzłami.

Tabela 4. Rozmiar jednego zbioru w każdym profilu

{{table.dane}}

Użyto pięciu fraz o różnej liczbie trafień. Fraza F4 występuje głównie w nagraniach i ujawnia różnicę zakresu wyszukiwania.

Tabela 5. Liczba trafień zwracanych przez API dla jednego zbioru `heavy`

{{table.trafienia}}

## Wyniki na poziomie API

![Rysunek 1. Czas odpowiedzi API w zależności od rozmiaru zbioru. Linia: mediana, pasmo: rozstęp międzykwartylowy](wykresy/api-skala.png)

![Rysunek 2. Czas odpowiedzi API w zależności od liczby zbiorów. Linia: mediana, pasmo: rozstęp międzykwartylowy](wykresy/api-liczba-zbiorow.png)

![Rysunek 3. Rozkład czasu odpowiedzi API dla ośmiu zbiorów `heavy`. Słupek i liczba: mediana, wąsy: 5. i 95. percentyl](wykresy/api-rozklad-8-zbiorow.png)

Tabela 6. Czas odpowiedzi API w zależności od rozmiaru zbioru

{{table.api_scale}}

Tabela 7. Czas odpowiedzi API w zależności od liczby zbiorów `heavy`

{{table.api_datasets}}

MongoDB było szybsze w każdej konfiguracji, a różnica rosła z rozmiarem danych. Dla frazy F0 w jednym zbiorze `small` mediany wyniosły {{api.scale.small.F0.mongo}} ms i {{api.scale.small.F0.neo4j}} ms, a w zbiorze `extreme` {{api.scale.extreme.F0.mongo}} ms i {{api.scale.extreme.F0.neo4j}} ms.

Stały koszt żądania, zmierzony dla pustej listy zbiorów, wyniósł {{overhead_mongo}} ms (MongoDB) i {{overhead_neo4j}} ms (Neo4j). W zbiorze `small` stanowi on ponad połowę czasu odpowiedzi dla F0, co zmniejsza względną różnicę między bazami.

Największą różnicę widać dla F4, lecz tych wyników nie można porównywać wprost: Neo4j zwraca dla tej frazy znacznie więcej trafień (tabela 5).

Czasy MongoDB dla F3 mają rozkład dwumodalny. Widać to w dużej różnicy między medianą a p95 i w szerokim przedziale ufności dla ośmiu zbiorów. Przyczyny nie badano.

## Wyniki na poziomie bazy

![Rysunek 4. Czas równoważnych zapytań w zależności od rozmiaru zbioru. Linia: mediana, pasmo: rozstęp międzykwartylowy](wykresy/baza-skala.png)

![Rysunek 5. Czas równoważnych zapytań w zależności od liczby zbiorów. Linia: mediana, pasmo: rozstęp międzykwartylowy](wykresy/baza-liczba-zbiorow.png)

Tabela 8. Czas równoważnych zapytań w zależności od rozmiaru zbioru

{{table.db_scale}}

Tabela 9. Czas równoważnych zapytań w zależności od liczby zbiorów `heavy`

{{table.db_datasets}}

Wynik zależy od rozmiaru danych i liczby trafień:

- **Małe zbiory (`small`, `medium`).** MongoDB jest szybsze dla wszystkich fraz, ale różnice są rzędu kilku milisekund, z wyjątkiem F4 w profilu `medium`.
- **Duże zbiory, mało trafień (F0–F2).** Neo4j jest szybszy, a przewaga rośnie z liczbą zbiorów. Dla F0 przejście z jednego do ośmiu zbiorów zwiększyło medianę MongoDB z {{db.datasets.1.F0.mongo}} do {{db.datasets.8.F0.mongo}} ms, a Neo4j z {{db.datasets.1.F0.neo4j}} do {{db.datasets.8.F0.neo4j}} ms. Każdy zbiór GRISERA jest w MongoDB osobną bazą i wymaga osobnych zapytań, podczas gdy w Neo4j jedno zapytanie na typ encji obejmuje wszystkie zbiory. Dla F2 w jednym zbiorze różnica jest mała i praktycznie bez znaczenia.
- **Duże zbiory, dużo trafień (F3, F4).** MongoDB jest szybsze. Dla F4 w ośmiu zbiorach (15 744 trafienia) mediany wyniosły {{db.datasets.8.F4.mongo}} ms i {{db.datasets.8.F4.neo4j}} ms. Czas Neo4j rośnie wyraźnie z liczbą zwracanych wierszy, a czas MongoDB słabo.

Żadna z baz nie używa indeksu do dopasowania tekstu. MongoDB wykonuje pełny przegląd kolekcji (`{{plan.mongo.stage}}`): dla F4 sprawdziło {{plan.mongo.examined}} nagrań, aby zwrócić {{plan.mongo.returned}}. Neo4j wybiera węzły zbioru przez indeks na `dataset_id` (`NodeIndexSeek`), a następnie sprawdza tekst każdego z nich. W obu przypadkach czas rośnie więc z rozmiarem zbioru także wtedy, gdy nie ma żadnych trafień.

## Wpływ sposobu zapisu warunku w Cypher

Aby wyjaśnić różnicę między poziomem API a poziomem bazy, porównano dwa warunki w Neo4j na tych samych nagraniach i dla frazy bez trafień. Pierwszy jest kopią warunku z `SearchServiceNeo4j` i przegląda wszystkie właściwości węzła. Drugi sprawdza tylko pole `additional_properties`.

Tabela 10. Mediana czasu zapytania w Neo4j dla dwóch wariantów warunku

{{table.wariant}}

Warunek ogólny jest wolniejszy we wszystkich profilach, a w zbiorach `heavy` i `extreme` około pięciokrotnie. Różnica w API wynika więc w dużej mierze z implementacji zapytania. Warunki nie są w pełni równoważne: ogólny przeszukuje też identyfikatory i pozostałe właściwości.

## Współbieżność

![Rysunek 6. Przepustowość i mediana czasu odpowiedzi API w zależności od liczby równoczesnych klientów (jeden zbiór `medium`, fraza F2)](wykresy/api-wspolbieznosc.png)

Tabela 11. Wpływ liczby równoczesnych klientów

{{table.wspolbieznosc}}

Przepustowość nie rośnie z liczbą klientów: pozostaje na poziomie około {{load.1.mongo.rps}} żądań/s dla MongoDB i {{load.1.neo4j.rps}} żądań/s dla Neo4j, a czas odpowiedzi rośnie proporcjonalnie do ich liczby. Żądania są zatem obsługiwane kolejno. Jest to zgodne z kodem: funkcja `search_text` jest zadeklarowana jako `async`, ale wykonuje blokujące wywołania sieciowe i bazodanowe w jedynym procesie serwera. Ograniczenie dotyczy warstwy API, a nie baz danych.

## Wpływ rozmiaru pamięci podręcznej

Ustawienia domyślne dają MongoDB {{mongodb_cache_gib}} GiB pamięci podręcznej, a Neo4j tylko {{neo4j_pagecache}}, czyli mniej niż zajmuje jego magazyn. Sprawdzono więc, czy ta nierówność wpłynęła na wyniki. W dodatkowym pomiarze obu bazom ustawiono po 2 GiB, co wystarcza na cały magazyn Neo4j. Innych ustawień, w tym sterty Neo4j, nie zmieniano.

Dane załadowano raz, a następnie wykonano cztery bloki pomiarów w kolejności: domyślna, 2 GiB, 2 GiB, domyślna. Przed każdym blokiem uruchamiano ponownie bazy i backendy. Każdy blok obejmował wszystkie konfiguracje z tabel 6–9 po {{cache.repetitions}} powtórzeń, łącznie {{cache.measurements}} pomiarów. Bloki o tych samych ustawieniach służą jako kontrola: różnica między nimi pokazuje, jak bardzo wyniki zmieniają się bez zmiany pamięci.

![Rysunek 7. Czas wyszukiwania w kolejnych blokach względem średniej z czterech bloków. Punkt: mediana z 40 konfiguracji, wąsy: rozstęp międzykwartylowy](wykresy/pamiec-podreczna.png)

Tabela 12. Iloraz median czasu wyszukiwania: mediana z 40 konfiguracji (najmniejsza–największa wartość). Wartość poniżej 1 oznacza krótszy czas w pierwszym z porównywanych wariantów

{{table.pamiec_wplyw}}

Przy 2 GiB czasy Neo4j były o około 3% krótsze, ale nie jest to skutek większej pamięci. Bloki 1 i 4 miały identyczne ustawienia, a różnią się o podobną wartość. Wolniejszy był pierwszy blok, a trzy pozostałe dały niemal takie same wyniki. Na poziomie API dotyczy to również MongoDB. Przyczyny wolniejszego pierwszego bloku nie badano. Po jego pominięciu typowa różnica między ustawieniami nie przekracza 1%.

Tabela 13. Mediana czasu wyszukiwania w ośmiu zbiorach `heavy` przy obu ustawieniach pamięci

{{table.pamiec_8_zbiorow}}

Brak wpływu wyjaśnia ilość danych potrzebnych do wyszukiwania. Od uruchomienia do końca bloku Neo4j odczytał najwyżej {{cache.neo4j_read_mb}} MB, a pamięć podręczna MongoDB zajmowała po pomiarach {{cache.mongo_used_mb}} MB. Większość magazynu Neo4j nie bierze udziału w wyszukiwaniu, więc potrzebna część mieści się już w domyślnych 512 MiB.

Po wyrównaniu pamięci ta sama baza była szybsza w {{cache.same}} z {{cache.total}} konfiguracji. Wyjątkiem jest fraza F2 w jednym zbiorze `heavy` na poziomie bazy, gdzie obie bazy mają prawie równe czasy. Przepustowość również się nie zmieniła: {{cache.rps.domyślna.mongo}} i {{cache.rps.2 GiB.mongo}} żądań/s dla MongoDB oraz {{cache.rps.domyślna.neo4j}} i {{cache.rps.2 GiB.neo4j}} żądań/s dla Neo4j (odpowiednio ustawienia domyślne i 2 GiB).

# Ograniczenia

- Testy wykonano na jednym komputerze, na którym działały też klient pomiarowy i bezczynne środowisko deweloperskie. Wartości bezwzględne nie przenoszą się na środowisko produkcyjne.
- Dane są syntetyczne i powtarzalne, więc rozkład tekstu różni się od rzeczywistych zbiorów.
- Wpływ pamięci podręcznej sprawdzono tylko dla dwóch ustawień i danych, które w całości mieszczą się w pamięci komputera. Dla zbiorów większych od pamięci podręcznej wynik może być inny.
- Mierzono zapytania przy rozgrzanej pamięci podręcznej. Nie badano zimnego startu, zapisu ani indeksów pełnotekstowych.
- Badano wyłącznie wyszukiwanie tekstu. Nie obejmuje ono przechodzenia po relacjach, czyli typowego zastosowania baz grafowych.
- Użyto MongoDB {{mongodb}}, czyli wersji z systemu GRISERA. Nowsze wersje mogą działać inaczej.

# Wnioski

1. Wyszukiwanie w wielu zbiorach i przełączanie na Neo4j działają poprawnie w głównych scenariuszach, z kontrolą uprawnień włącznie. Przed wydaniem warto usunąć defekty D-1–D-4.
2. W obecnej implementacji MongoDB zapewnia krótszy czas wyszukiwania dla użytkownika.
3. Dla równoważnych zapytań żadna baza nie jest szybsza zawsze. Neo4j korzystniej skaluje się z liczbą zbiorów przy selektywnych frazach, a MongoDB lepiej radzi sobie z dużą liczbą trafień.
4. Różnice między bazami nie wynikają z domyślnych rozmiarów pamięci podręcznej. Przy badanej ilości danych jej zwiększenie w Neo4j nie przyspiesza wyszukiwania.
5. Największe możliwości poprawy leżą w aplikacji. Na podstawie pomiarów i kodu zaleca się:
    - zastąpić w Neo4j przegląd wszystkich właściwości listą pól, wspólną dla obu backendów (usuwa to też D-4);
    - przenieść stronicowanie do bazy, ponieważ oba backendy pobierają dziś wszystkie trafienia, aby zwrócić jedną stronę;
    - zadeklarować endpoint wyszukiwania jako zwykłą funkcję `def` lub użyć sterowników asynchronicznych;
    - sprawdzić w osobnym badaniu indeksy pełnotekstowe obu baz.

# Odtworzenie wyników

Testy uruchamia się z katalogu `grisera-ui`:

```bash
./run-release-3.1-tests.sh functional
./run-release-3.1-tests.sh performance --repetitions {{repetitions}} --warmup {{warmup}} --concurrency-requests {{concurrency_requests}}
./run-release-3.1-tests.sh cache --repetitions {{cache.repetitions}} --warmup 5 --concurrency-requests 48
./run-release-3.1-tests.sh report
./run-release-3.1-tests.sh down
```

Surowe pomiary znajdują się w katalogu `dane`, tabele w formacie CSV w katalogu `tabele`, a wykresy w formatach PNG (300 dpi) i PDF w katalogu `wykresy`.
