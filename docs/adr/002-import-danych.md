# ADR-002: Import katalogu przez Webservice API PrestaShop

Data zapisu: 2026-11-29

## Kontekst

Wyniki scrapera znajdują się w `scraper-results/products.json`. Trzeba przenieść kategorie, produkty, ceny, stany magazynowe i zdjęcia do PrestaShop, zachowując hierarchię kategorii i możliwość ponownego importu bez tworzenia duplikatów. Inicjalizacja obejmuje również konfigurację sklepu, promocji i wariantów.

## Rozważane opcje

- Ręczny import CSV w panelu administracyjnym: wymaga przygotowania plików i ręcznej obsługi kolejnych etapów oraz powiązań.
- Import przez skrypt PHP działający wewnątrz PrestaShop: zapewnia dostęp do modeli i bazy sklepu, ale mocniej wiąże importer z jego wewnętrzną implementacją.
- Import katalogu przez Webservice API, z pomocniczym skryptem PHP do konfiguracji i finalizacji: pozwala automatyzować przesyłanie danych przez interfejs sklepu i zachować lokalne operacje konfiguracyjne.

## Decyzja

Wybieramy import katalogu przez natywne Webservice API PrestaShop po HTTPS, uruchamiany poleceniem `python deploy/init-catalog.py`. Rozwiązanie łączy importer Pythona ze skryptem PHP wykonywanym w kontenerze sklepu.

Importer najpierw sprawdza JSON względem schematu, kontroluje relacje i porządkuje kategorie od rodziców do dzieci. Przygotowuje zdjęcia z lokalnych plików, archiwum lub źródła. Skrypt PHP w fazie `--bootstrap` przygotowuje dostęp do API i zwraca kontekst sklepu oraz dotychczasowe mapowania.

Python synchronizuje kategorie, następnie produkty, stany magazynowe i zdjęcia. Nowe rekordy tworzy przez `POST`, a istniejące aktualizuje przez `PATCH`. Rozpoznaje rekordy po znacznikach wyliczonych z adresu źródła i `source_id` oraz wykorzystuje mapowania wcześniejszego importera. Dzięki temu ponowne uruchomienie aktualizuje te same rekordy.

Po synchronizacji bez odrzuconych rekordów faza PHP `--finalize` zapisuje mapowania, obsługuje produkty demonstracyjne, konfiguruje warianty i promocje oraz nawigację i indeks wyszukiwania. W bloku `finally` importer próbuje odwołać dostęp użyty do importu (`--revoke`).

## Konsekwencje

- Jedna komenda umożliwia powtarzalną inicjalizację katalogu bez ręcznego importowania w panelu.
- Podstawowe dane katalogu są zapisywane przez API sklepu; konfiguracja i finalizacja nadal zależą od lokalnego skryptu PHP i środowiska Docker Compose.
- Stabilne identyfikatory źródłowe pozwalają aktualizować istniejące rekordy i zachować powiązania zdjęć oraz wariantów.
- Import wymaga działającego sklepu, HTTPS i dostępu Webservice. Dodatkowe żądania sieciowe zwiększają czas operacji.
- Cały przebieg nie jest jedną transakcją. Błąd może pozostawić część zapisanych danych; po usunięciu przyczyny należy ponowić import. Raport podaje liczby rekordów utworzonych, zaktualizowanych i odrzuconych.

## Gdzie prześledzić implementację

1. [README — uruchamianie importu](../../README.md): polecenie inicjalizacji i opis ponownego uruchomienia.
2. [deploy/init-catalog.py](../../deploy/init-catalog.py): zacznij od `main()`, następnie przeczytaj `prepare_catalog()`, `prepare_images()` i `import_catalog()` — pokazują kolejność całego procesu.
3. [deploy/catalog_webservice.py](../../deploy/catalog_webservice.py): `Webservice` obsługuje HTTPS, XML i przesyłanie zdjęć; `sync_catalog()` synchronizuje kategorie i produkty; `sync_product()` zapisuje produkt, stan i zdjęcia. `source_marker()` oraz `existing_id()` odpowiadają za identyfikację rekordów.
4. [shop/import-catalog.php](../../shop/import-catalog.php): `runCatalogPhase()` realizuje fazy `--bootstrap` i `--finalize`, `catalogApiKey()` zarządza dostępem, a `saveMapping()` utrwala powiązania identyfikatorów.
5. [Testy klienta API](../../deploy/tests/test_catalog_webservice.py) i [testy inicjalizacji](../../deploy/tests/test_init_catalog.py): przykłady oczekiwanego zachowania, w tym ponownego wykorzystania zdjęć i aktualizacji stanu magazynowego.
