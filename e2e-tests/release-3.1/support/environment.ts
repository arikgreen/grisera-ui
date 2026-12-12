export type Backend = 'mongo' | 'neo4j';

export const BACKENDS: { id: Backend; label: string; apiHost: string; internalUrl: string }[] = [
    { id: 'mongo', label: 'MongoDB', apiHost: 'api.grisera.local', internalUrl: 'http://api-ms' },
    { id: 'neo4j', label: 'Neo4j', apiHost: 'api-neo4j.grisera.local', internalUrl: 'http://api-ms-neo4j' },
];

export const backendById = (id: Backend) => BACKENDS.find(backend => backend.id === id)!;

export const KEYCLOAK_URL = 'http://keycloak:8080';
export const AUTH_URL = 'http://auth-ms:3000/api';
export const RUNTIME_DIR = '/tmp/release-3.1';

/** Konta istnieją tylko w jednorazowym Keycloaku środowiska testowego. */
export const USERS = {
    tester: { username: 'tester@example.com', password: 'tester@example.com' },
    stranger: { username: 'stranger@example.com', password: 'stranger@example.com' },
};
