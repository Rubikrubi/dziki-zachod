# Odnogi i wyzwania w poziomach 33–60

**Uwaga: tabela zdradza, gdzie szukać nagród.** Współrzędne to kolumna i rząd od zera, zgodne z edytorem i JSON.

Cała kampania nadal ma 60 poziomów. Na planszach 33–60 są odnogi z grywalnymi nagrodami oraz 12 nowych sklepów. Zakup nie jest wymagany do przejścia głównego szlaku. Zostały drogowskazy głównej drabiny i proporczyki dalekich lądowań; usunięto tablice opisujące widoczną półkę, sprężynę, ruch kładki i oczywisty długi skok.

[Klatki z poziomu 33](screenshots/night-build/odnogi-33.jpg) · [Sklep i skarbiec na 41/45](screenshots/night-build/odnogi-41-45.jpg) · [Korony sekwoi i preria 47/60](screenshots/night-build/odnogi-47-60.jpg)

## Przegląd poziomów

| Plansza | Nowa odnoga lub wyzwanie | Nowy sklep (kol., rząd) |
| ---: | --- | --- |
| 33 | Leśna skrytka nad dawną ślepą drabiną przy kol. 85; druga półka przy górnej drabinie i osobna nagroda po odbiciu ze sprężyny. | (161, 12) |
| 34 | Alkowa nad drabiną przy kol. 85: znaleziony dynamit otwiera kruchą ścianę; po założeniu ładunku trzeba się cofnąć. | – |
| 35 | Ruchomy prom między wydmami; wyżej przy innej drabinie dodatkowe serce na półce. | – |
| 36 | Za górnym końcem drabiny trzeba ruszyć w lewo i przeskoczyć śnieżne półki, aby zdobyć diament i serce. | – |
| 37 | Pionowy podnośnik przenosi na górną półkę serwisową; sklep przed dalszym odcinkiem. | (160, 12) |
| 38 | Dojście po drabinie do sprężyny, odbicie do bardzo wysokiej skrytki; przy innej drabinie dodatkowy dynamit. | – |
| 39 | Osobna droga w lewo od pomostu z istniejącą nagrodą; za skokiem po sąsiedniej półce ukryto diament. | – |
| 40 | Trzy schodki zawieszone nad trasą prowadzą do skrzyni i gwiazdy wysoko w chmurach. | – |
| 41 | Sklep po pierwszych monetach; kupiony albo znaleziony dynamit otwiera fortowy skarbiec. Z alkowy można wrócić na grunt. | (24, 27) |
| 42 | Pionowy podnośnik i poziomy wózek to dwa różne etapy wejścia do skarbca fabryki. | – |
| 43 | Nad trzcinami jest ścieżka do diamentu; skrzynkę z monetami otwiera się uderzeniem od spodu. | – |
| 44 | Wąska lodowa półka, drabina i skok do kieszeni z diamentem oraz gwiazdą. | – |
| 45 | Drabina po murze prowadzi na strzeżony dach; po pokonaniu strażnika czeka skrzynia i diament. Sklep przed główną wspinaczką. | (139, 28) |
| 46 | Po wejściu na półkę w lewo można złapać ruchomy pomost do skrytki pocztowej. | – |
| 47 | Wspinaczka w koronach sekwoi: kilka półek na różnej wysokości prowadzi do gwiazdy i diamentu. | – |
| 48 | Dynamit odsłania grotę z dodatkową skrzynią. Sklep przed wejściem na odnogę. | (64, 28) |
| 49 | Sekwencja urwanych półek prowadzi do skrytki poza głównym szlakiem. | – |
| 50 | Wózek w śnieżnym odcinku daje dostęp do bocznej skrzyni; wyposażenie można kupić wcześniej. | (81, 27) |
| 51 | Dachy i komin prowadzą do górnej skrytki; sklep u podstawy odcinka. | (80, 27) |
| 52 | Odbicie ze sprężyny pozwala wejść na wysoką półkę kuźni i zdobyć gwiazdę. | – |
| 53 | Drabina łączy pomosty strażnicy; ponad dolną trasą można zdobyć dodatkową skrzynię. Sklep jest po drodze. | (79, 28) |
| 54 | Z drabiny przy kol. 84 można pójść w lewo po skalnych stopniach do skrzyni; sklep przed dalszą przeprawą. | (80, 28) |
| 55 | Niski stopień z monetą, drabina i skok na boczny filar z gwiazdą. | – |
| 56 | Zakup dynamitu przed wejściem na boczny pomost. Za kruchymi blokami prasy jest skrzynia i gwiazda. | (70, 28) |
| 57 | Ruchomy pomost nad bagnem łączy drabinę z odciętą półką. Na niej skrzynia i diament. | – |
| 58 | Skok na lodowy uskok i odbicie ze sprężyny; diament i gwiazda czekają przy wyższym brzegu. | – |
| 59 | Sklep przed górną przeprawą. Za kruchym wejściem w wieży są skrzynia i gwiazda. | (163, 12) |
| 60 | Szlak po górnym pomoście z ruchomą kładką prowadzi do skrzyni i gwiazdy; zejście po prawej przed finałowymi walkami. | (247, 11) |

## Zapis i sprawdzanie

- Nie zmieniono formatu zapisu. Stary zapis z ostatniego commita gałęzi przed przebudową (abf6c0b) zachowuje punkt odrodzenia, monety i zebrane wcześniej przedmioty, jeśli pozycja jest nadal bezpiecznym punktem odrodzenia. Inne nieznane wersje nadal uruchamiają bezpiecznie od startu planszy.
- Nowe odnogi są opcjonalne: przejście kampanii i złoto da się uzyskać bez ich odwiedzania. Nie zmieniano fizyki, kamery, wody, mgły ani map 1–32.
- Weryfikacja polega na wejściach pada lub klawiatury wykonywanych w rzeczywistej grze Pygame/SDL. To nie są testy z ludźmi. Kadry pochodzą z gry, nie z edytora ani z wizualizacji poziomów.
