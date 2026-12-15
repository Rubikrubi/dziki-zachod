# Dziki Zachód

Westernowa platformówka 2D w Pythonie i pygame-ce. Wybierz kowboja lub kowbojkę, zbieraj skarby, pokonuj bandytów i zdobywaj medale za czas przejścia.

## ▶️ Zagraj teraz (bez instalacji)

**👉 [rubikrubi.github.io/dziki-zachod](https://rubikrubi.github.io/dziki-zachod/)**

Kliknij link, poczekaj na wczytanie gry i kliknij w okno, aby zacząć. Gra działa w przeglądarce na komputerze (klawiatura, mysz lub pad). Pierwsze wczytanie może potrwać kilkanaście sekund. Postęp w wersji przeglądarkowej zostaje w pamięci przeglądarki (`localStorage`). Wyczyszczenie danych strony lub tryb prywatny usuwa zapis.

Wersję przeglądarkową buduje automatycznie GitHub Actions (`.github/workflows/web.yml`, narzędzie [pygbag](https://pypi.org/project/pygbag/)) po każdej zmianie na gałęzi `main` i publikuje ją bezpośrednio w GitHub Pages.

## Uruchomienie na komputerze

Na Windows uruchom `URUCHOM.bat`. Możesz też uruchomić grę z terminala, korzystając z Pythona 3.11 lub nowszego.

```powershell
python -m pip install -r requirements.txt
python main.py
```

Skrypt Windows wybiera zgodnego Pythona i sprawdza pygame-ce. W razie braku biblioteki instaluje ją w lokalnym środowisku gry.

Zmieniaj rozmiar okna myszą lub przełącz pełny ekran klawiszem `F11`.

## Muzyka w grze

Gra odtwarza utwór „Two Guns, One Destiny” Shane'a Iversa
(Silverman Sound Studios, [silvermansound.com](https://www.silvermansound.com))
z pliku `sfx/theme.mp3`. Aby zmienić podkład, podmień ten plik.
Gra obsługuje też pliki o tej samej nazwie z rozszerzeniem `.ogg`, `.wav`
lub `.flac`. Po uruchomieniu gry nagranie będzie odtwarzane w pętli.
Jeśli gra nie może wczytać pliku, użyje wbudowanego podkładu.

Utwór jest udostępniany na licencji
[Creative Commons BY 4.0](https://creativecommons.org/licenses/by/4.0/), która
pozwala używać go także w grze komercyjnej, jeśli podasz autora, źródło
i licencję. Gra robi to na ekranie **Twórcy** w menu głównym. Przed publikacją
potwierdź licencję tego utworu na stronie autora, bo Silverman Sound ustala ją
dla każdego utworu osobno. Licencja Pro (płatna, za utwór) zwalnia z obowiązku
podawania autora. Przy zmianie muzyki zaktualizuj też ekran **Twórcy**
(`draw_credits` w `app_menus.py`).

## Sterowanie

| Akcja | Klawiatura i mysz | Pad |
| --- | --- | --- |
| Ruch i drabiny | `WASD` lub strzałki | Gałka lub krzyżak |
| Skok | `Spacja`, `W` lub `↑` | `A` |
| Zejście przez półkę | `↓` i `Spacja` | Dół i `A` |
| Strzał | `X`, `F` lub lewy przycisk myszy | `X` |
| Dynamit | `C` | `B` |
| Zmiana amunicji | `R` | `Y` |
| Sklep | Kliknij towar lub naciśnij `1`–`5` przy sklepie | Wybór `LB`, zakup `RB` |
| Podgląd zdobytych umiejętności | `U` | — |
| Pauza | `Esc` lub `P` | `Start` |

Krótko naciśnij skok, aby przeskoczyć niską przeszkodę. Przytrzymaj go, aby sięgnąć dalej lub odbić się wyżej od przeciwnika. Z drabiny odskocz `Spacją` albo `A`.

Lekko wychyl gałkę, aby iść wolniej. Na postoju przytrzymaj dół, aby spojrzeć niżej z krawędzi.

Skrzynie liczą się do zebrania wszystkich skarbów. Gwiazda Szeryfa chroni przez 8 sekund, a HUD pokazuje pozostały czas. Sklep na planszy z bossem wyda awaryjną paczkę DUM-DUM, gdy nie masz ani specjalnych nabojów, ani środków na zakup.

Panel pod klawiszem `U` pokazuje zdobyte ulepszenia, ich rangi i aktualne działanie. Podgląd zatrzymuje grę wraz z licznikiem czasu. `U` lub `Esc` wznawia rozgrywkę.

## Poziomy trudności

Wybierz poziom trudności w **Ustawieniach**. Zmiana obowiązuje przy następnym uruchomieniu planszy.

| Tryb | Serca | Naboje na start | Naboje z paczki | Zasady walki |
| --- | --- | --- | --- | --- |
| Łatwy | 4 | 8 | 6 | Checkpointy odnawiają zdrowie. Wrogowie poruszają się wolniej i atakują rzadziej. |
| Normalny | 3 | 6 | 4 | Standardowe tempo walki. Bandyci oddają pojedyncze strzały. |
| Trudny | 2 | 4 | 2 | Wrogowie atakują częściej, bandyci strzelają dwa razy z rzędu, a ochrona po trafieniu trwa krócej. |

## Tworzenie plansz

`GENERATOR_POZIOMOW.bat` otwiera edytor. Klawisz `F1` pokazuje jego skróty. Przycisk **Zapisz i testuj** uruchamia zapisaną planszę w osobnej sesji. Gra automatycznie dołącza poprawne pliki z `custom_levels/`. Generator tekstowy uruchamia polecenie `python generator_losowy_poziomow.py`.

## Główne moduły

- `main.py` — sesja gry, budowa świata, zasoby graficzne, rendering i menu.
- `tuning.py` — wszystkie stałe strojenia: fizyka, walka, animacja, ekonomia, kolory.
- `player.py` — postać gracza: odczyt sterowania (`PlayerInput`), fazy ruchu i animacja.
- `enemies.py` — przeciwnicy, ich statystyki, zachowanie i pociski.
- `entities.py` — obiekty świata: kafle, znajdźki, skrzynie, checkpointy, sklepy, platformy, pociski gracza.
- `effects.py` — efekty wizualne: cząsteczki, pierścienie, napisy, kratery, animacje pokonanych wrogów.
- `gamemath.py` — drobne funkcje liczbowe (`clamp`, `approach`, `distance`).
- `fonts.py` — czcionki gry i składanie brakujących polskich znaków.
- `game_loop.py` — kroki symulacji 120 Hz i ograniczenie nadrabiania po opóźnieniu.
- `camera.py` — śledzenie gracza, wyprzedzenie kamery i ograniczenia planszy.
- `collision.py` — indeks przeszkód i kolizje pocisków na całej drodze przelotu.
- `viewport.py` i `hud.py` — skalowanie obrazu, pozycja kursora i interfejs rozgrywki.
- `audio.py` — miks i synteza efektów dźwiękowych.
- `levels.py` i `level_format.py` — kampania oraz walidacja plansz i ich zasobów.
- `save_data.py` — odczyt starszych zapisów, zapis atomowy i przypisywanie wyników do identyfikatorów plansz.
- `generator_poziomow.py` — graficzny edytor poziomów.
- `generator_losowy_poziomow.py` — proceduralne plansze w formacie edytora.

Wartości ruchu gracza są zebrane w `tuning.py` (`GRAVITY`, `MOVE_SPEED`,
`AIR_ACCEL`, `AIR_DRAG`, `JUMP_VEL`, `COYOTE_MS`, `BUFFER_MS`). Parametry kamery
są na początku `camera.py`.

Krok symulacji gracza (`Player.update` w `player.py`) to stała sekwencja faz:
drabina → zejście przez półkę → bieg → skok → kształt skoku → grawitacja →
kolizje → lądowanie → animacja. Każda faza jest osobną metodą.

## Strojenie „game feel”

Stałe ruchu w `tuning.py`

| Stała | Co robi |
| --- | --- |
| `APEX_HANG_SPEED`, `APEX_GRAVITY_FACTOR` | zawis w szczycie skoku, dopóki skok jest trzymany |
| `TURN_ACCEL_BOOST`, `AIR_TURN_ACCEL_BOOST` | mocniejsze hamowanie przy zawracaniu |
| `CORNER_NUDGE_PX` | o ile pikseli gracz omija róg sufitu, zamiast się o niego zatrzymać |
| `LEDGE_SNAP_PX` | o ile pikseli za niski skok jeszcze „łapie” krawędź półki |
| `STOMP_BOUNCE_HELD` | odbicie od wroga przy trzymanym skoku |
| `DEATH_*`, `RESPAWN_FADE_MS` | animacja śmierci i przejście po odrodzeniu |
| `DEFEAT_*` | animacja pokonanych przeciwników |
| `HITSTOP_MS`, `HURT_HITSTOP_MS`, `BOSS_KILL_HITSTOP_MS` | mikrozatrzymania po trafieniu, utracie serca i pokonaniu bossa |
| `BOSS_SLOWMO_MS`, `BOSS_SLOWMO_SCALE`, `BOSS_SLOWMO_EASE_MS` | zwolnione tempo po pokonaniu bossa i płynny powrót do pełnej prędkości |
| `DUST` | kolor kłębów kurzu spod butów |

Efekty „soczystości” mają własne stałe przy kodzie, który je rysuje:

| Gdzie | Stałe | Co robi |
| --- | --- | --- |
| `player.py` | `HARD_LANDING_IMPACT` | od jakiej siły lądowania kadr drga, a pad wibruje |
| `player.py` | `STAR_GHOST_*` | złote powidoki za postacią pod Gwiazdą Szeryfa |
| `effects.py` | `POPUP_RISE_*`, `POPUP_POP_*` | „wyskok” i wznoszenie napisów nagród |
| `effects.py` | klasy `Puff`, `PickupFx` | kłęby kurzu oraz wyskakujący, wirujący zebrany przedmiot |
| `session_draw.py` | `SHAKE_FREQ_X`, `SHAKE_FREQ_Y` | częstość płynnego wstrząsu kadru |
| `session_draw.py` | `LOW_HEALTH_ALPHA` | siła czerwonej, pulsującej winiety ostatniego serca |

Kurz wzbija się przy wybiciu, lądowaniu (tym mocniej, im wyższy upadek), biegu, ostrym zwrocie i nadepnięciu wroga. Kadr jest rysowany na pełnych pikselach, więc obiekty nie drgają względem terenu podczas płynnego przesuwu kamery. W ustawieniu **Drgania i błyski** tryb **Ograniczone** osłabia wstrząsy oraz błyski utraty zdrowia i tarczy, wyłącza pełnoekranowy błysk trafienia i uspokaja winietę oraz puls serca.

W `camera.py` zakres `AIR_WINDOW_UP` i `AIR_WINDOW_DOWN` wyznacza pionowy obszar, w którym kamera zachowuje pozycję podczas skoku. Stałe `FALL_LOOK_*` określają wyprzedzenie kadru podczas spadania.

Głośność poszczególnych efektów ustawia `Sounds.base_volumes` w `audio.py`.

## Postęp kampanii

Kampania prowadzi przez 60 plansz. Monety nad rozpadlinami pomagają odczytać tor skoku, a boczne półki, drabiny i windy prowadzą do dodatkowych skarbów. Przed walkami z Grizzly znajdziesz sklep z nabojami DUM-DUM. W Ostatnim Bastionie Grizzly rykiem zapowiada szarżę, która przyspiesza po utracie ponad połowy zdrowia. Na arenie można przeskoczyć między bezpiecznymi półkami.

Na planszach 33–60 można odkryć boczne odnogi, ukryte skarby i sklepy. [Lista odnóg i sklepów (z podpowiedziami)](ODNOGI.md). [Nowe drogi, skarbce i przeprawy na 33–60](TRASY_33_60.md).

Checkpoint zapisuje amunicję, wyposażenie, czas, zbiory, pokonanych przeciwników i zniszczone ściany. Zapis ze starszego układu planszy wznawia ją od startu z zachowanym wyposażeniem i wynikiem. Zapis przypisuje wyniki do identyfikatorów plansz, więc dodanie lub przestawienie poziomu zachowuje ich powiązania.

Gra przechowuje poprzednią wersję zapisu w save.json.bak i wczytuje ją automatycznie po uszkodzeniu pliku głównego. Przy problemie z zapisem pokazuje komunikat, ponawia zapis w tle i pozwala ponowić go klawiszem F5. Dwie otwarte sesje zachowują najlepsze wyniki i chronią nowszy postęp kampanii przed nadpisaniem. Tryb testowy korzysta z kopii ustawień w pamięci.

## Testy

```powershell
python -B -m pytest -q -p no:cacheprovider tests
python -B -m tests.stress_all_levels
```

Testy leżą w katalogu `tests/`. Oba polecenia korzystają z trybu SDL `dummy`. Testy kampanii sprawdzają przejście od startu do flagi z fizyką gry i wyłączoną walką. Test obciążeniowy uruchamia symulację i rendering wszystkich plansz na tymczasowym zapisie.

Część kodu, dokumentacja projektu były przygotowywane z pomocą modelu AI Claude Code
Ostateczne sprawdzenie, testy na urządzeniu oraz publikację wykonał autor repozytorium.

👤 Autor
Rubikrubi — github.com/Rubikrubi

## Licencja

Oryginalny kod i materiały projektu są udostępniane na [licencji MIT](LICENSE).

Materiały osób trzecich podlegają własnym licencjom. Informacje o utworze Shane’a Iversa są w sekcji [Muzyka w grze](#muzyka-w-grze), a licencje czcionek w katalogu [assets/fonts](assets/fonts/).

