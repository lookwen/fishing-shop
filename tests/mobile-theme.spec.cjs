const { test, expect } = require('@playwright/test');

test.use({ viewport: { width: 360, height: 900 }, isMobile: true, hasTouch: true });

async function expectNoPageOverflow(page) {
  await expect.poll(() => page.evaluate(() => {
    const root = document.documentElement;
    return root.scrollWidth - root.clientWidth;
  })).toBeLessThanOrEqual(1);
}

test('Motyw Flyhouse przy 360 px: baner, menu, katalog, produkt i koszyk', async ({ page }) => {
  await page.goto('./');
  const hero = page.locator('[data-fishing-carousel]');
  const activeBanner = hero.locator('[data-fishing-slide]:visible');
  await expect(activeBanner).toHaveCount(1);
  const banner = activeBanner.locator('img');
  await expect(banner).toBeVisible();
  await expect.poll(() => banner.evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
  await expectNoPageOverflow(page);
  await activeBanner.click();
  await expect(page.getByRole('heading', { name: 'Wędki muchowe', exact: true })).toBeVisible();

  const menu = page.getByRole('button', { name: 'Menu', exact: true });
  await expect(menu).toHaveAttribute('aria-expanded', 'false');
  await menu.click();
  await expect(menu).toHaveAttribute('aria-expanded', 'true');
  const categories = page.locator('#_mobile_top_menu');
  await expect(categories).toBeVisible();
  await expect(page.getByRole('textbox', { name: 'Szukaj w sklepie' })).toBeVisible();
  await categories.getByRole('link', { name: 'Kołowrotki muchowe', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Kołowrotki muchowe', exact: true })).toBeVisible();
  const links = page.locator('#products .product-title a');
  await expect(links.first()).toBeVisible();
  await expectNoPageOverflow(page);

  const candidates = await links.evaluateAll(elements => elements.map(link => link.href));
  const add = page.locator('button[data-button-action="add-to-cart"]');
  let chosen;
  for (const candidate of candidates) {
    await page.goto(candidate);
    await expect(add).toBeVisible();
    if (await add.isEnabled()) {
      chosen = await page.locator('h1').textContent();
      break;
    }
  }
  expect(chosen, 'Kategoria powinna zawierać produkt dostępny do zakupu').toBeTruthy();
  await expect(page.locator('.product-cover img:visible')).toBeVisible();
  await expectNoPageOverflow(page);
  await add.click();
  const dialog = page.locator('#blockcart-modal');
  await expect(dialog).toBeVisible();
  await dialog.locator('.cart-content-btn a').click();
  await expect(page.locator('.cart-item')).toHaveCount(1);
  await expect(page.locator('.cart-item')).toContainText(chosen.trim());
  await expect(page.locator('.cart-item input[name="product-quantity-spin"]')).toHaveValue('1');
  await expectNoPageOverflow(page);
});
