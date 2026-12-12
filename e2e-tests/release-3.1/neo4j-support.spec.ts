import { expect, test } from '@playwright/test';
import { BackendSwitch } from '../pages/BackendSwitch';
import { SearchPage } from '../pages/SearchPage';
import { backendById, USERS } from './support/environment';
import { GriseraClient, request } from './support/grisera-client';
import { readSeedData } from './support/test-data';

const MONGO = backendById('mongo');
const NEO4J = backendById('neo4j');

test.describe('Obsługa bazy Neo4j – interfejs', () => {
    test('NEO-01 Domyślnie aktywna jest baza MongoDB', async ({ page }) => {
        const datasets = page.waitForRequest(request => /\/datasets\?/.test(request.url()));
        await page.goto('/datasets');
        await new BackendSwitch(page).expectActive('MongoDB');
        expect(new URL((await datasets).url()).host).toBe(MONGO.apiHost);
    });

    test('NEO-02 Po przełączeniu na Neo4j dane pochodzą z backendu Neo4j', async ({ page }) => {
        const seed = readSeedData();
        await page.goto('/search');
        const datasets = page.waitForRequest(request => /\/datasets\?/.test(request.url()) && request.url().includes(NEO4J.apiHost));
        await new BackendSwitch(page).select('Neo4j');
        await datasets;
        await expect(page).toHaveURL(/\/datasets$/);
        await expect(page.getByTestId(`dataset-card-${ seed.datasets.neo4j.alfa.id }`)).toBeVisible();
        await expect(page.getByTestId(`dataset-card-${ seed.datasets.mongo.alfa.id }`)).toHaveCount(0);
    });

    test('NEO-03 Wybór bazy jest zachowywany po odświeżeniu strony', async ({ page }) => {
        await page.goto('/datasets');
        await new BackendSwitch(page).select('Neo4j');
        const datasets = page.waitForRequest(request => /\/datasets\?/.test(request.url()));
        await page.reload();
        expect(new URL((await datasets).url()).host).toBe(NEO4J.apiHost);
        await new BackendSwitch(page).expectActive('Neo4j');
    });

    test('NEO-04 Przełączenie bazy czyści wybrany zbiór danych', async ({ page }) => {
        const { alfa } = readSeedData().datasets.mongo;
        await page.goto('/datasets');
        await page.getByTestId(`dataset-card-${ alfa.id }`).getByRole('button', { name: 'Select' }).click();
        await expect(page.locator('.v-app-bar')).toContainText(alfa.name);
        await new BackendSwitch(page).select('Neo4j');
        await expect(page.locator('.v-app-bar')).toContainText('Select a dataset');
    });

    test('NEO-05 Powrót na MongoDB przywraca zbiory z MongoDB', async ({ page }) => {
        const seed = readSeedData();
        const backendSwitch = new BackendSwitch(page);
        await page.goto('/search');
        await backendSwitch.select('Neo4j');
        await expect(page.getByTestId(`dataset-card-${ seed.datasets.neo4j.alfa.id }`)).toBeVisible();
        await page.goto('/search');
        await backendSwitch.select('MongoDB');
        await expect(page.getByTestId(`dataset-card-${ seed.datasets.mongo.alfa.id }`)).toBeVisible();
    });

    test('NEO-06 Zbiór utworzony w interfejsie trafia tylko do Neo4j i jest dostępny w wyszukiwarce', async ({ page }) => {
        const name = `Nowy ${ readSeedData().marker }`;
        await page.goto('/datasets');
        await new BackendSwitch(page).select('Neo4j');
        await page.goto('/datasets');
        await page.getByRole('button', { name: 'Create New Dataset' }).click();
        await page.getByLabel('Dataset Name').fill(name);
        const created = page.waitForResponse(response => response.request().method() === 'POST' && /\/datasets/.test(response.url()));
        await page.getByRole('button', { name: 'Create Dataset' }).click();
        const response = await created;
        expect(new URL(response.url()).host).toBe(NEO4J.apiHost);
        const { id } = await response.json();
        await expect(page.getByTestId(`dataset-card-${ id }`)).toBeVisible({ timeout: 30_000 });

        const searchPage = new SearchPage(page);
        await searchPage.visit();
        await searchPage.selectDatasets(name);
        await searchPage.selectCollections('modalities');
        await searchPage.search('heart rate');
        await expect(searchPage.rows).not.toHaveCount(0);

        const mongo = await GriseraClient.login('mongo', USERS.tester);
        expect((await mongo.call('GET', '/datasets')).body.datasets.map(dataset => dataset.id)).not.toContain(id);
    });
});

test.describe('Obsługa bazy Neo4j – API', () => {
    let client: GriseraClient;

    test.beforeEach(async () => {
        client = await GriseraClient.login('neo4j', USERS.tester);
    });

    test('NEO-07 Backend zgłasza gotowość i rodzaj bazy', async () => {
        const { status, body } = await request('GET', `${ NEO4J.internalUrl }/health`);
        expect(status).toBe(200);
        expect(body).toEqual({ status: 'ok', backend: 'neo4j' });
    });

    const entities = [
        { collection: 'experiments', field: 'experiment_name', extra: { additional_properties: [] } },
        { collection: 'participants', field: 'name', extra: { sex: 'female', date_of_birth: '1990-05-17' } },
        { collection: 'activities', field: 'activity', extra: { additional_properties: [{ key: 'name', value: 'Test' }] } },
        // API nie udostępnia usuwania kanałów.
        { collection: 'channels', field: 'description', extra: { type: 'EEG', additional_properties: [] }, deletable: false },
    ];
    for (const { collection, field, extra, deletable = true } of entities) {
        test(`NEO-08 Pełny cykl życia encji: ${ collection }`, async () => {
            const { id: datasetId } = readSeedData().datasets.neo4j.beta;
            const path = (id = '') => `/${ collection }${ id && `/${ id }` }?dataset_id=${ datasetId }`;

            const { id } = await client.create(path(), { [field]: 'wersja pierwsza', ...extra });
            const created = await client.call('GET', path(id));
            expect(created.status).toBe(200);
            expect(created.body).toMatchObject({ id, [field]: 'wersja pierwsza', ...extra });

            expect((await client.call('PUT', path(id), { [field]: 'wersja druga', ...extra })).status).toBe(200);
            expect((await client.call('GET', path(id))).body[field]).toBe('wersja druga');
            expect((await client.call('GET', path())).body[collection].map(entity => entity.id)).toContain(id);

            if (!deletable) return;
            expect((await client.call('DELETE', path(id))).status).toBe(200);
            expect((await client.call('GET', path(id))).status).toBe(404);
        });
    }

    test('NEO-09 Encje są izolowane między zbiorami i użytkownikami', async () => {
        const { alfa, beta, foreign } = readSeedData().datasets.neo4j;
        const inAlfa = (await client.call('GET', `/activities?dataset_id=${ alfa.id }`)).body.activities;
        const inBeta = (await client.call('GET', `/activities?dataset_id=${ beta.id }`)).body.activities;
        expect(inAlfa).toHaveLength(13);
        expect(inBeta).toHaveLength(3);
        expect((await client.call('GET', `/activities/${ inAlfa[0].id }?dataset_id=${ beta.id }`)).status).toBe(404);
        expect((await client.call('GET', `/activities?dataset_id=${ foreign.id }`)).status).toBe(403);
    });

    test('NEO-10 Usunięcie zbioru usuwa jego encje z wyników wyszukiwania', async () => {
        const phrase = `usuwany-${ readSeedData().marker }`;
        const datasetId = await client.createDataset(`Do usunięcia ${ phrase }`);
        await client.create(`/experiments?dataset_id=${ datasetId }`, { experiment_name: phrase });
        expect((await client.search({ dataset_ids: [datasetId], text: phrase })).body.total).toBe(1);
        expect((await client.call('DELETE', `/datasets/${ datasetId }?dataset_id=${ datasetId }`)).status).toBe(200);
        expect((await client.search({ dataset_ids: [datasetId], text: phrase })).body.total).toBe(0);
    });
});
