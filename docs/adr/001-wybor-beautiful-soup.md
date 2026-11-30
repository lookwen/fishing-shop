# ADR-001: Wybór Beautiful Soup 4 do parsowania HTML

Data zapisu: 2026-11-29

## Kontekst

Scraper pobiera kategorie i dane produktów ze sklepu źródłowego. Wymagane dane są dostępne w pobranym HTML, więc potrzebujemy narzędzia do wyszukiwania elementów oraz odczytu tekstu i atrybutów. Pobieranie stron jest realizowane osobno przez warstwę opartą na standardowym `urllib`, która obsługuje robots.txt, przekierowania, ograniczenie liczby żądań i ponawianie.

## Rozważane opcje

- Selenium lub Playwright: automatyzacja przeglądarki pozwalająca odczytywać również dane renderowane przez JavaScript, wymagająca instalacji i obsługi przeglądarki.

## Decyzja

Wybieramy Beautiful Soup 4 (`beautifulsoup4`) z parserem `html.parser`. Zakres biblioteki wystarcza do odczytu danych z obecnego źródła, a jej interfejs upraszcza wyszukiwanie elementów i ekstrakcję danych. Uruchamianie przeglądarki nie jest potrzebne do realizacji obecnego zadania.

Decyzję odzwierciedlają zależność w `scraper/requirements.txt` oraz parsery w `scraper/src/catalog.py` i `scraper/src/products.py`.

## Konsekwencje

- Scraper można uruchomić bez instalowania przeglądarki i jej sterowników.
- Pobieranie stron i parsowanie HTML pozostają osobnymi częściami kodu.
- Zmiany struktury HTML sklepu mogą wymagać aktualizacji selektorów.
- Beautiful Soup nie wykonuje JavaScriptu. Jeżeli wymagane dane będą dostępne dopiero po jego wykonaniu, należy ponownie ocenić wybór narzędzia.
