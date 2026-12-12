import { expect, test } from '@playwright/test';
import { BACKENDS, backendById, USERS } from './support/environment';
import { GriseraClient, request } from './support/grisera-client';
import { knownDefect } from './support/known-defects';
import { EXPECTED, readSeedData, SeedData } from './support/test-data';

const datasetIds = (seed: SeedData, backend: 'mongo' | 'neo4j') => {
    const { alfa, beta, foreign } = seed.datasets[backend];
    return { alfa: alfa.id, beta: beta.id, foreign: foreign.id };
};

for (const backend of BACKENDS) {
    test.describe(`Wyszukiwanie w wielu zbiorach – API [${ backend.label }]`, () => {
        let seed: SeedData;
        let client: GriseraClient;
        let ids: ReturnType<typeof datasetIds>;

        test.beforeEach(async () => {
            seed = readSeedData();
            ids = datasetIds(seed, backend.id);
            client = await GriseraClient.login(backend.id, USERS.tester);
        });

        test('API-01 Odpowiedź łączy wyniki wielu zbiorów i podaje nazwę zbioru', async () => {
            const { status, body } = await client.search({ dataset_ids: [ids.alfa, ids.beta], text: seed.marker });
            expect(status).toBe(200);
            expect(body).toMatchObject({ total: EXPECTED.accessible, page: 1, limit: 100 });
            const perDataset = (id: string) => body.results.filter(result => result.dataset_id === id);
            expect(perDataset(ids.alfa)).toHaveLength(EXPECTED.alfa.total);
            expect(perDataset(ids.beta)).toHaveLength(EXPECTED.beta.total);
            expect(perDataset(ids.alfa)[0].dataset_name).toBe(seed.datasets[backend.id].alfa.name);
        });

        test('API-02 Zbiory bez uprawnień są pomijane', async () => {
            const onlyForeign = await client.search({ dataset_ids: [ids.foreign], text: seed.marker });
            expect(onlyForeign.status).toBe(200);
            expect(onlyForeign.body.total).toBe(0);

            const mixed = await client.search({ dataset_ids: [ids.beta, ids.foreign], text: seed.marker });
            expect(mixed.body.total).toBe(EXPECTED.beta.total);

            const owner = await GriseraClient.login(backend.id, USERS.stranger);
            const asOwner = await owner.search({ dataset_ids: [ids.foreign], text: seed.marker });
            expect(asOwner.body.total).toBe(EXPECTED.foreign.total);
        });

        test('API-03 Żądanie bez tokenu lub z błędnym tokenem jest odrzucane', async () => {
            const url = `${ backendById(backend.id).internalUrl }/search`;
            const json = { dataset_ids: [ids.alfa], text: seed.marker };
            expect((await request('POST', url, { json })).status).toBe(403);
            expect((await request('POST', url, { json, token: 'niepoprawny.token.jwt' })).status).toBe(403);
        });

        test('API-04 Niepoprawne parametry stronicowania dają kod 422', async () => {
            for (const invalid of [{ limit: 0 }, { limit: 101 }, { page: 0 }]) {
                const { status } = await client.search({ dataset_ids: [ids.alfa], text: seed.marker, ...invalid });
                expect(status, JSON.stringify(invalid)).toBe(422);
            }
        });

        test('API-05 Znaki specjalne wyrażeń regularnych są traktowane dosłownie', async () => {
            const total = async (text: string) => (await client.search({ dataset_ids: [ids.alfa], text })).body.total;
            expect(await total(`${ seed.marker }-a.b(c)*`)).toBe(1);
            expect(await total(`${ seed.marker }-a.`)).toBe(1);
            expect(await total(`${ seed.marker }-.*`)).toBe(0);
        });

        test('API-06 Strona poza zakresem jest pusta, ale zachowuje łączną liczbę trafień', async () => {
            const { body } = await client.search({ dataset_ids: [ids.alfa, ids.beta], text: seed.marker, page: 50, limit: 10 });
            expect(body.total).toBe(EXPECTED.accessible);
            expect(body.results).toEqual([]);
        });
    });
}

test.describe('Zgodność wyszukiwania między bazami', () => {
    test('API-07 Obie bazy zwracają te same encje dla tych samych danych', async () => {
        const seed = readSeedData();
        const perCollection = async (backend: 'mongo' | 'neo4j') => {
            const client = await GriseraClient.login(backend, USERS.tester);
            const { alfa, beta } = datasetIds(seed, backend);
            const { body } = await client.search({ dataset_ids: [alfa, beta], text: seed.marker });
            return body.results.map(result => `${ result.dataset_name }/${ result.collection }`).sort();
        };
        expect(await perCollection('neo4j')).toEqual(await perCollection('mongo'));
    });

    test('API-08 Scenariusz i nagranie są wyszukiwane po właściwościach dodatkowych w obu bazach', async () => {
        knownDefect('D-4');
        // Fraza nie zawiera wspólnego markera, aby nowe encje nie zmieniły wyników innych testów.
        const phrase = `bodziec-${ Date.now() }`;
        const found: Record<string, string[]> = {};
        for (const backend of BACKENDS) {
            const client = await GriseraClient.login(backend.id, USERS.tester);
            const datasetId = await client.createDataset(`Zgodność ${ phrase }`);
            const properties = { additional_properties: [{ key: 'stimulus', value: phrase }] };
            await client.create(`/recordings?dataset_id=${ datasetId }`, properties);
            await client.create(`/scenarios?dataset_id=${ datasetId }`, { ...properties, activity_executions: [] });
            const { body } = await client.search({ dataset_ids: [datasetId], text: phrase });
            found[backend.id] = body.results.map(result => result.collection).sort();
        }
        expect(found).toEqual({ mongo: ['recordings', 'scenarios'], neo4j: ['recordings', 'scenarios'] });
    });
});
