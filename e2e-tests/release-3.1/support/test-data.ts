import { readFileSync } from 'fs';
import { Backend, RUNTIME_DIR, USERS } from './environment';
import { GriseraClient } from './grisera-client';

export interface SeededDataset {
    id: string;
    name: string;
}

export interface SeedData {
    /** Unikalna fraza obecna we wszystkich encjach utworzonych w danym przebiegu. */
    marker: string;
    datasets: Record<Backend, { alfa: SeededDataset; beta: SeededDataset; foreign: SeededDataset }>;
}

/** Liczba encji zawierających frazę `marker` w każdym ze zbiorów. */
export const EXPECTED = {
    alfa: { activities: 13, participants: 1, experiments: 1, total: 15 },
    beta: { activities: 3, participants: 1, experiments: 0, total: 4 },
    foreign: { total: 2 },
    accessible: 19,
};

export const readSeedData = (): SeedData => JSON.parse(readFileSync(`${ RUNTIME_DIR }/seed.json`, 'utf-8'));

const activity = (name: string, description: string) => ({
    activity: 'individual',
    additional_properties: [{ key: 'name', value: name }, { key: 'description', value: description }],
});

export async function seedBackend(backend: Backend, marker: string) {
    const tester = await GriseraClient.login(backend, USERS.tester);
    const stranger = await GriseraClient.login(backend, USERS.stranger);

    const create = async (client: GriseraClient, label: string): Promise<SeededDataset> => {
        const name = `${ label } ${ marker }`;
        return { id: await client.createDataset(name), name };
    };
    const alfa = await create(tester, 'Alfa');
    const beta = await create(tester, 'Beta');
    const foreign = await create(stranger, 'Obcy');

    for (let i = 1; i <= 12; i++) {
        await tester.create(`/activities?dataset_id=${ alfa.id }`, activity(`Zadanie ${ i }`, `Opis ${ marker } numer ${ i }`));
    }
    await tester.create(`/activities?dataset_id=${ alfa.id }`, activity('Znaki specjalne', `${ marker }-a.b(c)*`));
    await tester.create(`/participants?dataset_id=${ alfa.id }`, { name: `Kowalska ${ marker }`, sex: 'female' });
    await tester.create(`/experiments?dataset_id=${ alfa.id }`, { experiment_name: `Eksperyment ${ marker }`, additional_properties: [] });

    for (let i = 1; i <= 3; i++) {
        await tester.create(`/activities?dataset_id=${ beta.id }`, activity(`Zadanie B${ i }`, `Opis ${ marker } numer B${ i }`));
    }
    await tester.create(`/participants?dataset_id=${ beta.id }`, { name: `Nowak ${ marker }`, sex: 'male' });

    for (let i = 1; i <= 2; i++) {
        await stranger.create(`/activities?dataset_id=${ foreign.id }`, activity(`Obce ${ i }`, `Opis ${ marker } obcy ${ i }`));
    }
    return { alfa, beta, foreign };
}
