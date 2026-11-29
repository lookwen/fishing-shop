FROM prestashop/prestashop:8.2.8-8.1-apache

RUN command -v openssl && command -v curl \
    && a2enmod ssl \
    && a2dissite 000-default \
    && printf '%s\n' 'zend.exception_ignore_args=On' > "$PHP_INI_DIR/conf.d/fishing-safe-errors.ini"

COPY shop/apache-local.conf /etc/apache2/sites-available/fishing-shop.conf
COPY shop/configure-local-shop.php /usr/local/share/fishing-shop/configure-local-shop.php
COPY shop/import-catalog.php /usr/local/share/fishing-shop/import-catalog.php
COPY shop/configure-d3.php shop/d3-demo.json /usr/local/share/fishing-shop/
COPY shop/configure-storefront.php shop/storefront-pages.php /usr/local/share/fishing-shop/
COPY shop/modules/fishingstorefront /usr/local/share/fishing-shop/fishingstorefront
COPY shop/themes/fishingclassic /usr/local/share/fishing-shop/fishingclassic
COPY --chmod=755 deploy/init-shop.sh /tmp/init-scripts/50-fishing-shop

RUN sed -i 's/\r$//' /tmp/init-scripts/50-fishing-shop \
    && a2ensite fishing-shop
