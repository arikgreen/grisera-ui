---
title: "GRISERA 3.1 – raport z testów wyszukiwania w wielu zbiorach danych i obsługi bazy Neo4j"
date: "2026-12-12"
---

# Podsumowanie

Przetestowano dwie funkcje wydania 3.1: wyszukiwanie tekstu w wielu zbiorach danych jednocześnie oraz obsługę bazy Neo4j obok MongoDB.

- **Testy funkcjonalne.** Wykonano 49 testów: 43 zaliczono, a 6 wykazało łącznie 4 defekty aplikacji (tabela 2). Nieoczekiwanych błędów: 0.
- **Wydajność API.** W obecnej implementacji wyszukiwanie jest szybsze w MongoDB we wszystkich zbadanych konfiguracjach. Mediana czasu odpowiedzi Neo4j była od 1,25 do 11,20 raza większa zależnie od rozmiaru zbioru i frazy.
- **Wydajność samych baz.** Dla równoważnych zapytań obraz jest inny. Neo4j jest szybszy dla dużych danych i małej liczby trafień (dla frazy bez trafień w ośmiu zbiorach mediany wynoszą 130,7 ms w Neo4j i 192,8 ms w MongoDB), a MongoDB dla małych zbiorów i przy dużej liczbie trafień.
- **Przyczyna różnicy.** Znaczną część narzutu w API Neo4j powoduje warunek zapytania Cypher, który sprawdza wszystkie właściwości węzła. Na tych samych danych jest on 5,5 raza wolniejszy niż warunek na wskazanym polu (tabela 10).
- **Pamięć podręczna.** Wyrównanie jej do 2 GiB w obu bazach nie zmieniło wniosków. Ta sama baza była szybsza w 79 z 80 konfiguracji (tabela 13).

Wyników API nie należy więc interpretować jako ogólnej przewagi MongoDB nad Neo4j. Opisują one obecną implementację wyszukiwania w systemie GRISERA.

# Testy funkcjonalne

## Metoda

Testy napisano w Playwright 1.49.1. Część sprawdza interfejs w przeglądarce Chromium, a część bezpośrednio REST API. Testy działają na rzeczywistych usługach (interfejs, oba backendy, Keycloak, MongoDB, Neo4j), bez atrap. Każdy przebieg tworzy przez API te same encje w obu bazach i oznacza je unikalną frazą, więc oczekiwana liczba trafień jest z góry znana. Dane obejmują dwa zbiory testera oraz jeden zbiór innego użytkownika, który służy do sprawdzenia uprawnień.

## Wyniki

Tabela 1. Wyniki testów funkcjonalnych (API – testy REST API, NEO – obsługa Neo4j, UI – interfejs wyszukiwarki; „–” oznacza, że test nie dotyczy danej bazy)

| ID     | Sprawdzane zachowanie                                                              | MongoDB    | Neo4j      |
|:-------|:-----------------------------------------------------------------------------------|:-----------|:-----------|
| API-01 | Odpowiedź łączy wyniki wielu zbiorów i podaje nazwę zbioru                         | zaliczony  | zaliczony  |
| API-02 | Zbiory bez uprawnień są pomijane                                                   | zaliczony  | zaliczony  |
| API-03 | Żądanie bez tokenu lub z błędnym tokenem jest odrzucane                            | zaliczony  | zaliczony  |
| API-04 | Niepoprawne parametry stronicowania dają kod 422                                   | zaliczony  | zaliczony  |
| API-05 | Znaki specjalne wyrażeń regularnych są traktowane dosłownie                        | zaliczony  | zaliczony  |
| API-06 | Strona poza zakresem jest pusta, ale zachowuje łączną liczbę trafień               | zaliczony  | zaliczony  |
| API-07 | Obie bazy zwracają te same encje dla tych samych danych                            | zaliczony  | zaliczony  |
| API-08 | Scenariusz i nagranie są wyszukiwane po właściwościach dodatkowych w obu bazach    | defekt D-4 | defekt D-4 |
| NEO-01 | Domyślnie aktywna jest baza MongoDB                                                | –          | zaliczony  |
| NEO-02 | Po przełączeniu na Neo4j dane pochodzą z backendu Neo4j                            | –          | zaliczony  |
| NEO-03 | Wybór bazy jest zachowywany po odświeżeniu strony                                  | –          | zaliczony  |
| NEO-04 | Przełączenie bazy czyści wybrany zbiór danych                                      | –          | zaliczony  |
| NEO-05 | Powrót na MongoDB przywraca zbiory z MongoDB                                       | –          | zaliczony  |
| NEO-06 | Zbiór utworzony w interfejsie trafia tylko do Neo4j i jest dostępny w wyszukiwarce | –          | zaliczony  |
| NEO-07 | Backend zgłasza gotowość i rodzaj bazy                                             | –          | zaliczony  |
| NEO-08 | Pełny cykl życia encji: activities                                                 | –          | zaliczony  |
| NEO-08 | Pełny cykl życia encji: channels                                                   | –          | zaliczony  |
| NEO-08 | Pełny cykl życia encji: experiments                                                | –          | zaliczony  |
| NEO-08 | Pełny cykl życia encji: participants                                               | –          | zaliczony  |
| NEO-09 | Encje są izolowane między zbiorami i użytkownikami                                 | –          | zaliczony  |
| NEO-10 | Usunięcie zbioru usuwa jego encje z wyników wyszukiwania                           | –          | zaliczony  |
| UI-01  | Wyszukiwanie w dwóch wybranych zbiorach zwraca wyniki z obu                        | zaliczony  | zaliczony  |
| UI-02  | Bez wyboru zbioru przeszukiwane są wszystkie dostępne zbiory                       | zaliczony  | zaliczony  |
| UI-03  | Wybór jednego zbioru ogranicza wyniki do tego zbioru                               | zaliczony  | zaliczony  |
| UI-04  | Filtr kolekcji ogranicza wyniki do wybranych kolekcji                              | zaliczony  | zaliczony  |
| UI-05  | Wyszukiwanie klawiszem Enter nie rozróżnia wielkości liter                         | zaliczony  | zaliczony  |
| UI-06  | Brak trafień wyświetla komunikat o pustym wyniku                                   | zaliczony  | zaliczony  |
| UI-07  | Stronicowanie zwraca rozłączne i kompletne strony wyników                          | zaliczony  | zaliczony  |
| UI-08  | Przycisk Reset Filters czyści filtry, frazę i wyniki                               | zaliczony  | zaliczony  |
| UI-09  | Fragment wyniku zawiera wyszukiwaną frazę                                          | zaliczony  | defekt D-3 |
| UI-10  | Wyszukiwanie z pustą frazą zwraca zawartość wybranego zbioru                       | defekt D-1 | defekt D-1 |
| UI-11  | Ikona przy wyniku otwiera istniejący widok kolekcji                                | defekt D-2 | defekt D-2 |

NEO-08 wykonano osobno dla czterech typów encji: eksperymentów, uczestników, czynności i kanałów. Dla kanałów nie sprawdzano usuwania, ponieważ API go nie udostępnia.

## Wykryte defekty

Tabela 2. Defekty wykryte w wydaniu 3.1

| ID   | Opis                                                                                                 | Testy   |
|:-----|:-----------------------------------------------------------------------------------------------------|:--------|
| D-1  | Pusta fraza: interfejs wysyła text=null, a model SearchIn wymaga napisu, więc API odpowiada 422      | UI-10   |
| D-2  | Ikona przy wyniku prowadzi do /datasets/:id/:collection, a router nie ma takiej trasy (pusta strona) | UI-11   |
| D-3  | Backend Neo4j zwraca we fragmencie nazwę encji zamiast dopasowanego tekstu                           | UI-09   |
| D-4  | MongoDB nie przeszukuje additional_properties nagrań i scenariuszy, a Neo4j tak – wyniki są różne    | API-08  |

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

Dla każdej konfiguracji wykonano 5 powtórzeń rozgrzewających i 50 mierzonych, łącznie 8 000 pomiarów. W każdym powtórzeniu kolejność fraz i baz była losowa, aby chwilowe obciążenie komputera rozkładało się równo. Program sprawdzał, czy liczba trafień jest stała, oraz czy jest jednakowa w obu bazach dla wszystkich zapytań na poziomie bazy i dla fraz F0–F3 na poziomie API.

Jako miarę główną przyjęto medianę, a dla najwolniejszych odpowiedzi 95. percentyl (p95). Iloraz median podano z 95-procentowym przedziałem ufności z metody bootstrap (5 000 prób). Istotność różnic oceniono testem Manna–Whitneya z poprawką Holma na poziomie 0,05. Średnie, odchylenia standardowe, wartości p i wielkość efektu (delta Cliffa) zawiera plik `tabele/statystyki-pelne.csv`.

## Środowisko

Tabela 3. Środowisko testowe

| Element | Wartość |
|:--|:--|
| Procesor | Intel(R) Core(TM) i5-6260U CPU @ 1.80GHz (4 wątki) |
| Pamięć RAM | 39,1 GiB |
| System | Linux 7.0.0-44-generic, kontenery Docker |
| MongoDB | 4.4.8, pamięć podręczna WiredTiger 19,0 GiB (wartość domyślna) |
| Neo4j | 5.11.0 (community), pamięć stron 512.00MiB, sterta o rozmiarze domyślnym |
| Backendy | FastAPI 0.94.1, jeden proces uvicorn na backend |
| Sterowniki | pymongo 4.3.3, neo4j 5.11.0 |

## Dane

Dane utworzono generatorami z repozytorium `devops` według szablonu DEAP. Identyfikator zbioru i ziarno generatora były takie same dla obu baz, a zgodność liczby encji sprawdzono po załadowaniu dla każdego typu. Łącznie MongoDB zawierało 1,39 mln dokumentów (103 MB na dysku), a Neo4j 1,62 mln węzłów (911 MB). Węzłów jest więcej, ponieważ część danych zagnieżdżonych w dokumentach MongoDB jest w Neo4j osobnymi węzłami.

Tabela 4. Rozmiar jednego zbioru w każdym profilu

| Profil   | Zbiory   | Czynności   | Uczestnicy   | Nagrania   | Przeszukiwane encje   | Wszystkie dokumenty   | Wszystkie węzły   |
|:---------|:---------|:------------|:-------------|:-----------|:----------------------|:----------------------|:------------------|
| small    | 1        | 20          | 10           | 120        | 180                   | 670                   | 962               |
| medium   | 1        | 200         | 50           | 2000       | 2280                  | 22330                 | 26782             |
| heavy    | 8        | 1000        | 100          | 9000       | 10130                 | 118230                | 138332            |
| extreme  | 1        | 2500        | 200          | 32000      | 34730                 | 418930                | 488132            |

Użyto pięciu fraz o różnej liczbie trafień. Fraza F4 występuje głównie w nagraniach i ujawnia różnicę zakresu wyszukiwania.

Tabela 5. Liczba trafień zwracanych przez API dla jednego zbioru `heavy`

| Fraza                  | API MongoDB   | API Neo4j   | Zgodność   |
|:-----------------------|:--------------|:------------|:-----------|
| F0 „brak-takiej-frazy” | 0             | 0           | tak        |
| F1 „(Block 15)”        | 1             | 1           | tak        |
| F2 „Participant_”      | 100           | 100         | tak        |
| F3 „session block”     | 1 000         | 1 000       | tak        |
| F4 „Clip_01_Joy”       | 167           | 1 968       | nie (D-4)  |

## Wyniki na poziomie API

![Rysunek 1. Czas odpowiedzi API w zależności od rozmiaru zbioru. Linia: mediana, pasmo: rozstęp międzykwartylowy](wykresy/api-skala.png)

![Rysunek 2. Czas odpowiedzi API w zależności od liczby zbiorów. Linia: mediana, pasmo: rozstęp międzykwartylowy](wykresy/api-liczba-zbiorow.png)

![Rysunek 3. Rozkład czasu odpowiedzi API dla ośmiu zbiorów `heavy`. Słupek i liczba: mediana, wąsy: 5. i 95. percentyl](wykresy/api-rozklad-8-zbiorow.png)

Tabela 6. Czas odpowiedzi API w zależności od rozmiaru zbioru

| Profil   | Fraza   | MongoDB: mediana [ms]   | MongoDB: p95 [ms]   | Neo4j: mediana [ms]   | Neo4j: p95 [ms]   | Neo4j / MongoDB [95% CI]   | Szybsza baza   |
|:---------|:--------|:------------------------|:--------------------|:----------------------|:------------------|:---------------------------|:---------------|
| small    | F0      | 40,6                    | 50,5                | 50,8                  | 60,2              | 1,25 [1,18; 1,32]          | MongoDB        |
| small    | F1      | 42,1                    | 47,3                | 53,0                  | 63,9              | 1,26 [1,22; 1,31]          | MongoDB        |
| small    | F2      | 42,0                    | 51,4                | 52,9                  | 74,7              | 1,26 [1,20; 1,34]          | MongoDB        |
| small    | F3      | 43,3                    | 57,5                | 55,6                  | 66,6              | 1,28 [1,22; 1,35]          | MongoDB        |
| small    | F4      | 41,9                    | 49,6                | 57,7                  | 70,9              | 1,38 [1,31; 1,44]          | MongoDB        |
| medium   | F0      | 39,8                    | 47,1                | 63,6                  | 81,5              | 1,60 [1,56; 1,66]          | MongoDB        |
| medium   | F1      | 40,1                    | 49,2                | 63,6                  | 72,3              | 1,59 [1,55; 1,63]          | MongoDB        |
| medium   | F2      | 42,6                    | 58,6                | 72,1                  | 83,2              | 1,69 [1,66; 1,72]          | MongoDB        |
| medium   | F3      | 51,3                    | 64,0                | 90,8                  | 108,2             | 1,77 [1,74; 1,79]          | MongoDB        |
| medium   | F4      | 41,9                    | 47,4                | 114,7                 | 139,2             | 2,74 [2,66; 2,85]          | MongoDB        |
| heavy    | F0      | 49,8                    | 55,0                | 124,6                 | 130,2             | 2,50 [2,47; 2,52]          | MongoDB        |
| heavy    | F1      | 49,3                    | 53,3                | 126,4                 | 138,4             | 2,57 [2,54; 2,59]          | MongoDB        |
| heavy    | F2      | 54,0                    | 59,4                | 141,5                 | 146,7             | 2,62 [2,60; 2,64]          | MongoDB        |
| heavy    | F3      | 100,6                   | 228,5               | 257,6                 | 268,5             | 2,56 [2,53; 2,60]          | MongoDB        |
| heavy    | F4      | 57,7                    | 63,3                | 339,6                 | 368,6             | 5,89 [5,85; 5,97]          | MongoDB        |
| extreme  | F0      | 77,0                    | 83,6                | 321,5                 | 332,4             | 4,17 [4,12; 4,21]          | MongoDB        |
| extreme  | F1      | 77,1                    | 82,9                | 327,0                 | 340,8             | 4,24 [4,21; 4,26]          | MongoDB        |
| extreme  | F2      | 86,8                    | 88,7                | 353,6                 | 362,1             | 4,07 [4,05; 4,11]          | MongoDB        |
| extreme  | F3      | 205,4                   | 428,2               | 655,0                 | 672,4             | 3,19 [3,16; 3,22]          | MongoDB        |
| extreme  | F4      | 95,3                    | 102,9               | 1 067,0               | 1 286,8           | 11,20 [11,09; 11,25]       | MongoDB        |

Tabela 7. Czas odpowiedzi API w zależności od liczby zbiorów `heavy`

| Zbiory   | Fraza   | MongoDB: mediana [ms]   | MongoDB: p95 [ms]   | Neo4j: mediana [ms]   | Neo4j: p95 [ms]   | Neo4j / MongoDB [95% CI]   | Szybsza baza   |
|:---------|:--------|:------------------------|:--------------------|:----------------------|:------------------|:---------------------------|:---------------|
| 1        | F0      | 48,2                    | 51,3                | 123,4                 | 126,8             | 2,56 [2,54; 2,58]          | MongoDB        |
| 1        | F1      | 48,6                    | 53,0                | 125,6                 | 128,5             | 2,59 [2,56; 2,61]          | MongoDB        |
| 1        | F2      | 53,2                    | 57,4                | 139,6                 | 148,5             | 2,62 [2,59; 2,65]          | MongoDB        |
| 1        | F3      | 98,5                    | 228,6               | 257,4                 | 266,0             | 2,61 [2,58; 2,63]          | MongoDB        |
| 1        | F4      | 56,7                    | 60,5                | 338,4                 | 359,1             | 5,97 [5,87; 6,03]          | MongoDB        |
| 2        | F0      | 69,2                    | 74,6                | 209,6                 | 219,3             | 3,03 [2,99; 3,05]          | MongoDB        |
| 2        | F1      | 70,6                    | 73,3                | 211,4                 | 216,6             | 2,99 [2,98; 3,03]          | MongoDB        |
| 2        | F2      | 78,5                    | 83,4                | 240,5                 | 247,6             | 3,06 [3,03; 3,09]          | MongoDB        |
| 2        | F3      | 169,7                   | 395,0               | 476,0                 | 504,4             | 2,80 [2,77; 2,83]          | MongoDB        |
| 2        | F4      | 85,6                    | 94,0                | 639,1                 | 710,9             | 7,47 [7,40; 7,51]          | MongoDB        |
| 4        | F0      | 112,3                   | 116,5               | 375,9                 | 381,4             | 3,35 [3,32; 3,37]          | MongoDB        |
| 4        | F1      | 111,8                   | 118,9               | 380,0                 | 392,9             | 3,40 [3,36; 3,43]          | MongoDB        |
| 4        | F2      | 129,8                   | 135,1               | 433,9                 | 446,9             | 3,34 [3,32; 3,35]          | MongoDB        |
| 4        | F3      | 313,4                   | 539,5               | 909,0                 | 933,3             | 2,90 [2,87; 2,93]          | MongoDB        |
| 4        | F4      | 144,6                   | 148,1               | 1 224,5               | 1 444,1           | 8,47 [8,41; 8,60]          | MongoDB        |
| 8        | F0      | 196,0                   | 201,0               | 709,3                 | 717,7             | 3,62 [3,60; 3,64]          | MongoDB        |
| 8        | F1      | 197,0                   | 203,2               | 715,8                 | 725,0             | 3,63 [3,61; 3,68]          | MongoDB        |
| 8        | F2      | 228,9                   | 235,5               | 823,5                 | 835,8             | 3,60 [3,57; 3,62]          | MongoDB        |
| 8        | F3      | 815,2                   | 835,4               | 1 773,0               | 1 996,3           | 2,17 [2,16; 2,92]          | MongoDB        |
| 8        | F4      | 261,5                   | 267,5               | 2 415,5               | 2 643,0           | 9,24 [9,16; 9,37]          | MongoDB        |

MongoDB było szybsze w każdej konfiguracji, a różnica rosła z rozmiarem danych. Dla frazy F0 w jednym zbiorze `small` mediany wyniosły 40,6 ms i 50,8 ms, a w zbiorze `extreme` 77,0 ms i 321,5 ms.

Stały koszt żądania, zmierzony dla pustej listy zbiorów, wyniósł 26,0 ms (MongoDB) i 26,5 ms (Neo4j). W zbiorze `small` stanowi on ponad połowę czasu odpowiedzi dla F0, co zmniejsza względną różnicę między bazami.

Największą różnicę widać dla F4, lecz tych wyników nie można porównywać wprost: Neo4j zwraca dla tej frazy znacznie więcej trafień (tabela 5).

Czasy MongoDB dla F3 mają rozkład dwumodalny. Widać to w dużej różnicy między medianą a p95 i w szerokim przedziale ufności dla ośmiu zbiorów. Przyczyny nie badano.

## Wyniki na poziomie bazy

![Rysunek 4. Czas równoważnych zapytań w zależności od rozmiaru zbioru. Linia: mediana, pasmo: rozstęp międzykwartylowy](wykresy/baza-skala.png)

![Rysunek 5. Czas równoważnych zapytań w zależności od liczby zbiorów. Linia: mediana, pasmo: rozstęp międzykwartylowy](wykresy/baza-liczba-zbiorow.png)

Tabela 8. Czas równoważnych zapytań w zależności od rozmiaru zbioru

| Profil   | Fraza   | MongoDB: mediana [ms]   | MongoDB: p95 [ms]   | Neo4j: mediana [ms]   | Neo4j: p95 [ms]   | Neo4j / MongoDB [95% CI]   | Szybsza baza   |
|:---------|:--------|:------------------------|:--------------------|:----------------------|:------------------|:---------------------------|:---------------|
| small    | F0      | 3,0                     | 4,0                 | 7,7                   | 10,9              | 2,60 [2,48; 2,74]          | MongoDB        |
| small    | F1      | 3,0                     | 3,8                 | 8,0                   | 11,5              | 2,64 [2,49; 2,81]          | MongoDB        |
| small    | F2      | 2,9                     | 4,3                 | 8,4                   | 12,1              | 2,93 [2,72; 3,15]          | MongoDB        |
| small    | F3      | 3,2                     | 4,5                 | 9,0                   | 11,5              | 2,77 [2,68; 2,94]          | MongoDB        |
| small    | F4      | 2,9                     | 3,8                 | 9,6                   | 14,1              | 3,28 [3,04; 3,47]          | MongoDB        |
| medium   | F0      | 7,4                     | 10,7                | 10,2                  | 13,1              | 1,37 [1,33; 1,40]          | MongoDB        |
| medium   | F1      | 7,5                     | 11,8                | 10,2                  | 12,8              | 1,37 [1,35; 1,41]          | MongoDB        |
| medium   | F2      | 7,8                     | 11,0                | 12,3                  | 14,9              | 1,58 [1,54; 1,64]          | MongoDB        |
| medium   | F3      | 11,2                    | 14,2                | 17,7                  | 22,9              | 1,58 [1,54; 1,64]          | MongoDB        |
| medium   | F4      | 8,4                     | 12,2                | 25,0                  | 32,9              | 3,00 [2,89; 3,12]          | MongoDB        |
| heavy    | F0      | 24,4                    | 26,0                | 21,1                  | 22,3              | 0,86 [0,85; 0,87]          | Neo4j          |
| heavy    | F1      | 24,3                    | 25,2                | 21,4                  | 25,6              | 0,88 [0,87; 0,90]          | Neo4j          |
| heavy    | F2      | 25,3                    | 27,1                | 24,9                  | 30,3              | 0,98 [0,97; 1,00]          | Neo4j          |
| heavy    | F3      | 39,1                    | 42,0                | 53,0                  | 58,9              | 1,36 [1,34; 1,38]          | MongoDB        |
| heavy    | F4      | 26,6                    | 32,8                | 82,5                  | 93,8              | 3,10 [3,05; 3,16]          | MongoDB        |
| extreme  | F0      | 75,3                    | 78,2                | 55,9                  | 57,7              | 0,74 [0,73; 0,75]          | Neo4j          |
| extreme  | F1      | 74,4                    | 77,2                | 56,0                  | 60,7              | 0,75 [0,74; 0,76]          | Neo4j          |
| extreme  | F2      | 78,7                    | 83,3                | 62,9                  | 65,5              | 0,80 [0,79; 0,81]          | Neo4j          |
| extreme  | F3      | 121,0                   | 136,4               | 136,6                 | 146,8             | 1,13 [1,12; 1,14]          | MongoDB        |
| extreme  | F4      | 80,2                    | 102,7               | 257,6                 | 274,1             | 3,21 [3,18; 3,29]          | MongoDB        |

Tabela 9. Czas równoważnych zapytań w zależności od liczby zbiorów `heavy`

| Zbiory   | Fraza   | MongoDB: mediana [ms]   | MongoDB: p95 [ms]   | Neo4j: mediana [ms]   | Neo4j: p95 [ms]   | Neo4j / MongoDB [95% CI]   | Szybsza baza   |
|:---------|:--------|:------------------------|:--------------------|:----------------------|:------------------|:---------------------------|:---------------|
| 1        | F0      | 24,1                    | 25,1                | 20,2                  | 25,6              | 0,84 [0,83; 0,85]          | Neo4j          |
| 1        | F1      | 24,1                    | 27,2                | 20,4                  | 27,2              | 0,85 [0,83; 0,86]          | Neo4j          |
| 1        | F2      | 25,4                    | 27,7                | 24,0                  | 31,9              | 0,94 [0,93; 0,97]          | Neo4j          |
| 1        | F3      | 38,6                    | 42,5                | 52,1                  | 57,1              | 1,35 [1,33; 1,37]          | MongoDB        |
| 1        | F4      | 26,4                    | 29,7                | 80,8                  | 95,7              | 3,06 [2,96; 3,12]          | MongoDB        |
| 2        | F0      | 48,1                    | 50,7                | 36,7                  | 38,9              | 0,76 [0,76; 0,77]          | Neo4j          |
| 2        | F1      | 48,3                    | 50,1                | 37,4                  | 42,1              | 0,77 [0,76; 0,79]          | Neo4j          |
| 2        | F2      | 50,2                    | 53,4                | 44,2                  | 46,0              | 0,88 [0,87; 0,89]          | Neo4j          |
| 2        | F3      | 76,9                    | 81,6                | 101,2                 | 105,4             | 1,32 [1,30; 1,33]          | MongoDB        |
| 2        | F4      | 52,5                    | 75,4                | 152,8                 | 165,1             | 2,91 [2,88; 2,98]          | MongoDB        |
| 4        | F0      | 96,8                    | 100,1               | 68,3                  | 71,0              | 0,71 [0,70; 0,71]          | Neo4j          |
| 4        | F1      | 96,5                    | 101,9               | 68,4                  | 70,9              | 0,71 [0,70; 0,72]          | Neo4j          |
| 4        | F2      | 100,4                   | 106,1               | 81,8                  | 85,6              | 0,81 [0,81; 0,82]          | Neo4j          |
| 4        | F3      | 153,9                   | 164,2               | 197,4                 | 217,9             | 1,28 [1,27; 1,29]          | MongoDB        |
| 4        | F4      | 105,4                   | 129,9               | 295,7                 | 324,3             | 2,81 [2,77; 2,89]          | MongoDB        |
| 8        | F0      | 192,8                   | 199,5               | 130,7                 | 133,4             | 0,68 [0,67; 0,68]          | Neo4j          |
| 8        | F1      | 192,9                   | 196,5               | 131,0                 | 133,4             | 0,68 [0,68; 0,68]          | Neo4j          |
| 8        | F2      | 201,4                   | 205,3               | 156,8                 | 168,5             | 0,78 [0,78; 0,78]          | Neo4j          |
| 8        | F3      | 308,9                   | 333,0               | 387,6                 | 407,2             | 1,25 [1,25; 1,26]          | MongoDB        |
| 8        | F4      | 211,2                   | 235,0               | 592,4                 | 625,6             | 2,81 [2,75; 2,85]          | MongoDB        |

Wynik zależy od rozmiaru danych i liczby trafień:

- **Małe zbiory (`small`, `medium`).** MongoDB jest szybsze dla wszystkich fraz, ale różnice są rzędu kilku milisekund, z wyjątkiem F4 w profilu `medium`.
- **Duże zbiory, mało trafień (F0–F2).** Neo4j jest szybszy, a przewaga rośnie z liczbą zbiorów. Dla F0 przejście z jednego do ośmiu zbiorów zwiększyło medianę MongoDB z 24,1 do 192,8 ms, a Neo4j z 20,2 do 130,7 ms. Każdy zbiór GRISERA jest w MongoDB osobną bazą i wymaga osobnych zapytań, podczas gdy w Neo4j jedno zapytanie na typ encji obejmuje wszystkie zbiory. Dla F2 w jednym zbiorze różnica jest mała i praktycznie bez znaczenia.
- **Duże zbiory, dużo trafień (F3, F4).** MongoDB jest szybsze. Dla F4 w ośmiu zbiorach (15 744 trafienia) mediany wyniosły 211,2 ms i 592,4 ms. Czas Neo4j rośnie wyraźnie z liczbą zwracanych wierszy, a czas MongoDB słabo.

Żadna z baz nie używa indeksu do dopasowania tekstu. MongoDB wykonuje pełny przegląd kolekcji (`COLLSCAN`): dla F4 sprawdziło 9 000 nagrań, aby zwrócić 1 800. Neo4j wybiera węzły zbioru przez indeks na `dataset_id` (`NodeIndexSeek`), a następnie sprawdza tekst każdego z nich. W obu przypadkach czas rośnie więc z rozmiarem zbioru także wtedy, gdy nie ma żadnych trafień.

## Wpływ sposobu zapisu warunku w Cypher

Aby wyjaśnić różnicę między poziomem API a poziomem bazy, porównano dwa warunki w Neo4j na tych samych nagraniach i dla frazy bez trafień. Pierwszy jest kopią warunku z `SearchServiceNeo4j` i przegląda wszystkie właściwości węzła. Drugi sprawdza tylko pole `additional_properties`.

Tabela 10. Mediana czasu zapytania w Neo4j dla dwóch wariantów warunku

| Profil   | Przeszukane nagrania   | Wszystkie właściwości (jak w API) [ms]   | Wskazane pole [ms]   | Iloraz   |
|:---------|:-----------------------|:-----------------------------------------|:---------------------|:---------|
| small    | 120                    | 2,6                                      | 1,6                  | 1,6      |
| medium   | 2 000                  | 17,7                                     | 4,2                  | 4,2      |
| heavy    | 9 000                  | 74,8                                     | 14,5                 | 5,2      |
| extreme  | 32 000                 | 261,1                                    | 47,8                 | 5,5      |

Warunek ogólny jest wolniejszy we wszystkich profilach, a w zbiorach `heavy` i `extreme` około pięciokrotnie. Różnica w API wynika więc w dużej mierze z implementacji zapytania. Warunki nie są w pełni równoważne: ogólny przeszukuje też identyfikatory i pozostałe właściwości.

## Współbieżność

![Rysunek 6. Przepustowość i mediana czasu odpowiedzi API w zależności od liczby równoczesnych klientów (jeden zbiór `medium`, fraza F2)](wykresy/api-wspolbieznosc.png)

Tabela 11. Wpływ liczby równoczesnych klientów

| Klienci   | MongoDB: żądania/s   | Neo4j: żądania/s   | MongoDB: mediana [ms]   | Neo4j: mediana [ms]   | MongoDB: p95 [ms]   | Neo4j: p95 [ms]   |
|:----------|:---------------------|:-------------------|:------------------------|:----------------------|:--------------------|:------------------|
| 1         | 25,0                 | 14,5               | 39,8                    | 68,4                  | 42,0                | 72,4              |
| 2         | 24,8                 | 14,5               | 79,3                    | 135,9                 | 100,3               | 144,6             |
| 4         | 25,4                 | 14,7               | 156,0                   | 271,5                 | 212,1               | 342,3             |
| 8         | 24,8                 | 14,8               | 329,8                   | 540,5                 | 417,3               | 791,5             |
| 16        | 25,0                 | 14,7               | 634,0                   | 1 077,0               | 916,1               | 1 349,0           |

Przepustowość nie rośnie z liczbą klientów: pozostaje na poziomie około 25,0 żądań/s dla MongoDB i 14,5 żądań/s dla Neo4j, a czas odpowiedzi rośnie proporcjonalnie do ich liczby. Żądania są zatem obsługiwane kolejno. Jest to zgodne z kodem: funkcja `search_text` jest zadeklarowana jako `async`, ale wykonuje blokujące wywołania sieciowe i bazodanowe w jedynym procesie serwera. Ograniczenie dotyczy warstwy API, a nie baz danych.

## Wpływ rozmiaru pamięci podręcznej

Ustawienia domyślne dają MongoDB 19,0 GiB pamięci podręcznej, a Neo4j tylko 512.00MiB, czyli mniej niż zajmuje jego magazyn. Sprawdzono więc, czy ta nierówność wpłynęła na wyniki. W dodatkowym pomiarze obu bazom ustawiono po 2 GiB, co wystarcza na cały magazyn Neo4j. Innych ustawień, w tym sterty Neo4j, nie zmieniano.

Dane załadowano raz, a następnie wykonano cztery bloki pomiarów w kolejności: domyślna, 2 GiB, 2 GiB, domyślna. Przed każdym blokiem uruchamiano ponownie bazy i backendy. Każdy blok obejmował wszystkie konfiguracje z tabel 6–9 po 25 powtórzeń, łącznie 16 000 pomiarów. Bloki o tych samych ustawieniach służą jako kontrola: różnica między nimi pokazuje, jak bardzo wyniki zmieniają się bez zmiany pamięci.

![Rysunek 7. Czas wyszukiwania w kolejnych blokach względem średniej z czterech bloków. Punkt: mediana z 40 konfiguracji, wąsy: rozstęp międzykwartylowy](wykresy/pamiec-podreczna.png)

Tabela 12. Iloraz median czasu wyszukiwania: mediana z 40 konfiguracji (najmniejsza–największa wartość). Wartość poniżej 1 oznacza krótszy czas w pierwszym z porównywanych wariantów

| Poziom   | Baza    | 2 GiB / domyślna   | Kontrola: domyślna, blok 4 / blok 1   | Kontrola: 2 GiB, blok 3 / blok 2   | 2 GiB / domyślna bez bloku 1   |
|:---------|:--------|:-------------------|:--------------------------------------|:-----------------------------------|:-------------------------------|
| API      | MongoDB | 0,98 (0,89–1,01)   | 0,96 (0,79–1,00)                      | 1,00 (0,95–1,03)                   | 1,00 (0,98–1,04)               |
| API      | Neo4j   | 0,97 (0,93–1,00)   | 0,97 (0,84–1,00)                      | 1,00 (0,95–1,02)                   | 0,99 (0,98–1,02)               |
| baza     | MongoDB | 1,00 (0,98–1,04)   | 1,00 (0,92–1,07)                      | 1,01 (0,98–1,05)                   | 1,01 (0,97–1,05)               |
| baza     | Neo4j   | 0,97 (0,93–1,04)   | 0,96 (0,91–1,05)                      | 1,00 (0,95–1,06)                   | 1,00 (0,95–1,03)               |

Przy 2 GiB czasy Neo4j były o około 3% krótsze, ale nie jest to skutek większej pamięci. Bloki 1 i 4 miały identyczne ustawienia, a różnią się o podobną wartość. Wolniejszy był pierwszy blok, a trzy pozostałe dały niemal takie same wyniki. Na poziomie API dotyczy to również MongoDB. Przyczyny wolniejszego pierwszego bloku nie badano. Po jego pominięciu typowa różnica między ustawieniami nie przekracza 1%.

Tabela 13. Mediana czasu wyszukiwania w ośmiu zbiorach `heavy` przy obu ustawieniach pamięci

| Poziom   | Fraza   | MongoDB, domyślna [ms]   | Neo4j, domyślna [ms]   | MongoDB, 2 GiB [ms]   | Neo4j, 2 GiB [ms]   | Neo4j / MongoDB, domyślna   | Neo4j / MongoDB, 2 GiB   |
|:---------|:--------|:-------------------------|:-----------------------|:----------------------|:--------------------|:----------------------------|:-------------------------|
| API      | F0      | 196,8                    | 755,2                  | 195,4                 | 721,1               | 3,84                        | 3,69                     |
| API      | F1      | 198,4                    | 754,6                  | 195,1                 | 729,4               | 3,80                        | 3,74                     |
| API      | F2      | 230,0                    | 866,4                  | 229,5                 | 838,5               | 3,77                        | 3,65                     |
| API      | F3      | 816,2                    | 1 818,3                | 808,1                 | 1 782,8             | 2,23                        | 2,21                     |
| API      | F4      | 263,6                    | 2 421,7                | 260,4                 | 2 402,5             | 9,19                        | 9,23                     |
| baza     | F0      | 191,2                    | 124,1                  | 191,2                 | 121,0               | 0,65                        | 0,63                     |
| baza     | F1      | 190,5                    | 125,7                  | 191,4                 | 121,1               | 0,66                        | 0,63                     |
| baza     | F2      | 199,1                    | 154,2                  | 199,2                 | 146,7               | 0,77                        | 0,74                     |
| baza     | F3      | 306,9                    | 387,2                  | 307,7                 | 378,2               | 1,26                        | 1,23                     |
| baza     | F4      | 209,3                    | 599,5                  | 211,8                 | 590,8               | 2,86                        | 2,79                     |

Brak wpływu wyjaśnia ilość danych potrzebnych do wyszukiwania. Od uruchomienia do końca bloku Neo4j odczytał najwyżej 167 MB, a pamięć podręczna MongoDB zajmowała po pomiarach 74 MB. Większość magazynu Neo4j nie bierze udziału w wyszukiwaniu, więc potrzebna część mieści się już w domyślnych 512 MiB.

Po wyrównaniu pamięci ta sama baza była szybsza w 79 z 80 konfiguracji. Wyjątkiem jest fraza F2 w jednym zbiorze `heavy` na poziomie bazy, gdzie obie bazy mają prawie równe czasy. Przepustowość również się nie zmieniła: 24,8 i 25,4 żądań/s dla MongoDB oraz 14,2 i 14,7 żądań/s dla Neo4j (odpowiednio ustawienia domyślne i 2 GiB).

# Ograniczenia

- Testy wykonano na jednym komputerze, na którym działały też klient pomiarowy i bezczynne środowisko deweloperskie. Wartości bezwzględne nie przenoszą się na środowisko produkcyjne.
- Dane są syntetyczne i powtarzalne, więc rozkład tekstu różni się od rzeczywistych zbiorów.
- Wpływ pamięci podręcznej sprawdzono tylko dla dwóch ustawień i danych, które w całości mieszczą się w pamięci komputera. Dla zbiorów większych od pamięci podręcznej wynik może być inny.
- Mierzono zapytania przy rozgrzanej pamięci podręcznej. Nie badano zimnego startu, zapisu ani indeksów pełnotekstowych.
- Badano wyłącznie wyszukiwanie tekstu. Nie obejmuje ono przechodzenia po relacjach, czyli typowego zastosowania baz grafowych.
- Użyto MongoDB 4.4.8, czyli wersji z systemu GRISERA. Nowsze wersje mogą działać inaczej.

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
./run-release-3.1-tests.sh performance --repetitions 50 --warmup 5 --concurrency-requests 96
./run-release-3.1-tests.sh cache --repetitions 25 --warmup 5 --concurrency-requests 48
./run-release-3.1-tests.sh report
./run-release-3.1-tests.sh down
```

Surowe pomiary znajdują się w katalogu `dane`, tabele w formacie CSV w katalogu `tabele`, a wykresy w formatach PNG (300 dpi) i PDF w katalogu `wykresy`.
