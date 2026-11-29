# ADR-003: Przechowywanie zdjęć poza repozytorium Git

Data zapisu: 2026-11-29

## Kontekst

Katalog produktów wymaga lokalnych zdjęć, które można przygotować na innym komputerze i zaimportować do PrestaShop. Przechowywanie wielu plików graficznych w historii Git zwiększa rozmiar repozytorium. Korzystanie wyłącznie z adresów sklepu źródłowego uzależnia dostępność zdjęć od zewnętrznego serwera.

## Rozważane opcje

- Zapisywanie wszystkich zdjęć bezpośrednio w Git: wspólna wersja kodu i obrazów, ale rosnąca historia plików binarnych i większy rozmiar klonowania.
- Pobieranie zdjęć ze źródła przy każdym przygotowaniu środowiska: brak archiwum do utrzymywania, ale zależność od dostępności źródła i koszt ponownych pobrań.
- Lokalne pliki poza Git, archiwum ZIP udostępniane przez GitHub Releases oraz trwały wolumen sklepu: możliwość odtwarzania zdjęć i ponownego użycia lokalnych plików.

## Decyzja

Przechowujemy przygotowane zdjęcia poza Git, domyślnie w `scraper-results/images/`. Scraper zapisuje JPEG o dłuższym boku 800–1600 pikseli i rozmiarze do 300 000 bajtów. Nazwa pliku powstaje z pierwszych 24 znaków skrótu SHA-256 identyfikatora produktu i adresu zdjęcia. Jest to identyfikator pochodzenia, a nie suma kontrolna zawartości obrazu.

Do przenoszenia zestawu zdjęć używamy `product-images.zip` z wpisami `images/<identyfikator>.jpg`, udostępnianego przez GitHub Releases. Adres archiwum ustawia się przez `CATALOG_IMAGES_ARCHIVE_URL` lub argument `--archive-url` importera.

Importer wykorzystuje poprawne pliki z `deploy/cache/catalog/images/` oraz `scraper-results/images/`. Jeśli zestaw jest niekompletny, próbuje odtworzyć pliki z archiwum, a pozostałe braki pobiera ze źródła. Pliki są sprawdzane pod względem formatu, wymiarów i rozmiaru. Poprawnie przygotowane obrazy pozostają w cache do kolejnych uruchomień.

Zdjęcia trafiają do PrestaShop przez Webservice API. Pliki używane przez sklep przechowuje trwały wolumen `shop_data` zamontowany pod `/var/www/html`. Kopia plików sklepu wykonywana przez mechanizm backupu obejmuje również zdjęcia. Archiwum wejściowe scrapera nie zastępuje pełnej kopii sklepu i jego bazy.

## Konsekwencje

- Zdjęcia i ZIP nie powiększają historii Git; ich ścieżki są wykluczone w `.gitignore`.
- Nowe środowisko może przygotować zdjęcia z archiwum bez ponownego pobierania całego zestawu ze sklepu źródłowego.
- Cache ogranicza pobieranie i przygotowywanie plików, ale obecny importer nadal przesyła zdjęcia do API przy ponownym imporcie.
- Po zmianie katalogu trzeba utrzymywać zgodność archiwum z eksportem JSON. Brak plików lokalnych i archiwum oznacza zależność od dostępności źródła.
- Usunięcie kontenera nie usuwa zdjęć zapisanych w wolumenie. Usunięcie samego wolumenu wymaga odtworzenia backupu albo ponownego importu.
- Skrót w nazwie nie wykrywa zmiany zawartości zdjęcia pod tym samym adresem; lokalny poprawny plik może wymagać ręcznego odświeżenia.


