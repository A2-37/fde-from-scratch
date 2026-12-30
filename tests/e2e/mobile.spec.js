import { test, expect, ROUTES, seedProgress } from './fixtures.js';

// Compare with the configured width: in mobile emulation window.innerWidth grows with overflowing content.
async function expectNoSidewaysScroll(page) {
  const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(scrollWidth).toBeLessThanOrEqual(page.viewportSize().width);
}

for (const width of [412, 390, 360, 320]) {
  test.describe(`mobile layout has no horizontal scroll at ${width}px`, () => {
    test.use({ viewport: { width, height: 839 } });
    for (const route of ROUTES) {
      test(route, async ({ page }) => {
        await page.goto(route);
        await expect(page.locator('#app h1').first()).toBeVisible();
        await expectNoSidewaysScroll(page);
      });
    }
  });
}

// The journey renders its route map only once a track is saved, so check that state too.
test('mobile journey with a saved track has no horizontal scroll', async ({ page }) => {
  await seedProgress(page, { fde_role: 'mid', fde_onboarded: true });
  await page.goto('#/journey');
  await expect(page.locator('.dg-transit')).toBeVisible();
  await expectNoSidewaysScroll(page);
});

test('mobile tab bar navigates', async ({ page }) => {
  await page.goto('#/');
  await expect(page.locator('#tabbar')).toBeVisible();
  await page.locator('#tabbar').getByRole('link', { name: /Labs/ }).click();
  await expect(page).toHaveURL(/#\/labs$/);
});

test.describe('diagrams on a 390px wide phone', () => {
  test.use({ viewport: { width: 390, height: 839 } });

  // One page of each kind that has a diagram.
  for (const route of ['#/', '#/labs/simulator/sim_airgap_bank', '#/labs/cases/cs_ontology', '#/playbooks/palantir', '#/orientation/fde-vs-other-roles',
    '#/orientation/your-first-90-days', '#/orientation/field-triage', '#/orientation/proving-impact']) {
    test(`text is at least 10px on ${route}`, async ({ page }) => {
      await page.goto(route);
      const texts = page.locator('.dg-canvas svg text');
      await expect(texts.first()).toBeAttached();
      const sizes = await texts.evaluateAll((els) => els.map((el) => {
        const { a, b } = el.getScreenCTM(); // both, because an axis label can be turned on its side
        return parseFloat(getComputedStyle(el).fontSize) * Math.hypot(a, b);
      }));
      expect(Math.min(...sizes)).toBeGreaterThanOrEqual(10);
      await expectNoSidewaysScroll(page);
    });
  }

  test('a chosen stage scrolls into view, and stays there after a redraw', async ({ page }) => {
    await page.goto('#/');
    const canvas = page.getByRole('region', { name: 'The five-stage deployment loop (scrolls sideways)' });
    await expect(canvas).toHaveAttribute('tabindex', '0');
    const active = canvas.locator('.dg-node.is-active .dg-label');
    await page.locator('#dg-lifecycle').getByRole('button', { name: /^05/ }).click();
    await expect(active).toBeInViewport({ ratio: 1 });
    const left = await canvas.evaluate((el) => el.scrollLeft);
    expect(left).toBeGreaterThan(0);
    await page.locator('#dg-lifecycle').getByRole('button', { name: /^05/ }).click();
    expect(await canvas.evaluate((el) => el.scrollLeft)).toBe(left);
  });

  test('a diagram that fits is not a tab stop', async ({ page }) => {
    await page.goto('#/');
    await expect(page.locator('.dg-canvas')).toHaveAttribute('tabindex', '0');
    await page.setViewportSize({ width: 1280, height: 839 });
    await expect(page.locator('.dg-canvas')).not.toHaveAttribute('tabindex');
  });
});
