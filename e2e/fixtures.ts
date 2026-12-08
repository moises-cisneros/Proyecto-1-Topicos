import { test as base } from '@playwright/test';

export { expect } from '@playwright/test';

/**
 * The page loads its fonts from Google Fonts with a render-blocking stylesheet. A slow or
 * unreachable CDN would then hold the `load` event and time out page.goto, so the suite
 * aborts third-party font requests: the UI falls back to system fonts and the E2E result
 * depends only on the local stack.
 */
export const test = base.extend({
  page: async ({ page }, use) => {
    await page.route(/^https:\/\/fonts\.(googleapis|gstatic)\.com\//, (route) => route.abort());
    await use(page);
  },
});
