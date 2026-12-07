# Audyt czytelności skoków · poziomy 33–60

Baza: `cf58e5618a258215e3b6da0b41289f6492e8cb3b`. Kolumny i rzędy są numerowane od zera jak w JSON. D = dolny odcinek, G = górny, numer oznacza kolejną przeprawę.

### Metoda i zakres dowodów

- Zaczęto od 33, 45 i 60. Potem na każdej planszy odtworzono trasę od startu do mety wejściami pada w sesji Pygame/SDL (Normalny, włączeni wrogowie, kolizje i obrażenia). Rejestrowano kadr gry podczas podejścia lub wybicia. Nie zmieniano położenia gracza ani kamery. Dla każdej niecki sprawdzono, czy w kadrze mieści się górna krawędź pierwszego stabilnego kafla docelowego i co pokazuje odrysowana scena.
- 387 ujęć zebrano tuż przed zwykłym skokiem lub sprężyną. W pięciu przypadkach ścisły warunek ujęcia stojącej postaci nie wystąpił: 51 D3 i G8, 52 G6 oraz 59 G2 i G6. Zebrano dodatkowe kadry z bieżącego podejścia / lotu w tej samej trasie, bez teleportacji. W żadnym z 392 ujęć z badanej trasy półka docelowa nie wypadła poza kadr. Nie jest to dowód widoczności dla dowolnej trajektorii i dowolnego tempa gracza.
- Oceniano też sens sygnałów w kadrze. Przy kol. 152 HUD wskazywał metę dalej w prawo, a strzałka do góry stała po przeciwnej stronie drabiny. Teraz przed drabiną jest informacja, że główny szlak prowadzi w górę. Długie i wysokie skoki są zamierzone: nie poszerzano półek ani nie skracano przepaści; kontrastowy proporczyk wskazuje początek stabilnego lądowania.
- W szybkiej trasie można minąć niektóre plakaty zapisu górą. Najdłuższe odstępy po minięciu checkpointów: 35 (25,1 s), 36 (25,4 s), 40 (26,4 s), 41 (24,9 s), 48 (26,1 s), 53 (25,7 s) i 54 (26,6 s). To czas między aktywacjami albo między ostatnią aktywacją i metą, nie pomiar rzeczywistej straty czasu po śmierci. Nagrania toru gracza potwierdziły konkretny problem na 40 i 54: naturalna trasa biegła po górnej kładce, 144–208 px nad plakatem o polu aktywacji 128 px. Przesunięto trzy plakaty na stabilny grunt po zejściu z kładek: **40: 222→229 (R13), 254→260 (R11); 54: 256→263 (R12)**. W powtórzeniu trasy wszystkie trzy zadziałały, nie ruszano żadnej platformy. Najdłuższe odstępy na tych planszach wyniosły po zmianie odpowiednio 15,0 s i 17,3 s. Innych checkpointów nie ruszano; pozostałe pominięcia w tabeli nie dowodzą wadliwej lokalizacji.

### Oznaczenia i zaobserwowane checkpointy

Każdy z 28 poziomów otrzymał główny drogowskaz przy drabinie (kol. 149 lub 150, rząd 28). W kolumnie „Lądowania” są pozycje nowych proporczyków w górnym odcinku; „–” oznacza, że w danym poziomie nie dodano proporczyka ani nie pominięto zapisu.

| Poziom | Przeprawy w kadrze | Lądowania (kolumny) | Pominięte checkpointy w nagranej trasie (kolumny) | Meta po zmianie |
| --- | ---: | --- | --- | ---: |
| 33 | 14/14 | 200 | 191 | 79,8 s |
| 34 | 14/14 | – | – | 96,5 s |
| 35 | 14/14 | 287 | 190, 220 | 79,5 s |
| 36 | 14/14 | 236 | 124 | 79,8 s |
| 37 | 14/14 | 221 | – | 79,4 s |
| 38 | 14/14 | – | – | 79,0 s |
| 39 | 14/14 | 254 | 221 | 79,3 s |
| 40 | 14/14 | 234 | – | 79,1 s |
| 41 | 14/14 | 173, 204 | 123, 258 | 78,7 s |
| 42 | 14/14 | 255 | – | 79,0 s |
| 43 | 14/14 | 190, 287 | – | 79,6 s |
| 44 | 14/14 | 288 | 225 | 78,5 s |
| 45 | 14/14 | 188, 257 | 222 | 80,1 s |
| 46 | 14/14 | 221, 285 | 191 | 79,9 s |
| 47 | 14/14 | 188, 290 | – | 79,9 s |
| 48 | 14/14 | 189 | 78 | 96,5 s |
| 49 | 14/14 | 204, 286 | – | 79,5 s |
| 50 | 14/14 | 204, 255 | – | 80,1 s |
| 51 | 14/14 | 272 | 79 | 79,6 s |
| 52 | 14/14 | 174, 187, 240 | 257 | 80,3 s |
| 53 | 14/14 | 202, 234, 272 | 120 | 79,5 s |
| 54 | 14/14 | 221, 285 | 224 | 79,7 s |
| 55 | 14/14 | 173, 203, 221 | 257 | 79,3 s |
| 56 | 14/14 | 205, 286 | – | 79,3 s |
| 57 | 14/14 | 190, 223, 255 | – | 80,0 s |
| 58 | 14/14 | 187, 222 | – | 79,5 s |
| 59 | 14/14 | 188, 219, 240 | – | 79,3 s |
| 60 | 14/14 | 189, 203, 223, 237 | – | 80,1 s |

### Zgodność zapisu

Na 26 planszach warstwa informacyjna nie zmienia wersji układu: checkpoint, pozycja i monety są zachowane. Gdy wczytasz checkpoint z poprzedniej gałęzi na **40 lub 54**, dotychczasowe zabezpieczenie po zmianie układu zaczyna tę planszę od startu i zachowuje monety; punkty kontrolne z nowej wersji działają zwyczajnie. Nie zmieniono formatu zapisu.

### Różnice na planszach wzorcowych

- **33, Mglisty Las:** kol. 150/R28: główna drabina. Kol. 159/R12: opcjonalny skok na półkę po klejnot, nie alternatywna droga do mety. Kol. 259/R9: przypomnienie o odbiciu ze sprężyny przed G7. Kol. 200/R11: proporczyk na wyższym brzegu G3. [Dwa porównania](screenshots/night-build/dopracowanie-33-przed-po.jpg).
- **45, Twierdza Czarnego Kurka:** kol. 105/R28: pionowa kładka D5; kol. 195/R9: pozioma kładka G3. To dwie istniejące przeprawy o odmiennym rytmie. Tablice uprzedzają o ruchu, nie wymuszają korzystania z kładki. [Dwa porównania](screenshots/night-build/dopracowanie-45-przed-po.jpg).
- **60, Ostatni Świt nad Prerią:** kol. 229/R11: sygnał przed G5 (rozpiętość 6 kafli); kol. 237/R11: wskazany drugi brzeg. Gracz nadal sam wybiera moment wybicia i przechodzi odcinek w oryginalnym tempie. [Porównanie](screenshots/night-build/dopracowanie-60-przed-po.jpg).

### Próba z osobą, która nie zna map

1. Uruchom kolejno `python main.py --level 33`, `--level 45` i `--level 60`. Nie uprzedzaj gracza, dokąd ma iść. Na 33 sprawdź, czy skręca na główną drabinę bez cofania się i czy odróżnia boczną półkę od mety.
2. Na 45 pozwól samodzielnie podejść do pionowej i poziomej kładki. Zanotuj, czy gracz widzi sposób ruchu kładki przed wybiciem oraz czy po upadku umie powiedzieć, dlaczego nie doskoczył.
3. Na 60 obserwuj pierwszy skok z kol. 231. Poproś, by przed wybiciem wskazał miejsce lądowania, ale nie podpowiadaj momentu skoku. Jeżeli wielokrotnie ginie w tym samym miejscu, zanotuj ostatni aktywny checkpoint, co powtarza i ile to trwa. Oddziel problem czytelności od problemu techniki.

To plan prób z ludźmi, nie protokół z przeprowadzonego badania.
