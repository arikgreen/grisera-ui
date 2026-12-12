import { defineConfig, devices } from '@playwright/test';

/**
 * Testy funkcjonalne wydania 3.1 (wyszukiwanie w wielu zbiorach danych, obsługa Neo4j).
 * Działają w izolowanym środowisku z docker-compose.release-3.1.yaml,
 * uruchamianym przez ./run-release-3.1-tests.sh functional
 */
export default defineConfig({
    testDir: './e2e-tests/release-3.1',
    globalSetup: './e2e-tests/release-3.1/support/global-setup.ts',
    outputDir: '/tmp/test-results',
    fullyParallel: false,
    workers: 1,
    retries: 0,
    forbidOnly: !!process.env.CI,
    timeout: 60 * 1000,
    expect: { timeout: 15 * 1000 },
    reporter: [
        ['list'],
        ['json', { outputFile: './release-3.1-report/functional-results.json' }],
    ],
    use: {
        baseURL: 'https://app.grisera.local',
        ignoreHTTPSErrors: true,
        storageState: '/tmp/release-3.1/auth-state.json',
        screenshot: 'only-on-failure',
        trace: 'retain-on-failure',
    },
    projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 1000 } } }],
});
