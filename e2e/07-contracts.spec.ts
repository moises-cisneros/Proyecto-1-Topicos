import { expect, test } from './fixtures';
import { AGENT_URL, API_URL } from './helpers';

test.describe('API & Agent Contract Smoke', () => {
  test('GET /health of API and Agent are UP', async ({ request }) => {
    const apiHealth = await request.get(`${API_URL}/health`);
    expect(apiHealth.status()).toBe(200);
    const apiBody = await apiHealth.json();
    expect(String(apiBody.status).toLowerCase()).toMatch(/ok|up|healthy/);
    expect(apiBody.model_loaded).toBe(true);
    expect(apiBody.database_connected).toBe(true);

    const agentHealth = await request.get(`${AGENT_URL}/health`);
    expect(agentHealth.status()).toBe(200);
    const agentBody = await agentHealth.json();
    expect(String(agentBody.status).toLowerCase()).toMatch(/ok|up|healthy/);
  });

  test('POST /agent/chat returns 422 on empty message and over-limit message', async ({
    request,
  }) => {
    const emptyRes = await request.post(`${AGENT_URL}/agent/chat`, {
      data: { message: '', history: [] },
    });
    expect(emptyRes.status()).toBe(422);

    const overLimitRes = await request.post(`${AGENT_URL}/agent/chat`, {
      data: { message: 'x'.repeat(1001), history: [] },
    });
    expect(overLimitRes.status()).toBe(422);
  });
});
