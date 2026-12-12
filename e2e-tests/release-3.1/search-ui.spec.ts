import { expect, test } from '@playwright/test';
import { BackendSwitch } from '../pages/BackendSwitch';
import { SearchPage } from '../pages/SearchPage';
import { BACKENDS } from './support/environment';
import { knownDefect } from './support/known-defects';
import { EXPECTED, readSeedData, SeedData } from './support/test-data';

for (const backend of BACKENDS) {
    test.describe(`Wyszukiwanie w wielu zbiorach – interfejs [${ backend.label }]`, () => {
        let searchPage: SearchPage;
        let seed: SeedData;
        let alfa: string;
        let beta: string;

        test.beforeEach(async ({ page }) => {
            seed = readSeedData();
            alfa = seed.datasets[backend.id].alfa.name;
            beta = seed.datasets[backend.id].beta.name;
            await page.goto('/datasets');
            await new BackendSwitch(page).select(backend.label);
            searchPage = new SearchPage(page);
            await searchPage.visit();
        });

        test('UI-01 Wyszukiwanie w dwóch wybranych zbiorach zwraca wyniki z obu', async () => {
            await searchPage.selectDatasets(alfa, beta);
            await searchPage.search(`Opis ${ seed.marker }`);
            await searchPage.setPageSize(25);
            await searchPage.expectTotal(15);
            await expect(searchPage.rows).toHaveCount(15);
            expect(new Set(await searchPage.column(0))).toEqual(new Set([alfa, beta]));
        });

        test('UI-02 Bez wyboru zbioru przeszukiwane są wszystkie dostępne zbiory', async () => {
            await searchPage.search(seed.marker);
            await searchPage.expectTotal(EXPECTED.accessible);
        });

        test('UI-03 Wybór jednego zbioru ogranicza wyniki do tego zbioru', async () => {
            await searchPage.selectDatasets(beta);
            await searchPage.search(seed.marker);
            await searchPage.expectTotal(EXPECTED.beta.total);
            await expect(searchPage.rows).toHaveCount(EXPECTED.beta.total);
            expect(new Set(await searchPage.column(0))).toEqual(new Set([beta]));
        });

        test('UI-04 Filtr kolekcji ogranicza wyniki do wybranych kolekcji', async () => {
            await searchPage.selectCollections('participants', 'experiments');
            await searchPage.search(seed.marker);
            await searchPage.expectTotal(3);
            await expect(searchPage.rows).toHaveCount(3);
            expect(new Set(await searchPage.column(1))).toEqual(new Set(['participants', 'experiments']));
        });

        test('UI-05 Wyszukiwanie klawiszem Enter nie rozróżnia wielkości liter', async () => {
            await searchPage.searchField.fill(`KOWALSKA ${ seed.marker.toUpperCase() }`);
            const response = searchPage.waitForSearch();
            await searchPage.searchField.press('Enter');
            await response;
            await searchPage.expectTotal(1);
            expect(await searchPage.column(1)).toEqual(['participants']);
        });

        test('UI-06 Brak trafień wyświetla komunikat o pustym wyniku', async () => {
            await searchPage.search(`${ seed.marker }-nie-istnieje`);
            await searchPage.expectTotal(0);
            await expect(searchPage.emptyMessage).toBeVisible();
        });

        test('UI-07 Stronicowanie zwraca rozłączne i kompletne strony wyników', async () => {
            await searchPage.search(seed.marker);
            await searchPage.expectTotal(EXPECTED.accessible);
            await expect(searchPage.rows).toHaveCount(10);
            const firstPage = await searchPage.column(2);

            const response = searchPage.waitForSearch();
            await searchPage.nextPage();
            expect((await response).request().postDataJSON()).toMatchObject({ page: 2, limit: 10 });
            await expect(searchPage.rows).toHaveCount(EXPECTED.accessible - 10);
            const secondPage = await searchPage.column(2);

            expect(new Set([...firstPage, ...secondPage]).size).toBe(EXPECTED.accessible);
        });

        test('UI-08 Przycisk Reset Filters czyści filtry, frazę i wyniki', async ({ page }) => {
            await searchPage.selectDatasets(alfa);
            await searchPage.selectCollections('activities');
            await searchPage.search(seed.marker);
            await searchPage.expectTotal(EXPECTED.alfa.activities);

            await searchPage.resetFilters();
            await searchPage.expectTotal(0);
            await expect(searchPage.searchField).toHaveValue('');
            await expect(page.locator('.v-select .v-chip')).toHaveCount(0);
        });

        test('UI-09 Fragment wyniku zawiera wyszukiwaną frazę', async () => {
            knownDefect('D-3', backend.id === 'neo4j');
            await searchPage.selectDatasets(beta);
            await searchPage.selectCollections('activities');
            await searchPage.search(seed.marker);
            await expect(searchPage.rows).toHaveCount(EXPECTED.beta.activities);
            for (const snippet of await searchPage.column(3)) {
                expect(snippet).toContain(seed.marker);
            }
        });

        test('UI-10 Wyszukiwanie z pustą frazą zwraca zawartość wybranego zbioru', async () => {
            knownDefect('D-1');
            await searchPage.selectDatasets(beta);
            await searchPage.selectCollections('activities');
            const response = searchPage.waitForSearch();
            await searchPage.searchButton.click();
            expect((await response).status()).toBe(200);
            await searchPage.expectTotal(EXPECTED.beta.activities);
        });

        test('UI-11 Ikona przy wyniku otwiera istniejący widok kolekcji', async ({ page }) => {
            knownDefect('D-2');
            await searchPage.selectDatasets(beta);
            await searchPage.selectCollections('activities');
            await searchPage.search(seed.marker);
            await searchPage.rows.first().locator('.mdi-open-in-new').click();
            await expect(page).not.toHaveURL(/\/search$/);
            await expect(page.locator('.v-main .container').first()).toBeVisible();
        });
    });
}
