import { expect, Locator, Page } from '@playwright/test';

/** Przełącznik bazy danych (MongoDB / Neo4j) w górnym pasku aplikacji. */
export class BackendSwitch {
    constructor(private page: Page) {}

    button(label: string): Locator {
        return this.page.locator('.v-app-bar .v-btn-toggle').getByRole('button', { name: label });
    }

    async select(label: string): Promise<void> {
        if (!await this.isActive(label)) {
            await this.button(label).click();
        }
        await this.expectActive(label);
    }

    async expectActive(label: string): Promise<void> {
        await expect(this.button(label)).toHaveClass(/v-btn--active/);
    }

    private async isActive(label: string): Promise<boolean> {
        await expect(this.button(label)).toBeVisible();
        return /v-btn--active/.test(await this.button(label).getAttribute('class') ?? '');
    }
}
