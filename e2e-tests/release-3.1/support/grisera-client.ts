import { AUTH_URL, Backend, backendById, KEYCLOAK_URL } from './environment';

export interface ApiResponse<T = any> {
    status: number;
    body: T;
}

export async function request<T = any>(
    method: string, url: string, options: { token?: string; json?: unknown; form?: Record<string, string> } = {},
): Promise<ApiResponse<T>> {
    const headers: Record<string, string> = {};
    if (options.token) headers.Authorization = `Bearer ${ options.token }`;
    if (options.json !== undefined) headers['Content-Type'] = 'application/json';
    const response = await fetch(url, {
        method,
        headers,
        body: options.form ? new URLSearchParams(options.form) : options.json !== undefined ? JSON.stringify(options.json) : undefined,
    });
    const text = await response.text();
    let body: any = text;
    try {
        body = JSON.parse(text);
    } catch {
        // odpowiedź bez treści JSON
    }
    return { status: response.status, body };
}

/** Klient REST backendu GRISERA działający w imieniu jednego użytkownika. */
export class GriseraClient {
    private constructor(readonly backend: Backend, readonly token: string, readonly userId: string) {}

    static async login(backend: Backend, user: { username: string; password: string }): Promise<GriseraClient> {
        const { status, body } = await request('POST', `${ KEYCLOAK_URL }/realms/grisera/protocol/openid-connect/token`, {
            form: { grant_type: 'password', client_id: 'grisera-ui', scope: 'openid', ...user },
        });
        if (status !== 200) throw new Error(`Logowanie ${ user.username }: HTTP ${ status } ${ JSON.stringify(body) }`);
        const claims = JSON.parse(Buffer.from(body.access_token.split('.')[1], 'base64url').toString());
        return new GriseraClient(backend, body.access_token, claims.sub);
    }

    call<T = any>(method: string, path: string, json?: unknown): Promise<ApiResponse<T>> {
        return request<T>(method, `${ backendById(this.backend).internalUrl }${ path }`, { token: this.token, json });
    }

    async create(path: string, json: unknown): Promise<any> {
        const { status, body } = await this.call('POST', path, json);
        if (status !== 200 || body.errors) throw new Error(`POST ${ path }: HTTP ${ status } ${ JSON.stringify(body) }`);
        return body;
    }

    /** Tworzy zbiór i nadaje rolę właściciela, tak jak robi to interfejs użytkownika. */
    async createDataset(name: string): Promise<string> {
        const dataset = await this.create('/datasets', { name, create_default_entities: false });
        const { status, body } = await request('POST', `${ AUTH_URL }/permissions`, {
            token: this.token, json: { userId: this.userId, datasetId: dataset.id, role: 'Owner' },
        });
        if (status !== 201) throw new Error(`Uprawnienia: HTTP ${ status } ${ JSON.stringify(body) }`);
        return dataset.id;
    }

    search(payload: Record<string, unknown>): Promise<ApiResponse> {
        return this.call('POST', '/search', { page: 1, limit: 100, ...payload });
    }
}
