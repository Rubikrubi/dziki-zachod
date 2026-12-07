# Audyt drabin na poziomach 33–60

Zinwentaryzowano **107 drabin** (ciągłych pionowych odcinków). Usunięto **10** ślepych drabin bez półki, skarbu ani dalszej drogi. **28** wysokich drabin nad wodą kończy się teraz przy brzegu zamiast schodzić bez celu w wodę do kraty. Ich górne końce prowadzą do półek i nagród: 26 skrzyń dodano przy nowych bądź istniejących podestach, a na 35 i 60 wykorzystano wcześniej dostępne cele. Dodatkowe **7** pustych podestów przy krótszych drabinach dostało skrzynię. Zostało **97** odcinków, w tym 28 drabin głównego szlaku i zachowane drabiny odnóg.

**Poziom 41:** usunięto dolną, ślepą drabinę w kolumnie 86. Górna w kolumnie 190 prowadzi do skrzyni w (191, 5). Zachowano drabinę do skarbca otwieranego dynamitem (kol. 26). [Przed i po w tym samym ujęciu](screenshots/night-build/drabiny-41-przed-po.jpg) · [Otwarta skrzynia podczas próby w grze](screenshots/night-build/drabiny-41-nagroda.jpg).

Współrzędne liczone od zera. Wszędzie zachowano główną drabinę w kolumnie 152. „Sąsiednia półka” oznacza, że drabina jest częścią większej odnogi, a nie że tylko na niej kładziono nagrodę.

| Plansza | Drabina nad przepaścią: kol. → cel | Krótkie drabiny: kolumny | Pozostałe drabiny odnóg: kolumny | Usunięto: kol. |
| ---: | --- | --- | --- | ---: |
| 33 | 219 → skrzynia (217, 6) | 238 | 85 | – |
| 34 | 219 → skrzynia (221, 6) | 203 | 85 | – |
| 35 | 232 → serce (229, 9) | – | 72 | – |
| 36 | 220 → skrzynia (218, 8) | 174 | 84 | – |
| 37 | 220 → skrzynia (222, 4) | 237 | 84 | – |
| 38 | 218 → skrzynia (220, 10) | 254 | 86 | – |
| 39 | 252 → skrzynia (250, 9) | 190 | 52 | – |
| 40 | 218 → skrzynia (220, 8) | – | – | 86 |
| 41 | 218 → skrzynia (220, 4) | 190 | 26 | 86 |
| 42 | 219 → skrzynia (217, 8) | 238 | – | 85 |
| 43 | 219 → skrzynia (221, 10) | – | – | 85 |
| 44 | 220 → skrzynia (222, 8) | 255 | 64 | 84 |
| 45 | 218 → skrzynia (216, 4) | – | 175 | 86 |
| 46 | 220 → skrzynia (222, 8) | – | 84 | – |
| 47 | 217 → skrzynia (219, 7) | 239 | 87 | – |
| 48 | 236 → skrzynia (234, 8) | 240 | 68 | – |
| 49 | 218 → skrzynia (220, 8) | – | 86 | – |
| 50 | 220 → skrzynia (222, 5) | 189 | 84 | – |
| 51 | 218 → skrzynia (216, 5) | 221 | 86 | – |
| 52 | 218 → skrzynia (220, 6) | – | 86 | – |
| 53 | 232 → skrzynia (234, 8) | 256 | 72, 81 | – |
| 54 | 220 → skrzynia (218, 8) | 270 | 84 | – |
| 55 | 220 → skrzynia (222, 5) | – | 19 | 84 |
| 56 | 220 → skrzynia (222, 7) | 238 | 84 | – |
| 57 | 220 → skrzynia (218, 11) | – | 84 | – |
| 58 | 220 → skrzynia (222, 7) | 270 | – | 84 |
| 59 | 218 → skrzynia (220, 4) | – | 175 | 86 |
| 60 | 220 → wyższa półka, następnie moneta (228, 5) | – | – | 84 |

## Sprawdzenie i zapis

- Do 45 drabin nad przepaściami i przy krótkich półkach wykonano odtworzenie w Pygame od bezpiecznego miejsca na mapie. W trakcie odtworzenia działały zwykłe wejścia pada, chwyt, skok z drabiny i kolizje; pozycja nie była nadpisywana. Osobne testy zaczynają od normalnego startu i przechodzą wszystkie 28 głównych tras, sprawdzają złoto oraz wcześniejsze odnogi.
- Nie zmieniono zasad skoku, kamery, sterowania, starych map ani położenia sklepów i checkpointów. Dna dawnych kratek pod drabinami są teraz skalne. Sprawdzono szerokość i nieprzezroczystość wody w 392 nieckach, w tym poziom tafli przy niższym brzegu.
- Checkpointy w obu sprawdzonych wcześniejszych wersjach gałęzi zachowują bezpieczne miejsce startu, monety i zebrane wcześniej przedmioty. Nie zmieniono formatu zapisu ani zachowania dla nieznanych wersji mapy.
