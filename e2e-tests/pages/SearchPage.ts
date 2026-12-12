import { expect, Locator, Page, Request } from '@playwright/test';
import { BasePage } from './BasePage';

export class SearchPage extends BasePage {
    constructor(page: Page) {
        super(page);
    }

    async visit(): Promise<void> {
        const datasetsLoaded = this.page.waitForResponse(
            response => response.request().method() === 'GET' && /\/datasets\?/.test(response.url()),
        );
        await this.page.goto('/search');
        await datasetsLoaded;
        await expect(this.searchField).toBeVisible();
    }

    get searchField(): Locator {
        return this.page.getByLabel('What are you looking for?');
    }

    get searchButton(): Locator {
        return this.page.getByRole('button', { name: 'Search', exact: true });
    }

    get rows(): Locator {
        return this.page.locator('.v-data-table tbody tr:not(.v-data-table__empty-wrapper)');
    }

    get emptyMessage(): Locator {
        return this.page.getByText('No results found. Adjust query or filters.');
    }

    /** Wpisuje frazę, uruchamia wyszukiwanie i zwraca wysłane żądanie. */
    async search(text: string): Promise<Request> {
        await this.searchField.fill(text);
        const response = this.waitForSearch();
        await this.searchButton.click();
        return (await response).request();
    }

    waitForSearch() {
        return this.page.waitForResponse(
            response => response.request().method() === 'POST' && new URL(response.url()).pathname === '/search',
        );
    }

    async selectDatasets(...names: string[]): Promise<void> {
        await this.selectOptions('Select Datasets *', names);
    }

    async selectCollections(...names: string[]): Promise<void> {
        await this.selectOptions('Filter Collections', names);
    }

    async expectTotal(total: number): Promise<void> {
        await expect(this.page.getByText(`Search Results (${ total })`)).toBeVisible();
    }

    /** Wartości kolumny (od 0: zbiór, kolekcja, ID dokumentu, fragment). */
    async column(index: number): Promise<string[]> {
        const values = await this.rows.locator(`td:nth-child(${ index + 1 })`).allInnerTexts();
        return values.map(value => value.trim());
    }

    async resetFilters(): Promise<void> {
        await this.page.getByRole('button', { name: 'Reset Filters' }).click();
    }

    async setPageSize(size: number): Promise<void> {
        await this.page.locator('.v-data-footer__select .v-select__slot').click();
        await this.activeMenu.getByText(String(size), { exact: true }).click();
    }

    async nextPage(): Promise<void> {
        await this.page.getByRole('button', { name: 'Next page' }).click();
    }

    private get activeMenu(): Locator {
        return this.page.locator('.menuable__content__active');
    }

    private async selectOptions(label: string, names: string[]): Promise<void> {
        const select = this.page.locator('.v-select', { has: this.page.locator('label', { hasText: label }) });
        await select.locator('.v-select__slot').click();
        for (const name of names) {
            await this.activeMenu.locator('.v-list-item').filter({ has: this.page.getByText(name, { exact: true }) }).click();
        }
        await this.page.keyboard.press('Escape');
        await expect(this.activeMenu).toHaveCount(0);
    }
}
