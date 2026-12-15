# Nocna budowa: Dziki Zachód, poziomy 33–60

Gałąź: `night-build-60-poziomow`. Wersja bazowa: `f6d50bc75de7699eca58905c3ab9bc33a6bf33fb`.

## Audyt i decyzje

1. **Stan bazowy: 32 poziomy.** `levels.py` podmienia pierwsze 10 na pliki kampanii, a następnie dodaje plansze z `custom_levels/` według nazw. Dodałem wyłącznie nowe pliki JSON w formacie 1, numerowane 33–60. Żaden stary plik mapy nie został nadpisany.
2. **Fizyka bez zmian.** Kafle 64 px, bieg 270 px/s, skok zaczyna się od −720 px/s, wybicie sprężyną od −980 px/s. Grawitacja to 900 px/s², z dodatkowym 700 px/s² przy opadaniu. Pomiar na równej podłodze przy rozpędzeniu i trzymaniu skoku: 288 px w górę, 410 px w bok, 1,517 s do lądowania na tej samej wysokości. Przytrzymanie skoku, zawis, kolizje narożników i platformy ruchome mają wpływ na faktyczny zasięg, dlatego skoków nie zatwierdzałem samym wzorem. Świadectwo przejścia wykorzystuje wejścia gracza i zwykłą sesję z włączonymi kolizjami, walką i punktacją.
3. **Układ.** Każda plansza ma dolny szlak do przeprawy, górne lądowiska, punkty kontrolne i flagę. Dwa odcinki dają czas przejścia ponad minutę bez sztucznego zatrzymywania gracza. Po pierwszych próbach skróciłem trudne podejścia i dodałem krótkie półki ułatwiające wyjście z szybu. Pod niebezpiecznymi szczelinami jest istniejąca obsługa obrażeń i powrotu do punktu kontrolnego. Dodałem drogowskazy: na dole idź w lewo, po drabinie obierz górny szlak w prawo. Wskaźnik mety nadal mierzy odległość poziomą, więc na dolnym szlaku kieruj się znakami.
4. **Różnorodność i trudność.** 14 motywów po dwa wystąpienia, 28 oddzielnych teł i palet. Wszystkie mapy mają co najmniej trzy działające rodzaje platform i dwa typy wroga. Półki, ruchome podesty, drabiny, sprężyny, wąskie lądowiska i rozpadliny są rozstawione w różnych sekwencjach. Nie dodawałem mechanik czasowych, śliskości, pękających podestów ani nowych przeciwników. Poziomy 41–50 i 51–60 mają dłuższe rozpadliny i mniej marginesu na lądowaniu; najwyższa grupa ma też więcej przeciwników i wyższe mnożniki ich prędkości.
5. **Skarby i medale.** Moneta daje 10 pkt; klejnot co najmniej 50 pkt, zależnie od monet; gwiazda szeryfa 100 pkt i istniejące 8 s ochrony. Serca, skrzynie i bloki monet działają po staremu. Każda nowa mapa ma sprawdzony dodatkowy skarb na górnej półce. Złoty medal na dłuższych mapach byłby poza zasięgiem zwykłej trasy przy starym limicie, więc dodałem boczne przeprawy z drabiną. Każdą z nich sprawdziłem do złotego medalu bez zmiany zasad.
6. **Brak zmian w silniku.** Nie zmieniałem sterowania, balansu globalnego, fizyki, menu, rozdzielczości, zapisu ani zależności gry. Menu nadal odblokowuje plansze zgodnie z postępem; do szybkiego testu dowolnej planszy można użyć `python main.py --level 60`. Zmiany są tylko na gałęzi nocnej, bez scalania z `main`.

## Testy i ograniczenia

- **Pełny zestaw na gałęzi nocnej:** 254 testy i 99 podtestów zaliczone (Python 3.12.16, pygame-ce 2.5.8, SDL bez okna).

- **28/28 nowych plansz:** prawidłowy format, start/meta/checkpointy, przeciwnicy nie osadzeni w ścianach, przejście z walką, dodatkowy skarb i ponad 7 200 kroków symulacji SDL na planszę. Gra rysowała klatkę co sekundę symulacji. Podstawowe trasy zajęły **78–96 s**, alternatywne do złota **29–49 s**. Czasy są z automatycznej gry na ustawieniu Normalny, nie z pomiaru u ludzi.
- **Przed zmianami:** istniejący zestaw przeszedł: 196 testów i 71 podtestów. Oryginalne 32 pliki plansz oraz ich kod ładowania są bez zmian. Na nowej gałęzi 160 testów niezwiązanych z planerem tras przeszło (99 podtestów). Dotychczasowy planer zostawiłem dla wszystkich starych map; nocna trasa najpierw odchodzi od mety, dlatego nową paczkę sprawdza osobny test rzeczywistymi wejściami zamiast powtarzać szukanie tą heurystyką. Próbne wyszukanie trasy starym planerem na poziomie 33 także zakończyło się pomyślnie, lecz trwało ponad 5 minut dla jednej mapy.
- **Uruchomienie:** rzeczywiste `python main.py` pozostało uruchomione do kontrolowanego limitu czasu w SDL bez okna. W trybie SDL tak samo uruchamia się `python main.py --level 60`. Sprawdziłem wybór 1–60 i uruchomienie poziomu 60 przez istniejące menu na tymczasowym profilu. Na tymczasowym zapisie sprawdziłem też przejścia 32 → 33, 59 → 60 i ekran zakończenia po 60. Nie wykonywałem osobnego testu na fizycznym komputerze z Windows.
- **Do ewentualnego dostrojenia:** czasy pierwszych przejść i dobór trudności na podstawie prób z ludźmi, szczególnie na planszach 51–60. Nie jest to brakujący poziom ani niezaliczony test.

## Odtworzenie

```sh
python -m pip install -r requirements.txt
python main.py
python main.py --level 60
python -m pytest -q tests/test_night_levels.py
```

[Lista 1–60](POZIOMY.md) · [Zrzut 33](screenshots/night-build/poziom-33.jpg) · [Zrzut 45](screenshots/night-build/poziom-45.jpg) · [Zrzut 60](screenshots/night-build/poziom-60.jpg)

## Dopracowanie teł 33–60

- Każda z 28 plansz otrzymała osobną, wygenerowaną ilustrację (1376 × 768 px). Odniesieniem były malowane tła wcześniejszych plansz: ciepłe światło, faktura drewna i skał, miękkie plany w oddali. Motyw wynika z nazwy, np. zegar w Topieli Zegarmistrza, chorągiewka w Twierdzy Czarnego Kurka i wiatrak na prerii ostatniego poziomu.
- Nowe panoramy zastępują geometryczne tła i nie zawierają niebieskich pionowych pasów. Gra nadal używa dotychczasowego przewijania i lustrzanego łączenia panoram; test sprawdza całą wysokość obu łączeń oraz rzeczywiste wczytanie ilustracji bez użycia tła zastępczego.
- Tła zapisano w JPEG, żeby ograniczyć rozmiar gry. W plikach plansz zmieniono wyłącznie ścieżki do teł. Układy, fizyka, menu, zapis oraz tła poziomów 1–32 pozostały bez zmian. Poprzednie pliki PNG poziomów 33–60 zachowano, ale plansze ich już nie używają.
- [Galeria wszystkich 28 teł](screenshots/night-build/tla-33-60.jpg) · [Kadr z poziomu 33](screenshots/night-build/poziom-33.jpg) · [Kadr z poziomu 45](screenshots/night-build/poziom-45.jpg) · [Kadr z poziomu 60](screenshots/night-build/poziom-60.jpg)
- Po zmianie: 282 testy i 99 podtestów zaliczone w SDL bez okna. Test tras i renderowania przeszedł dla wszystkich 28 plansz. Osobno uruchomiono `python main.py --level 33` i `python main.py --level 60`.

## Usunięcie pionowych pasów

Niebieskie pasy nie pochodziły z panoram. Gdy pułapka wodna znajdowała się nad kamerą lub w jej kadrze, rysowanie wody zamalowywało całe kolumny aż do dołu okna. Teraz woda ma tylko animowany grzbiet fali i krótką półprzezroczystą poświatę na wysokości pułapki. Pod spodem pozostaje istniejące tło. Kolizje, obrażenia i układy plansz są bez zmian.

Dodano porównanie pikseli dla wszystkich 60 plansz oraz test przypadku, w którym pułapka jest nad ekranem. [Porównanie przed/po w Mglistym Lesie](screenshots/night-build/poziom-33-pasy-przed-po.jpg).

## Pełna woda i trasa z prawej do lewej

- Na wszystkich 60 planszach woda jest nieprzezroczysta, niebieska i falująca. Wypełnienie kończy się na dole kafla z wodą; nie zasłania panoramy poniżej. Kolizje i obrażenia pozostają bez zmian.
- Przełożyłem dolny odcinek poziomów 33–60 na prawo, a górny odbiłem i połączyłem z dolnym drabiną w środku. W obu odcinkach droga do mety prowadzi w lewo. Przeniosłem razem z trasą przeciwników, skarby, punkty kontrolne i oznaczenia. Poszerzenie plansz z 156 do 305 pól pozwoliło zachować długość i przeszkody z obu części.
- Dotychczasowy skrót znika, bo odcinki nie leżą już jeden nad drugim. Złoto wciąż da się zdobyć na każdej planszy zgodnie z istniejącą regułą zależną od szerokości mapy. Czasy po przebudowie są w [POZIOMY.md](POZIOMY.md).
- Stary punkt kontrolny poziomu 33–60 nie pasuje do nowego układu. Istniejący mechanizm wersjonowania zapisu wznawia taką planszę od nowego startu bez utraty monet; nie zmienia formatu zapisu.


## Korekta kierunku: od lewej do prawej

Poziomy 33–60 odbito w poziomie razem z drogowskazami, przeciwnikami, skarbami i punktami kontrolnymi. Oba odcinki prowadzą teraz w prawo; droga dalej wiedzie przez drabinę pośrodku. Układ poziomów 1–32 i rysowanie wody bez zmian. Punkty kontrolne z poprzedniego układu zgodnie z dotychczasową regułą cofają gracza do nowego startu bez utraty monet.

[Zobacz aktualny start i wodę na poziomie 33](screenshots/night-build/start-i-woda.jpg).

## Filtr mgły na poziomach 33–60

Włączono dodatkową półprzezroczystą mgłę na wszystkich 28 nowych planszach. Filtr zmiękcza panoramę, a nad nią nadal przesuwają się istniejące smugi. Teren, woda, postacie i interfejs rysują się przed mgłą. Poziomy 1–32, kierunek przejścia i zapisy są bez zmian.

[Zobacz porównanie filtra i kadry poziomów 33, 45 i 60](screenshots/night-build/filtr-mgly.jpg).

## Woda w całej przepaści na poziomach 33–60

Woda na 28 nowych planszach nie jest już rysowana osobno w polach oznaczonych jako pułapka. Jedna falująca tafla rozciąga się od brzegu do brzegu, tuż pod niższym brzegiem. Nieprzezroczysta woda sięga dna każdej z 392 przepaści, także komórek sąsiadujących z dawnym oznaczeniem pułapki. Na głębszym odcinku dnem jest skalna posadzka; w otworach drabin narysowano kratę odpływu. Na dolnym odcinku dno wypada na dolnej krawędzi mapy. Efekt nie wychodzi poza nieckę. Układ plansz, kolizje, obrażenia, mgła i poziomy 1–32 pozostały bez zmian.

[Porównaj przed i po na poziomach 33 i 34](screenshots/night-build/przepasci-przed-po.jpg).

## Korekta poziomu wody przy nierównych brzegach

Poprzednia poprawka objęła szerokość i dno, ale w 224 przepaściach z nierównymi brzegami zatrzymywała taflę przy niższym. W dolnym odcinku były miejsca, w których górna połowa pozostawała sucha (m.in. poziom 33, kolumny 108–110). Obecnie gra znajduje brzegi i posadzki bezpośrednio w mapie, niezależnie od metadanych trasy. Woda sięga wyższego brzegu, a przy niższym biegnie animowana kaskada. Efekt pozostaje wewnątrz przepaści i nie zmienia kolizji ani obrażeń. Test obejmuje również mapę bez metadanych trasy.

[Porównaj wyższe i niższe brzegi przed i po zmianie](screenshots/night-build/poziom-wody-przed-po.jpg).

## Tafla bez wiszącej krawędzi

Na poziomach 33–60 tafla biegnie od ściany do ściany tuż pod niższym brzegiem. Usunięto kaskadę, która maskowała pionową, wiszącą krawędź. Wyższa ściana nad taflą pozostaje sucha, a pod taflą nieprzezroczysta woda nadal sięga dna. Test pikseli sprawdza każdą z 392 niecek, oba kierunki różnicy wysokości oraz wiele faz animacji. Nie zmieniono plansz, kolizji ani obrażeń.

[Zobacz porównanie obu układów brzegów na poziomie 33](screenshots/night-build/tafla-przy-nizszym-brzegu.jpg).

## Dopracowanie czytelności poziomów 33–60

- Zbadano 392 przeprawy w klatkach normalnej kamery, zaczynając od 33, 45 i 60. Stabilne lądowania mieściły się w sprawdzonych kadrach. Problemem była czytelność miejsca lądowania na tle i przejście przy środkowej drabinie, gdzie HUD nadal wskazuje w prawo. Dodano 28 tablic przed główną drabiną i 49 proporczyków przy długich lub wysokich przeskokach.
- Dodatkowe wskazówki pokazują opcjonalną półkę i sprężynę na 33, pionową i poziomą kładkę na 45 oraz drugi brzeg długiego skoku na 60. Kolizje, mechanika, geometria terenu, ułożenie skarbów, kierunek, mgła oraz woda pozostały bez zmian. Wykorzystano styl istniejących drewnianych tablic.
- Plansze 1–32 są bez zmian. Na 26 planszach pliki różnią się od bazy wyłącznie warstwą oznaczeń i zachowują poprzednie checkpointy. Na 40 i 54 przeniesiono trzy checkpointy spod półek za miejsce lądowania. Wszystkie trzy aktywowały się podczas powtórnego przejścia. Stary checkpoint na 40 i 54 cofa gracza do startu planszy i zachowuje monety; nowy checkpoint wznawia w swoim miejscu. Format zapisu nie zmienił się. Każda zmieniona plansza została ponownie przejrzana i pokonana od startu do mety na prawdziwej logice gry.
- [Audyt wszystkich poziomów, lokalizacje, ograniczenia i scenariusz prób z ludźmi](AUDYT_SKOKOW.md). [Przed i po: 33](screenshots/night-build/dopracowanie-33-przed-po.jpg), [45](screenshots/night-build/dopracowanie-45-przed-po.jpg), [60](screenshots/night-build/dopracowanie-60-przed-po.jpg). Kadry parami pochodzą z identycznego stanu gry z oznaczeniami lub bez. Nie testowano z ludźmi ani na fizycznym Windowsie.

Testy powtórzenia:
```sh
python main.py
python -m pytest -q tests/test_night_levels.py tests/test_route_hints.py
python -m pytest -q tests/test_campaign_routes.py tests/test_camera.py tests/test_water_rendering.py tests/test_fog_rendering.py tests/test_persistence.py
```

## Odnogi, skarby i sklepy na 33–60

Pozostało dokładnie 60 plansz. Dopracowane poziomy 33–60 mają grywalne opcjonalne odnogi, nie tylko tablice: skrytki za kruchą ścianą, półki dostępne ze sprężyny, ruchome podnośniki, odnogi po dachach albo przez kolejne drabiny. Na 33 drabina przy kolumnie 85 prowadzi teraz do skrytki, a sprężyna do drugiej, wyższej nagrody. Usunięto oczywiste opisy mechanik. Pozostawiono wskazanie drogi przy głównej drabinie i proporczyki dalekich lądowań.

Dodano 12 sklepów w miejscach, w których warto uzupełnić zapasy przed przeszkodą albo zaopatrzyć się w dynamit do opcjonalnego skarbca. Zakup nie blokuje przejścia głównego szlaku. Nie zmieniono plansz 1–32, fizyki skoku, kamery, wody, mgły, kierunku gry ani bieżących checkpointów. Zweryfikowany zapis z poprzedniego commita gałęzi zachowuje punkt odrodzenia i zebrane wcześniej przedmioty bez zmiany formatu pliku. Z nieznanej wersji układu gra nadal wraca na start planszy, zachowując monety.

[Lista odnóg i sklepów, dokładne lokalizacje i kadry z gry](ODNOGI.md). Przejścia sprawdzono automatycznymi wejściami w prawdziwej grze, bez zmieniania kolizji ani teleportowania postaci. Nie było testów z ludźmi.

## Naprawa ślepych drabin na poziomach 33–60

Przejrzano 107 odcinków drabin. Usunięto 10 ślepych wejść, w tym dolną drabinę w kol. 86 na poziomie 41. Do 28 drabin nad wodą przypisano dostępną półkę z nagrodą; rzędy szczebli wystające głęboko pod taflę usunięto, a otwory w dnie zamknięto. Przy 7 istniejących pustych półkach dodano skrzynie. Na 41 górna drabina w kol. 190 prowadzi do skrzyni, a odnoga ze skarbcem przy kol. 26 pozostała dostępna.

[Pełny audyt wszystkich plansz i sposób sprawdzenia](DRABINY.md) · [Porównanie przed/po na poziomie 41](screenshots/night-build/drabiny-41-przed-po.jpg). Gra nadal ma 60 plansz. Nie zmieniono fizyki, kamery, położenia checkpointów, oprawy mgły ani tafli wody. Sprawdzono kontynuację ze starszych checkpointów na tej gałęzi.

## Ten sam filtr panoramy na poziomach 1–60

Na poziomach 33–60 zastąpiono osobną szarą poświatę tym samym
pastelowym filtrem, którego używają wcześniejsze plansze. Barwa filtra
odpowiada motywowi panoramy, a nad tłem przesuwają się te same smugi mgły.
Filtr nie jest nakładany ponownie na tło, które ma już własną pastelową
barwę. Nie zmieniono plansz 1–32, terenu, wody, postaci ani zapisu.

Testy sprawdzają rzeczywiste piksele pełnej klatki gry oraz identyczną
obróbkę panoramy na wszystkich 28 planszach. Klatki przed i po porównano
w trzech pozycjach kamery na każdej planszy 33–60.
Testy regresji: 189 zaliczonych oraz 6 podtestów.
[Porównanie przed/po na poziomach 33, 45 i 60](screenshots/night-build/mgla-porownanie.jpg).

## Różnorodne drogi i ukryte komnaty 33–60

Przebudowano wszystkie 28 plansz bez dodawania pozycji do kampanii.
Nowe drogi zmieniają rytm gry: pomosty w koronach drzew, skarbce z
osobnym wyjściem, transport w kopalni i fabryce, kolejowy wiadukt, dolna
grobla poza głównym szybem, dachy oraz opcjonalne pojedynki z kapitanami.
Dodano 25 ruchomych platform, 4 sprężyny, 9 skrzyń, 30 monet i drugi
punkt dostępu na 57. Stare mapy 1–32, sterowanie, fizyka i format zapisu
nie zmieniły się. Przed dodaniem zgodności zapisów sprawdzono dokładne
wersje plansz, zachowanie dawnych obiektów i bezpieczne powierzchnie przy
checkpointach. Poziomy nadal prowadzą od lewej do prawej.

[Opis każdej planszy, testy i kadry](TRASY_33_60.md).

## Dopracowanie Muse (gałąź muse-improvements)

Audyt kodu, naprawy błędów i optymalizacje bez zmiany koncepcji, fizyki
ani formatu zapisu:

- **Rozgrywka:** coyote time nie działa już po sprężynie, nadepnięciu wroga
  ani odrzucie po trafieniu (skok nie nadpisuje wybicia); trafienie zrzuca
  gracza z drabiny, a tarcza daje odrzut jak Gwiazda Szeryfa; wrogowie mają
  kolizję sufitową (skorpion nie przeskakuje przez półki); pocisk nie trafia
  wroga za plecami gracza; strzał z drabiny zachowuje kierunek wejścia;
  typy wrogów `sidewinder`/`coyote` mają wymiary (wcześniej `KeyError`);
  krater powstaje po zniszczeniu ścian i tylko na stałym podłożu.
- **Menu i interfejs:** dialogi nowej gry i wyjścia startują z fokusem na
  bezpiecznej opcji (Enter nie kasuje postępu; strzałki/Tab przełączają,
  T potwierdza); przytrzymane klawisze nawigacji powtarzają ruch w menu;
  hover w opcjach ustawia fokus (jeden podświetlony wiersz) i pokazuje
  chevrony A/D; suwak głośności zapisuje dopiero po puszczeniu myszy;
  wybór poziomu: Home/End i akumulacja delty kółka (touchpad nie przeskakuje
  stron); alarm w HUD ma pierwszeństwo przed Gwiazdą.
- **Grafika i efekty:** krater otwiera się animacją ~180 ms; układ sylwetek
  pierwszego planu jest deterministyczny między uruchomieniami; długie słowa
  w napisach łamią się zamiast wychodzić poza kartę.
- **Wydajność:** cache kafelków wyboru poziomu (ekran 6,9 → 1,3 ms/klatkę
  w pomiarze headless), współdzielona nakładka błysków/fade zamiast alokacji
  1280×720 co klatkę, kurz rysowany cache'owanymi kropkami bez warstwy
  pełnoekranowej, cache pierścieni/połysków/błysku lufy, culling efektów
  poza kadrem. Klatka gry w pomiarze headless: ok. 6,0 → 5,5 ms (poziom 1)
  i 6,2 → 5,5 ms (poziom 33).
- **Zapis:** limit rozmiaru pliku (4 MiB) i długości list checkpointu,
  pusty dokument `{}` sięga po kopię zapasową, sanitizacja także przy
  zapisie bez baseline.
- **Testy:** dodano `tests/test_muse_improvements.py` (23 testy regresji).
  Stan bazowy przed zmianami: 708 testów i 99 podtestów zaliczonych.
