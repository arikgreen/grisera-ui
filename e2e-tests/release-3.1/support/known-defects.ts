import { test } from '@playwright/test';

/** Defekty wykryte przez testy wydania 3.1. Po naprawie usuń wywołanie knownDefect() w teście. */
export const DEFECTS = {
    'D-1': 'Pusta fraza: interfejs wysyła text=null, a model SearchIn wymaga napisu, więc API odpowiada 422',
    'D-2': 'Ikona przy wyniku prowadzi do /datasets/:id/:collection, a router nie ma takiej trasy (pusta strona)',
    'D-3': 'Backend Neo4j zwraca we fragmencie nazwę encji zamiast dopasowanego tekstu',
    'D-4': 'MongoDB nie przeszukuje additional_properties nagrań i scenariuszy, a Neo4j tak – wyniki są różne',
};

/** Oznacza test jako oczekiwanie nieudany; jeśli defekt zniknie, Playwright zgłosi błąd. */
export function knownDefect(id: keyof typeof DEFECTS, condition = true): void {
    if (condition) {
        test.info().annotations.push({ type: 'defect', description: `${ id }: ${ DEFECTS[id] }` });
    }
    test.fail(condition, `${ id }: ${ DEFECTS[id] }`);
}
