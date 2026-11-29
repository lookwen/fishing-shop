<?php

if (PHP_SAPI !== 'cli' || $argc !== 2) {
    exit(1);
}

$_SERVER['REQUEST_URI'] = '/';
require '/var/www/html/config/config.inc.php';
require __DIR__ . '/configure-d3.php';

function requireResult($condition, string $message): void
{
    if (!$condition) {
        throw new RuntimeException($message);
    }
}

function transaction(Db $db, callable $save)
{
    requireResult($db->execute('START TRANSACTION'), 'Cannot start transaction.');
    try {
        $result = $save();
        requireResult($db->execute('COMMIT'), 'Cannot commit transaction.');
        return $result;
    } catch (Throwable $error) {
        $db->execute('ROLLBACK');
        throw $error;
    }
}

function sourceKey(string ...$parts): string
{
    return hash('sha256', json_encode($parts, JSON_THROW_ON_ERROR));
}

function mappedId(Db $db, int $shop, string $kind, string $key): int
{
    return (int) $db->getValue(
        'SELECT entity_id FROM `' . _DB_PREFIX_ . 'fishing_catalog_source`'
        . " WHERE shop_id = $shop AND kind = '" . pSQL($kind)
        . "' AND source_key = '" . pSQL($key) . "'",
        false
    );
}

function saveMapping(Db $db, int $shop, string $kind, string $key, int $id): void
{
    requireResult($db->insert('fishing_catalog_source', [
        'shop_id' => $shop,
        'kind' => pSQL($kind),
        'source_key' => pSQL($key),
        'entity_id' => $id,
    ], false, false, Db::ON_DUPLICATE_KEY), "Cannot save $kind mapping.");
}

function removeDemoProducts(Db $db, int $shop): int
{
    // Stock PrestaShop 8.2.8 fashion fixtures, grouped by original manufacturer.
    $references = [
        'Studio Design' => [1, 3, 11, 12, 13, 14, 15, 16, 17],
        'Graphic Corner' => [5, 6, 7, 8, 9, 10, 18, 19, 20],
        '' => [21],
    ];
    $prefix = _DB_PREFIX_;
    $rows = $db->executeS(
        "SELECT p.id_product, p.reference, COALESCE(m.name, '') AS manufacturer, s.name AS supplier,
                EXISTS(SELECT 1 FROM `{$prefix}order_detail` o WHERE o.product_id = p.id_product) AS ordered
         FROM `{$prefix}product` p
         JOIN `{$prefix}product_shop` ps USING (id_product)
         JOIN `{$prefix}supplier` s USING (id_supplier)
         LEFT JOIN `{$prefix}manufacturer` m USING (id_manufacturer)
         WHERE ps.id_shop = $shop AND p.weight = 0.300000
           AND p.reference REGEXP '^demo_[0-9]+$'
           AND NOT EXISTS (SELECT 1 FROM `{$prefix}fishing_catalog_source` f
                           WHERE f.kind = 'product' AND f.entity_id = p.id_product)",
        true,
        false
    );
    requireResult(is_array($rows), 'Cannot check installer demo products.');
    $removed = 0;
    foreach ($rows as $row) {
        $number = (int) substr($row['reference'], 5);
        $supplier = in_array($number, [1, 3, 5, 6, 7], true) ? 'Fashion supplier' : 'Accessories supplier';
        if (
            $row['reference'] !== "demo_$number"
            || !in_array($number, $references[$row['manufacturer']] ?? [], true)
            || $row['supplier'] !== $supplier
        ) {
            continue;
        }
        $product = new Product((int) $row['id_product'], false, null, $shop);
        if ($row['ordered']) {
            foreach (Product::getProductAttributesIds((int) $product->id) as $combination) {
                StockAvailable::setQuantity($product->id, (int) $combination['id_product_attribute'], 0, $shop, false);
            }
            StockAvailable::setQuantity($product->id, 0, 0, $shop, false);
            if ($product->active) {
                $product->active = false;
                requireResult($product->update(), "Cannot disable {$row['reference']}.");
            }
            fwrite(STDERR, "Demo product {$row['reference']} hidden and preserved for order history.\n");
            continue;
        }
        requireResult($product->delete(), "Cannot delete {$row['reference']}.");
        ++$removed;
    }
    return $removed;
}

function ensureCatalogMappings(Db $db): void
{
    requireResult($db->execute(
        'CREATE TABLE IF NOT EXISTS `' . _DB_PREFIX_ . 'fishing_catalog_source` (
            shop_id INT UNSIGNED NOT NULL,
            kind VARCHAR(8) CHARACTER SET ascii NOT NULL,
            source_key CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            entity_id INT UNSIGNED NOT NULL,
            PRIMARY KEY (shop_id, kind, source_key)
        ) ENGINE=InnoDB'
    ), 'Cannot initialize source mappings.');
}

function catalogApiKey(string $action): void
{
    $secret = getenv('PRESTASHOP_WEBSERVICE_KEY');
    requireResult(is_string($secret) && preg_match('/^[a-zA-Z0-9]{32}$/D', $secret), 'Invalid importer Webservice key.');
    $label = 'Fishing Shop catalog import';
    $db = Db::getInstance();
    $id = WebserviceKey::getIdFromKey($secret);
    if ($action === '--revoke') {
        if ($id) {
            $account = new WebserviceKey($id);
            if ($account->description === $label) {
                transaction($db, static function () use ($db, $id, $account) {
                    $previous = Configuration::get('FISHING_CATALOG_SEARCH_ORIGINAL');
                    if ($previous !== false) {
                        requireResult(
                            Configuration::updateValue('PS_SEARCH_INDEXATION', (int) $previous)
                            && Configuration::deleteByName('FISHING_CATALOG_SEARCH_ORIGINAL'),
                            'Cannot restore automatic search indexing.'
                        );
                    }
                    requireResult(
                        $account->deleteAssociations()
                        && $db->delete('webservice_account_shop', "id_webservice_account = $id")
                        && $db->delete('webservice_account', "id_webservice_account = $id"),
                        'Cannot revoke importer Webservice access.'
                    );
                });
            }
        }
        return;
    }

    requireResult(!$id, 'This Webservice key already belongs to an account. Use a dedicated, unused key.');
    requireResult(!$db->getValue(
        'SELECT id_webservice_account FROM `' . _DB_PREFIX_ . 'webservice_account`'
        . " WHERE description = '" . pSQL($label) . "'",
        false
    ), 'Another catalog import owns temporary Webservice access.');
    // WebserviceKey::add/delete log the raw key. Keep temporary credentials out of shop logs.
    $resources = [
        'categories' => ['GET', 'POST', 'PATCH'],
        'products' => ['GET', 'POST', 'PATCH'],
        'images' => ['POST', 'PUT'],
        'stock_availables' => ['PATCH'],
        'countries' => ['GET'],
        'languages' => ['GET'],
        'taxes' => ['GET', 'POST'],
        'tax_rule_groups' => ['GET', 'POST'],
        'tax_rules' => ['GET', 'POST'],
    ];
    $permissions = array_map(static fn ($methods) => array_fill_keys($methods, 1), $resources);
    transaction($db, static function () use ($db, $secret, $label, $permissions) {
        requireResult($db->insert('webservice_account', [
            'key' => pSQL($secret),
            'description' => pSQL($label),
            'active' => 1,
        ]), 'Cannot create importer Webservice account.');
        $id = (int) $db->Insert_ID();
        requireResult(
            $id && $db->insert('webservice_account_shop', [
                'id_webservice_account' => $id,
                'id_shop' => (int) Context::getContext()->shop->id,
            ]) && WebserviceKey::setPermissionForAccount($id, $permissions)
            && Configuration::updateValue('PS_WEBSERVICE', 1)
            && Configuration::updateValue('FISHING_CATALOG_SEARCH_ORIGINAL', (int) Configuration::get('PS_SEARCH_INDEXATION'))
            && Configuration::updateValue('PS_SEARCH_INDEXATION', 0),
            'Cannot configure importer Webservice permissions.'
        );
    });
}

function catalogContext(): array
{
    $context = Context::getContext();
    $shop = (int) Configuration::get('PS_SHOP_DEFAULT');
    Shop::setContext(Shop::CONTEXT_SHOP, $shop);
    $context->shop = new Shop($shop);
    $context->language = new Language((int) Configuration::get('PS_LANG_DEFAULT'));
    $context->currency = new Currency((int) Configuration::get('PS_CURRENCY_DEFAULT'), null, $shop);
    $context->country = new Country((int) Country::getByIso('PL'));
    requireResult($context->currency->iso_code === 'PLN', 'Initialize the Polish storefront first.');
    return [$context, $shop];
}

function runCatalogPhase(Db $db, string $action): void
{
    [$context, $shop] = catalogContext();
    if ($action === '--revoke') {
        catalogApiKey($action);
        return;
    }
    $catalog = json_decode(stream_get_contents(STDIN), true, 512, JSON_THROW_ON_ERROR);
    $source = $catalog['source']['base_url'];
    ensureCatalogMappings($db);

    if ($action === '--bootstrap') {
        $mappings = [];
        foreach (['categories' => 'category', 'products' => 'product'] as $resource => $kind) {
            $mappings[$resource] = [];
            foreach ($catalog[$resource] as $entry) {
                $id = $entry['source_id'];
                $previous = mappedId($db, $shop, $kind, sourceKey($source, $id));
                if ($previous && $db->getValue('SELECT id_' . $kind . ' FROM `' . _DB_PREFIX_ . $kind
                    . "_shop` WHERE id_$kind = $previous AND id_shop = $shop", false)) {
                    $mappings[$resource][$id] = $previous;
                }
            }
            $mappings[$resource] = (object) $mappings[$resource];
        }
        $domain = getenv('PS_DOMAIN');
        $home = (int) Configuration::get('PS_HOME_CATEGORY');
        requireResult($domain && $home && Configuration::get('PS_TAX'), 'Missing local shop domain, root category or taxes.');
        catalogApiKey($action);
        echo json_encode(['domain' => $domain, 'home' => $home, 'mappings' => $mappings], JSON_THROW_ON_ERROR) . PHP_EOL;
        return;
    }
    requireResult($action === '--finalize' || $action === '--d3-merchandising', 'Unknown catalog phase.');
    $d3 = loadD3Demo($catalog);
    if ($action === '--d3-merchandising') {
        $count = configureD3Merchandising($db, $shop, (int) $context->currency->id, $catalog, $d3, true);
        echo json_encode(['d3_promotions' => $count], JSON_THROW_ON_ERROR) . PHP_EOL;
        return;
    }

    $categories = [];
    $products = [];
    transaction($db, static function () use ($db, $shop, $source, $catalog, &$categories, &$products) {
        foreach (['categories' => 'category', 'products' => 'product'] as $resource => $kind) {
            $ids = [];
            foreach ($catalog[$resource] as $entry) {
                $id = $entry['source_id'];
                $entity = (int) ($entry['webservice_id'] ?? 0);
                requireResult($entity > 0, "Missing Webservice mapping for $id.");
                saveMapping($db, $shop, $kind, sourceKey($source, $id), $entity);
                $ids[$id] = $entity;
            }
            if ($kind === 'category') {
                $categories = $ids;
            } else {
                $products = $ids;
            }
        }
    });

    $languages = Language::getIDs(false, $shop);
    $entries = array_column($catalog['products'], null, 'source_id');
    foreach ($d3['combinations'] as $id => $variants) {
        $product = new Product($products[$id], false, null, $shop);
        requireResult(Validate::isLoadedObject($product), "Missing Webservice product $id.");
        transaction($db, static function () use ($db, $shop, $source, $product, $entries, $id, $variants, $languages) {
            configureD3Combinations($db, $shop, $source, $product, $entries[$id], $variants, $languages);
        });
    }
    $removed = removeDemoProducts($db, $shop);
    configureCatalogNavigation($db, $shop, $categories);
    $counts = [
        'demo_removed' => $removed,
        'd3_promotions' => configureD3Merchandising($db, $shop, (int) $context->currency->id, $catalog, $d3),
        'd3_products_with_combinations' => count($d3['combinations']),
    ];
    requireResult(Search::indexation(true), 'Cannot update the product search index.');
    echo json_encode($counts, JSON_THROW_ON_ERROR) . PHP_EOL;
}

function configureCatalogNavigation(Db $db, int $shop, array $categories): void
{
    $prefix = _DB_PREFIX_;
    // Work from the leaves of the known installer tree to preserve any populated branch.
    foreach ([8 => 'home-accessories', 7 => 'stationery', 5 => 'women', 4 => 'men', 9 => 'art', 6 => 'accessories', 3 => 'clothes'] as $id => $slug) {
        $isEmptyDemoCategory = $db->getValue("SELECT c.id_category FROM `{$prefix}category` c
            JOIN `{$prefix}category_lang` cl ON cl.id_category = c.id_category
            WHERE c.id_category = $id AND cl.id_shop = $shop AND cl.link_rewrite = '" . pSQL($slug) . "'
            AND NOT EXISTS (SELECT 1 FROM `{$prefix}category` child WHERE child.id_parent = c.id_category AND child.active = 1)
            AND NOT EXISTS (SELECT 1 FROM `{$prefix}category_product` cp
                JOIN `{$prefix}product_shop` ps ON ps.id_product = cp.id_product AND ps.id_shop = $shop AND ps.active = 1
                WHERE cp.id_category = c.id_category)");
        if ($isEmptyDemoCategory) {
            $category = new Category($id, null, $shop);
            $category->active = false;
            requireResult($category->update(), 'Cannot hide an empty installer category.');
        }
    }

    if ($categories) {
        $ids = implode(',', array_map('intval', $categories));
        $home = (int) Configuration::get('PS_HOME_CATEGORY');
        $roots = $db->executeS("SELECT id_category FROM `{$prefix}category`
            WHERE id_category IN ($ids) AND id_parent = $home AND active = 1 ORDER BY position, id_category");
        requireResult($roots, 'Cannot find active catalog roots.');
        $menuItems = array_map(static fn ($row) => 'CAT' . (int) $row['id_category'], $roots);
        $about = (int) Configuration::get('FISHING_CMS_ABOUT');
        if ($about) {
            $menuItems[] = 'CMS' . $about;
        }
        requireResult(
            Configuration::updateValue('MOD_BLOCKTOPMENU_ITEMS', implode(',', $menuItems)),
            'Cannot configure catalog navigation.'
        );

        $featured = (int) $db->getValue("SELECT cp.id_category FROM `{$prefix}category_product` cp
            JOIN `{$prefix}product_shop` ps ON ps.id_product = cp.id_product AND ps.id_shop = $shop AND ps.active = 1
            JOIN `{$prefix}category` c ON c.id_category = cp.id_category AND c.active = 1
            WHERE cp.id_category IN ($ids)
            GROUP BY cp.id_category ORDER BY COUNT(*) DESC, cp.id_category");
        if ($featured) {
            requireResult(Configuration::updateValue('HOME_FEATURED_CAT', $featured), 'Cannot configure home page products.');
            $module = Module::getInstanceByName('ps_featuredproducts');
            if ($module && $module->active) {
                $module->_clearCache('module:ps_featuredproducts/views/templates/hook/ps_featuredproducts.tpl');
            }
        }
    }

    // Category hooks clear the module's cached menu tree after the catalog is ready.
    $menu = Module::getInstanceByName('ps_mainmenu');
    if ($menu && $menu->active) {
        $menu->hookActionObjectCategoryUpdateAfter([]);
    }
}

try {
    $db = Db::getInstance();
    $lock = pSQL('fishing-catalog:' . substr(hash('sha256', _DB_NAME_ . ':' . _DB_PREFIX_), 0, 40));
    requireResult((int) $db->getValue("SELECT GET_LOCK('$lock', 0)", false) === 1, 'Another catalog import is running.');
    try {
        runCatalogPhase($db, $argv[1]);
    } finally {
        $db->getValue("SELECT RELEASE_LOCK('$lock')", false);
    }
} catch (Throwable $error) {
    fwrite(STDERR, 'Catalog initialization failed: ' . $error->getMessage() . PHP_EOL);
    exit(1);
}
