import { test, expect } from '@playwright/test';

test.describe('Math AI E2E', () => {
  test('should load the login page when unauthenticated', async ({ page }) => {
    await page.goto('/login');
    await expect(page).toHaveTitle(/Advanced Math AI/i);
    await expect(page.locator('text=Welcome to Math AI')).toBeVisible();
    await expect(page.locator('button:has-text("Continue with Google")')).toBeVisible();
  });
});
