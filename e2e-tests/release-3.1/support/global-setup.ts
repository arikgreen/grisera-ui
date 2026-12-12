import { chromium, expect } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'fs';
import { BACKENDS, KEYCLOAK_URL, RUNTIME_DIR, USERS } from './environment';
import { request } from './grisera-client';
import { SeedData, seedBackend } from './test-data';

const ADMIN_API = `${ KEYCLOAK_URL }/admin/realms/grisera`;

async function adminToken(): Promise<string> {
    for (let attempt = 0; attempt < 60; attempt++) {
        try {
            const { status, body } = await request('POST', `${ KEYCLOAK_URL }/realms/master/protocol/openid-connect/token`, {
                form: {
                    grant_type: 'password', client_id: 'admin-cli',
                    username: process.env.KEYCLOAK_ADMIN!, password: process.env.KEYCLOAK_ADMIN_PASSWORD!,
                },
            });
            if (status === 200) return body.access_token;
        } catch {
            // Keycloak jeszcze się uruchamia
        }
        await new Promise(resolve => setTimeout(resolve, 2000));
    }
    throw new Error('Keycloak nie odpowiada');
}

async function configureKeycloak(): Promise<void> {
    const token = await adminToken();

    // Import realmu zna tylko http://localhost:3000; środowisko testowe działa pod app.grisera.local.
    const { body: [client] } = await request('GET', `${ ADMIN_API }/clients?clientId=grisera-ui`, { token });
    await request('PUT', `${ ADMIN_API }/clients/${ client.id }`, {
        token,
        json: {
            ...client,
            redirectUris: ['https://app.grisera.local/*'],
            webOrigins: ['https://app.grisera.local'],
            directAccessGrantsEnabled: true,
        },
    });

    for (const { username, password } of Object.values(USERS)) {
        const { status, body } = await request('POST', `${ ADMIN_API }/users`, {
            token,
            json: {
                username, email: username, firstName: 'Test', lastName: 'GRISERA', enabled: true, emailVerified: true,
                credentials: [{ type: 'password', value: password, temporary: false }],
            },
        });
        if (status !== 201 && status !== 409) throw new Error(`Użytkownik ${ username }: HTTP ${ status } ${ JSON.stringify(body) }`);
    }
}

async function saveBrowserSession(): Promise<void> {
    const browser = await chromium.launch();
    const context = await browser.newContext({ ignoreHTTPSErrors: true });
    const page = await context.newPage();
    await page.goto('https://app.grisera.local/');
    await page.getByPlaceholder('Username or email').fill(USERS.tester.username);
    await page.getByPlaceholder('Password').fill(USERS.tester.password);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page.getByText(USERS.tester.username).first()).toBeVisible({ timeout: 60_000 });
    await context.storageState({ path: `${ RUNTIME_DIR }/auth-state.json` });
    await browser.close();
}

export default async function globalSetup(): Promise<void> {
    mkdirSync(RUNTIME_DIR, { recursive: true });
    await configureKeycloak();

    const marker = `zqx${ Date.now().toString(36) }`;
    const datasets = {} as SeedData['datasets'];
    for (const { id } of BACKENDS) {
        datasets[id] = await seedBackend(id, marker);
    }
    writeFileSync(`${ RUNTIME_DIR }/seed.json`, JSON.stringify({ marker, datasets }));

    await saveBrowserSession();
}
