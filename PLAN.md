# Dziki Zachód: plan dopracowania grywalności

**Etap 1: audyt, 7 grudnia 2026.** Punkt odniesienia: publiczny stan `main`, commit [`c9ef7db`](https://github.com/Rubikrubi/dziki-zachod/commit/c9ef7db6e367a3a5d0d5b0b19a5259bb54b44448). Osobnej [zmiany mgły](https://github.com/Rubikrubi/dziki-zachod/commit/cda3f6621ac0a88a4087db6453aa0d2fd5c66aae) z `dopracowanie-33-60` nie włączam do tego audytu. Nie zmieniam kodu gry, plansz, zapisów ani publikacji. Poniżej rozdzielam **wynik testu lub pomiaru**, **obserwację w przeglądarce** i **wnioski z kodu**. To nie jest playtest z ludźmi.

**Werdykt:** nie przepisywać ruchu ani silnika. Gra już wybacza spóźnione skoki; największy zwrot dadzą jasne ostrzeżenia, szybka kolejna próba i porównywalny rekord. Na wejściu do gry przeglądarkowej wąskim gardłem jest też ciężka paczka. Nie dodawać kolejnych plansz ani efektów, dopóki pierwsze minuty nie zachęcają do „jeszcze jednej próby”.

## 1. Czucie postaci

- **Jest:** coyote time 100 ms i bufor skoku 130 ms; krótki/długi skok, łagodniejsza grawitacja u szczytu, korekta rogu sufitu do 12 px i pomoc przy krawędzi do 10 px. Zawracanie na ziemi hamuje 1,6× mocniej niż zwykłe przyspieszenie. Kamera ma wyprzedzenie do 92 px, martwą strefę pionową, podgląd w dół na postoju i wyprzedzenie przy upadku. Testy już obejmują m.in. rogi, półki, zawracanie i kamerę. W publicznej grze ruch i skok zadziałały na planszy 1.
- **Słabe / do sprawdzenia:** wejście na drabinę, krótki skok i zejście przez półkę współdzielą część wejść; to tam szukałbym wrażenia „gra nie zrozumiała zamiaru”. Wartości tłumaczą zachowanie, nie dowodzą, że sterowanie jest przyjemne. Nie zwiększać z góry zasięgu: ciasne skoki 33–60 mają już zweryfikowane trasy.
- **Brakuje:** małej tabeli strojenia przy kodzie, z jednostkami i konsekwencją każdej zmiany. Zebrać parametry ruchu i tolerancji z `player.py`, kamerę z `camera.py` i odpowiednie progi kolizji z `session_physics.py` w sekcjach `tuning.py`. Pierwszy commit wyłącznie przenosi wartości, bez zmiany zachowania. Nie mieszać do niego efektów ani balansu ekonomii.

## 2. Uczciwość

- **Jest:** sygnał przed salwą bandytów, celowanie, ryk i okno po szarży finałowego Grizzly. Pociski gracza sprawdzają drogę między klatkami, a nie tylko pozycję końcową. Po upadku z zapasem serc powrót do checkpointu odbywa się w logice od razu; po nim działają krótki hit-stop 70 ms i przejście obrazu 340 ms, nie jako dwie następujące po sobie blokady.
- **Słabe:** skorpion wybija się w tym samym kroku co napis „SKOK SKORPIONA!”, a Indianin potrafi zacząć szarżę albo zaatakować już w kroku z „!”. To komunikaty o zdarzeniu, nie wyprzedzające ostrzeżenia. Kontakt z wrogiem opiera się na prostokątach; zgodność sylwetki z trafieniem trzeba obejrzeć z F1 i bez niego. Po utracie ostatniego serca dopiero po 1 250 ms można użyć ekranu przegranej. Potwierdził to kontrolowany test sesji: po 999 i 1 249 ms gra nadal była w stanie śmierci, dopiero po 1 250 ms weszła na ekran przegranej. To czas w logice, nie pomiar odczuwalnej latencji.
- **Brakuje:** szybkie ponowienie z zachowaniem rozróżnienia „wróć do ostatniego punktu” i „zacznij nową próbę o czas”. W pierwszej poprawce wykorzystać istniejące `retry_level` / `restart_level`; nie zmieniać zasad życia, zakupów ani postępu. Mierzyć od ostatniego trafienia do pierwszej klatki z odpowiedzią na ruch po żądaniu ponowienia, na desktopie i w webie. Osobno ujednolicić zapowiedź skorpiona i Indianina na testowych scenach. Nie zmniejszać globalnie hitboxów bez dowodu z konkretnej klatki.

## 3. Plansze

- **Jest:** 60 plansz w kampanii: 10 pozycji bazowych i 50 dołączonych zgodnie z obecnym ładowaniem. Istnieją krótsze plansze z odrębnymi pomysłami, jak skarbiec i alarm na 6. Na 33–60 są indywidualne panoramy, drogowskazy, odnogi, ukryte skarby i 12 sklepów. Plansza 1 sugeruje skok monetami nad pierwszą przeszkodą jeszcze przed pierwszym zagrożeniem. Testy map sprawdzają ścieżki, punkty kontrolne i pozycje wybranych nagród.
- **Słabe (z układu):** każda plansza 33–60 ma 305×30 pól i obowiązkową przesiadkę drabiną w kolumnie 152. Różne tła i skarby nie ukrywają powtórki głównego rytmu. Do tego po planszy 32 (78 pól szerokości) następuje 33 (305 pól); przejście to dobry punkt obserwacji zmęczenia i czytelności, nie automatyczny powód do skracania. Brak dowodu, że krzywa trudności odpowiada numerom.
- **Brakuje:** małego pilota, nie przebudowy 28 map. Na 33 nagrodzić rozpoznanie odnogi i drogę z powrotem; na 45 uczynić rytm ruchomej platformy główną atrakcją; na 60 sprawdzić, czy precyzyjny skok jest czytelny przed wybiciem. Na każdej planszy: jeden wyróżnik, droga główna widoczna, po jednej sensownej alternatywie lub wyzwaniu, pomiar powtórki od checkpointu. Nie usuwać poziomów. Po zmianie geometrii test starego checkpointu: bezpieczne miejsce albo powrót na start, z zachowaniem ekwipunku i waluty.

## 4. Medale i powody do powrotu

- **Jest:** czasy, medal i procent skarbów na planszę, ekran wyniku z rekordem, powtórka bez przesuwania kampanii. Pauza nie dodaje czasu. Złoto liczone z szerokości planszy i bazowej prędkości (srebro to 1,45×). Na wszystkich 33–60 próg złota wynosi 97,6 s; na 1 to 39,68 s. Powtórki 33–60 mają przykłady ukończenia na złoto; to nie kalibracja dla ludzi.
- **Słabe:** powtórki dziedziczą ulepszenia kampanii, a trudność, zbieranie zasobów i punkt wejścia zmieniają warunki wyniku. Szerokość nie uwzględnia szarż, wspinaczki ani ryzyka dodatkowej drogi. Jedna tabela nie daje uczciwego porównania między podejściami o innym wyposażeniu. Po powtórce gra wraca do wyboru poziomu, bez przycisku „Jeszcze raz” na karcie wyniku.
- **Brakuje:** tryb porównywalnej próby od startu, „Jeszcze raz”, duch bez kolizji i różnica czasu na obowiązkowych bramkach. Najpierw dać szybką kolejną próbę, potem dodać ducha. Zacząć od 1, 33 i 45; na rozgałęzieniach bramki po ponownym zejściu się dróg, nie przy opcjonalnym skarbie. Stare rekordy nadal widoczne jako wyniki kampanii, bez fikcyjnego ducha. Zachować obecne medale, a progi stroić dopiero po zebraniu prób na tych samych zasadach.

## 5. Znaczące wybory

- **Jest:** zwykła amunicja, DUM-DUM wymagane na Grizzly, dynamit jako narzędzie do otwierania przejść, wyposażenie zmieniające taktykę lub fizykę. Awaryjny zapas przed bossem pomaga uniknąć blokady, gdy nie ma już DUM-DUM ani monet na zakup. Na 41 warto porównać przejście bez zakupów z podejściem po skarb za kruchą ścianą.
- **Ryzyka z kodu, nie werdykt:** diament dorzuca 20 monet przy cenach 2–8, a jego punktacja rośnie z aktualną sakiewką; kupno wyższego skoku może wygrywać przy próbach czasowych. Automat potrafi zużyć DUM-DUM, gdy skończą się zwykłe naboje (poza aktualną walką z bossem). Zwykła skrzynia losuje jeden z różnych typów nagród. Nie wiadomo, które opcje realni gracze pomijają.
- **Brakuje:** pomiaru kilku przejść na każdym pilocie: czas, kupione i zużyte zasoby, obrażenia i odzyskany skarb. Szukać sytuacji, gdzie dwie strategie wygrywają w różnych celach (szybciej, bezpieczniej, więcej skarbów), nie zmieniać wszystkich cen. W trybie rekordu wspólny punkt odniesienia zamiast zabierania graczom zakupów w kampanii.

## 6. Soczystość

- **Jest:** 42 ms hit-stopu w podstawowej walce, 70 ms po zranieniu, 180 ms po pokonaniu bossa i osobne zwolnienie; kurz, łagodne wstrząsy, efekty trafień, wzrost tonu serii monet, ducking i opcja ograniczenia drgań/błysków. Część efektów już ma testy. Istniejący styl i audio warto zachować.
- **Słabe / hipoteza:** nakładanie wstrząsu, cząsteczek i błysku w trudnej walce może obniżyć czytelność. Na webie koszt rysowania ważniejszy niż kolejny efekt. Testy kodu nie odpowiadają, czy słychać wskazówkę nad muzyką.
- **Brakuje:** odsłuchu i porównania zwykłych/ograniczonych efektów na jednym trudnym odcinku. Strojenie miksu i limitów cząstek dopiero po punktach 1–5, bez nowych zasobów o nieznanej licencji.

## 7. Przeglądarka

- **Jest:** `main.py` to już lekki punkt wejścia; `App.run_async` oddaje sterowanie przez `await asyncio.sleep(0)`. Reszta jest rozdzielona m.in. na świat, rysowanie, wejście i sesję. Muzyka idzie przez osobne HTML Audio, zapis przez localStorage. Nie trzeba znów dzielić `main.py`, dodawać wątków ani wybierać nowego silnika. Przebudowa pygbag 0.9.3 przeszła, a publiczna gra osobno wystartowała do sceny gry i przyjęła wejście.
- **Słabe:** paczka lokalnego buildu to 66 476 591 B w TAR.GZ i 66 554 675 B w APK. Nie sumować ich jako transferu jednego wejścia: GitHub Pages ładuje TAR.GZ, a wariant APK wskazany jest w szablonie dla itch.zone. Osobno MP3 3 849 056 B. Większość wagi jest w grafikach; duże są zwłaszcza panoramiczne PNG. Do startu dochodzi angielski ekran ładowania i kliknięcia. Brak dedykowanego sterowania wielodotykowego; możliwość kliknięcia strony palcem nie daje ruchu i skoku naraz. Nie potwierdzono poprawnej gry na fizycznym telefonie.
- **Brakuje:** smoke testu przeglądarek i budżetu ładowania. Pierwszy mały eksperyment: ograniczyć zasoby **tylko w paczce web** na podstawie wykazu odwołań z kodu i wszystkich JSON, z porównaniem tła przed/po i testem wczytania każdej mapy. Potem zoptymalizować ciężkie panoramy i przebadać render w grze. Kandydaci z przeglądu kodu, jeszcze nie z profilera web: pełnoekranowe nakładki alfa (mgła, pogoda, pył, winieta), skalowanie monet i części dekoracji w pętli oraz aktualizacja wszystkich wrogów, także poza kadrem. Warto osobno zmierzyć gotową zmianę mgły z gałęzi roboczej: przenosi filtr do przygotowywania panoramy zamiast kolejnej pełnoekranowej nakładki. Nie wycinać w ciemno potrzebnych plików i nie wyłączać AI poza kadrem bez testu powtórek. Polski loader w wersjonowanym szablonie, bez usuwania świadomego kliknięcia potrzebnego do audio. Dotyk jako odrębny etap: przytrzymanie kierunku i skok/strzał dwoma palcami; anulowanie po utracie fokusu i zmianie orientacji.

## Jeden mechanizm dla powtórki, ducha i edytora

1. **Nie wdrażać drugiego fixed-step.** Jest 120 Hz, limit nadrabiania 100 ms. To nie daje jeszcze determinizmu: timestampy kroków są wyliczane z czasu klatki, część wejść/zakupów korzysta z czasu SDL lub stanu urządzenia poza krokiem. W suchym teście `FixedStep` przy tym samym końcu 317 ms wyszło 38 kroków i maksymalna przerwa 9 ms w rytmie 60 Hz, ale 20 kroków i przerwa 158 ms po klatce 250 ms. Ponadto ta sama globalna losowość obsługuje łup oraz część efektów. Trzeba ustalić granicę: ściana czasu dla UI i renderu, numer kroku dla gry, wejścia i RNG.
2. **Przechwycić pełną komendę kroku**, nie tylko `PlayerInput`: osie i ich siła, zbocza/stan skoku, strzał, dynamit, zmiana amunicji, zakup. Użyć licznika całkowitego kroków i jawnego źródła czasu gry (ms wyliczane z numeru kroku dla starszych procedur), zachować 120 Hz. RNG rozdzielić na rozgrywkę (ziarno w nagłówku) i kosmetykę. Pauza/fokus przerywają lub zamrażają próbę zgodnie z regułami trybu, nie zmieniają kolejności komend. Po przeciążeniu nie przeskakiwać czasu świata; do kwalifikacji rekordu uwzględnić rozjazd czasu rzeczywistego i symulacji, żeby wolna przeglądarka nie dawała przewagi. Kampanijny stoper pozostaje bez zmian na czas pilota.
3. **Przenośne wejście + testy.** Wersjonowany plik: identyfikator i odcisk układu planszy, odcisk reguł/fizyki, wersja formatu, trudność, stan startowy wyposażenia, ziarno RNG i skompresowane komendy. Wykonać te same komendy od startu w SDL dummy i pygbag przy 30/60/144 Hz oraz sztucznym zacięciu; zgodny finish tick i wynik, punkty kontrolne odcisku stanu co N kroków (bez obiektów renderu, jawna kwantyzacja liczb). Jeśli web i desktop się różnią, zapisać pierwszy rozbieżny krok, nie nazywać nagrania deterministycznym. Dodatkowe przypadki: szybkie wciśnięcie/puszczenie w jednym renderze, przełączenie broni, ruchoma platforma, pauza, restart, łup.
4. **Dowód ukończenia wszystkich 60.** Wykorzystać obecne narzędzia jako pierwszy rejestrator tras, nie dołączać planera do gry. `tests/route_lab.py` wyłącza walkę na 1–32; jest dowodem geometrii, nie pełnego przejścia. `tests/night_run.py` prowadzi 33–60 normalną fizyką i walką, ale wybiera wejście na żywo według położenia. Zapisać skuteczne komendy, potem odtwarzać je od czystego startu bez sprawdzania położenia celem kierowania. Uzupełnić 1–32 o normalną walkę, zwłaszcza Grizzly i dostępność DUM-DUM. Test wymaga prawdziwego zaliczenia mety z włączonymi kolizjami i AI, bez teleportacji czy ręcznej edycji wyposażenia podczas próby. Niezależnie zachować szybkie ostrzeżenia geometryczne.
5. **Duch nie jest drugim światem.** Podczas odtworzenia komend zapisać pozycję/pozę (np. 30 Hz) i czasy bramek; w aktywnej grze tylko interpolować ślad. Żadnego wpływu na kolizje, przedmioty ani sklepy. Trzymać najwyżej jeden ślad dla danej planszy i wariantu reguł, z limitem miejsca i bez usuwania rekordu po przekroczeniu kwoty zapisu. W edytorze: „Sprawdź nagranie”; niezgodność oznacza „brak potwierdzonej trasy”, nie „plansza niemożliwa”. Istniejące pliki bez powtórki nadal działają.

## Kolejność prac po akceptacji

Kolejne wiersze to osobne etapy lub małe serie commitów; jeden etap naraz. Ranking uwzględnia wpływ i nakład, ale również to, co odblokowuje dalszą pracę.

| Priorytet | Zmiana | Wpływ / nakład | Kryterium odbioru |
| --- | --- | --- | --- |
| 1 | Punkt odniesienia: zebrać i opisać parametry ruchu i kamery, zapisać powtarzalny benchmark desktop/web | Wysoki dla dalszych prac / mały | Same przenosiny nie zmieniają przebiegu skoku ani kadru; te same sceny i wejścia możliwe przed i po. |
| 2 | Krótsze ponowienie i czytelniejsze początki ataków | Wysoki / mały–średni | Po ponowieniu sterowanie wraca w <1 s; zapowiedź widać przed skutkiem; przez restart nie gubimy postępu i nie powielamy łupu. Osobne commity. |
| 3 | Pilot powtarzalnych komend i zegara na 1 oraz planszy z ruchomą platformą, potem weryfikacja 60 tras | Wysoki / średni–duży | Nadal 120 Hz; zgodność wyniku i stanu SDL–web; zero wymaganych zmian dla starych zapisów i plansz. Nie scalać połowicznej zmiany zegara, która psuje cooldowny lub wskaźnik czasu. |
| 4 | Trzy poprawki plansz i krótkie próby z nowymi graczami | Wysoki / średni | Na 33, 45 i 60 nowa osoba wie, gdzie skacze, ale musi wykonać skok. Prawdziwy przebieg i test zapisu po każdej zmianie; żadnej dodatkowej planszy. |
| 5 | Próba o rekord, „Jeszcze raz”, czasy odcinków, potem duch | Wysoki / średni | Jednolite warunki; po trzech próbach wiadomo, na którym odcinku zyskano lub stracono czas. Stary rekord nadal widać. |
| 6 | Mniejszy web build i pierwszy ekran po polsku | Wysoki dla nowych graczy / mały–średni | Przed/po: pobrane bajty, czas „kliknij, aby rozpocząć” i używalne menu; wszystkie grafiki plansz oraz zapis nadal działają. Przy słabym wyniku web można zacząć od niezależnego commita pakowania wcześniej, bez zmiany mechaniki. |
| 7 | Dwa realne wybory ekwipunku, potem czytelność efektów i miks | Średni / średni | Udokumentowane różne zalety dwóch strategii; brak pogorszenia czasu klatki z efektami. Nie zmieniamy odruchowo cen na wszystkich mapach. |
| 8 | Dotyk i optymalizacja po profilowaniu | Wysoki na telefonie / średni–duży | Fizyczny telefon: kierunek i skok jednocześnie, brak przyklejonych przycisków po zmianie orientacji, pauza, restart i zapis po odświeżeniu. Zakres urządzeń do uzgodnienia z autorem. |

### Warunki zakończenia każdego etapu

Przed i po mierzyć **na tym samym sprzęcie, tym samym rozmiarze i z tym samym wejściem**. Cztery sceny: onboarding 1, porównanie początku 33, ruchome platformy/oblężenie 45, intensywny odcinek 60. Osobno start zimny (nowy profil, bez cache) i ciepły. Zbierać co najmniej trzy próby na konfigurację. Rozdzielić: (1) koszt aktualizacji i rysowania w grze, (2) odstępy **między prezentacjami gry** w przeglądarce, a nie same wywołania requestAnimationFrame, (3) czas do pierwszego sterowalnego obrazu. Raportować p50/p95/p99, liczbę klatek >33,3 ms, przycięcia >100 ms, liczbę klatek/kroków oraz warunki pomiaru. Cel roboczy po wskazaniu komputera odniesienia: p95 ≤16,7 ms przy 60 FPS; na słabszym urządzeniu stabilne 30 FPS z p95 ≤33,3 ms. To cele, nie dzisiejszy wynik.

Przed integracją: adekwatne testy automatyczne, pełna regresja tras po zmianie mechaniki lub układu, zgodność starszego zapisu i `custom_levels`, build pygbag i rozgrywka w podglądzie po kliknięciu startu. W webowym smoke teście dodatkowo pauza/wznowienie, odświeżenie na tym samym profilu i odtworzenie zapisu, muzyka dopiero po interakcji. Sprawdzić scenariusz pełnego lub niedostępnego storage: dziś wynik zapisu do pliku nie dowodzi sukcesu localStorage, a od tego zależy przetrwanie rekordu po odświeżeniu. Bez niezatwierdzonej publikacji. W raporcie każdego etapu: efekt dla gracza, konkretne wyniki, oddzielnie hipotezy oraz ręczna lista do sprawdzenia.

## Wyniki audytu: stan przed zmianami

### Testy automatyczne

`python -B -m pytest -q -p no:cacheprovider tests`: **626 testów i 99 podtestów zaliczonych**; 8 min 44 s, zero porażek. Pełny przebieg objął m.in. trasy 1–32 z wyłączoną walką, przejścia i złoto na 33–60, kamerę, kolizje, wodę, mgłę, sklepy, edytor i zgodność zapisów. `python -B -m tests.stress_all_levels`: 60/60 bez awarii. To punkt odniesienia; wyników „po” nie ma, bo kod gry nie został zmieniony.

### Desktop / SDL dummy

Python 3.12.16, pygame-ce 2.5.8, SDL 2.32.10; środowisko testowe z procesorem Xeon Platinum 8573C. Dla każdej planszy 330 iteracji z syntetycznym wejściem (ruch, skok/strzał) przy jej początku; pierwsze 30 pominięto, bez celowego czekania na synchronizację ekranu. To koszt pracy w tej maszynie wykonawczej, nie pomiar FPS na Windowsie ani latencji sterowania. Zestaw testów działał w tle; traktować liczby jako wstępny punkt odniesienia, nie porównanie platform.

| Plansza | Symulacja p50 / p95 | Rysowanie i prezentacja p50 / p95 | Łącznie p50 / p95 / max |
| --- | --- | --- | --- |
| 1 | 0,29 / 0,57 ms | 4,91 / 7,16 ms | 5,25 / 7,56 / 19,85 ms |
| 33 | 0,56 / 1,00 ms | 4,54 / 7,01 ms | 5,13 / 7,57 / 16,43 ms |
| 45 | 0,52 / 1,01 ms | 4,54 / 6,99 ms | 5,11 / 7,66 / 13,43 ms |
| 60 | 0,61 / 1,19 ms | 5,88 / 8,34 ms | 6,51 / 9,23 / 17,07 ms |

Start przez `python main.py` pod SDL dummy utrzymał aktywną pętlę przez 5 s do limitu testu. Stresstest uruchomił symulację i rysowanie na **60/60 plansz**, zero zgłoszonych problemów. Nie wymaga dojścia do mety i uznaje zwykłą śmierć za poprawne zachowanie. Testów tras nie przedstawiam jako przejść człowieka.

### Web

**Build i działanie:** przebudowano ten sam zakres plików co w `.github/workflows/web.yml`, z FFmpeg i `pygbag==0.9.3`, bez publikacji. Powstały `index.html`, oba archiwa gry i osobna muzyka. W TAR.GZ wszystkie 60 plików JSON plansz jest bajtowo zgodnych z checkoutem. W lokalnym buildzie otwarto i uruchomiono planszę 1 w bezokienkowym Chromium. Niezależnie w [publicznej wersji na GitHub Pages](https://rubikrubi.github.io/dziki-zachod/?audit=c9ef7db) w Chrome zaobserwowano: „Ready to start!”, polskie menu, „Nowa gra”, ruch, skok i zebranie monet na 1. `F1` pokazał tam **18 FPS** (około 56 ms/klatkę w jednej próbce).

**Czas klatki w lokalnym web buildzie:** Chromium 158, viewport 1280×820, renderowanie programowe, początek planszy 1, trzy krótkie okna podczas sterowania klawiaturą. Mierzone odstępy między zapisami pełnej klatki do płótna gry (`putImageData`), bez udawania pomiaru monitora, GPU czy opóźnienia klawisza. W oknach było kolejno 44, 43 i 44 wywołania; **p50 60,7 / 58,0 / 56,5 ms; p95 86,9 / 93,3 / 86,5 ms; max 96,8 / 113,9 / 134,5 ms**. To powtarzający się problem w tych warunkach, nie wynik dla Windowsa ani telefonu. Nie porównywać tych odstępów wprost do kosztu CPU pod SDL dummy. Przeglądarka pobrała całe archiwum 66 476 591 B w tej próbie. Ładowania na zimno nie wyceniam: przeglądarka testowa korzystała z pośrednictwa przy pobieraniu plików CDN, a początek sesji obejmował ponawianie części żądań.

**Kontrola trudniejszej planszy 60:** ten sam lokalny Chromium, wejście przez „Kontynuuj” z syntetycznym zapisem testowym, rzeczywisty ekran „Ostatni Świt nad Prerią”. Trzy okna dały 28 / 16 / 10 klatek; p50 **95,5 / 137,9 / 341,0 ms**, p95 **142,6 / 357,9 / 519,2 ms**. To małe próbki i duża zmienność. W tej sesji płótno było dodatkowo rozciągnięte do kwadratu, choć na publicznej planszy 1 proporcje były poprawne. Nie przypisuję tego zjawiska planszy 60; wymaga osobnego powtórzenia przy zmianie okna i orientacji. Wynik wystarcza, żeby przed nowymi efektami zrobić profil web przy 60, nie żeby stwierdzić przyczynę lub wydajność u gracza.

Automatyczny test zapisu web używa zastępczego localStorage. Nie testowano jeszcze zapisu po rzeczywistym odświeżeniu rozgrywki, fizycznego telefonu ani pasma klatek na 33/45 w webie.

## Prośba o ręczne próby (5–10 minut)

1. **1, początek:** krótko stuknij skok nad przeszkodą, potem przytrzymaj i porównaj; z krawędzi naciśnij skok odrobinę po zejściu. Tuż przed lądowaniem naciśnij znowu i sprawdź, czy kolejny skok dochodzi bez ponownego wciskania. Zgłoś tylko przypadki, w których ruch zaskakuje.
2. **33:** przed pierwszą trudniejszą przerwą zatrzymaj się na krawędzi. Czy od razu wiesz, gdzie wylądujesz? Czy boczna nagroda daje powód do zejścia i jasny powrót? Jedną porażkę zrób po checkpointcie i jedną na ostatnim sercu; zmierz lub nagraj, kiedy znów możesz ruszyć.
3. **45 lub 60:** zagraj raz bez wskazówek; zanotuj pierwszy moment, w którym nie wiesz „gdzie” albo „kiedy”. W trudniejszej walce porównaj obraz i słyszalność ostrzeżeń z normalnymi i ograniczonymi efektami. F1 przyda się dopiero przy powtarzaniu podejrzanego trafienia.
4. **Przeglądarka:** na swoim komputerze sprawdź pierwsze uruchomienie w świeżym profilu i drugie na ciepło. Nie czyść danych własnej gry. Zgłoś przeglądarkę, czas do menu i czy ruch/skok przerywają; na telefonie odnotuj, czy pierwsza plansza jest w ogóle wygodna bez klawiatury.

### Decyzje autora przed wdrażaniem

- **Rekord:** polecam osobną „Próbę na czas” na normalnej trudności, od startu i ze stałym wyposażeniem. Czy chcesz jeden taki wariant, czy osobne duchy dla każdej trudności? Kampanijne zakupy i dotychczasowe rekordy zostają w obu przypadkach.
- **Porażka:** polecam pozwolić ominąć resztę pełnej animacji po poleceniu ponowienia, zachowując ją dla widza, który nie nacisnął przycisku. Czy wolisz skrócić ją dla wszystkich?
- **Web:** który komputer i telefon mają być sprzętem odniesienia? To potrzebne do ustalenia realistycznego budżetu ładowania i klatki; sam etap 2 może zacząć się bez tej decyzji.

**Na tym kończy się etap 1.** Żadna z opisanych zmian mechaniki, plansz, oprawy ani publikacji nie została wdrożona.
