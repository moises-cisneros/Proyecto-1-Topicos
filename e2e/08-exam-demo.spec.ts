import fs from 'node:fs';
import path from 'node:path';
import { expect, test } from './fixtures';
import { clearAgentChatIfNeeded, ROUTE_LABELS, switchTab } from './helpers';

interface ExamAgentCase {
  id: string;
  prompt: string;
  history: Array<{ role: 'user' | 'agent'; content: string }>;
  expected_route: 'analyze' | 'question' | 'missing_info' | 'out_of_scope';
  expected_label: 'spam' | 'ham' | null;
  reserved: 'exam' | 'demo';
  notes?: string;
}

const EXAM_AGENT_PATH = path.resolve(process.cwd(), 'ml/data/exam/exam_agent.json');

function loadDemoCases(): ExamAgentCase[] | null {
  if (!fs.existsSync(EXAM_AGENT_PATH)) {
    return null;
  }
  const raw = JSON.parse(fs.readFileSync(EXAM_AGENT_PATH, 'utf-8')) as {
    cases?: ExamAgentCase[];
  };
  return (raw.cases || []).filter((c) => c.reserved === 'demo');
}

const demoCases = loadDemoCases();

test.describe('Agent Exam Demo Cases through UI', () => {
  // These tests assert routes chosen by a live LLM, which is nondeterministic. Retries
  // absorb that variance; a test that only passes on retry is reported as flaky.
  test.describe.configure({ retries: 2 });

  if (!demoCases) {
    test('skips when ml/data/exam/exam_agent.json does not exist yet', () => {
      test.skip(true, 'ml/data/exam/exam_agent.json does not exist yet');
    });
  } else {
    for (const examCase of demoCases) {
      test(`${examCase.id} (${examCase.expected_route})`, async ({ page }) => {
        test.setTimeout(90_000);
        // The chat UI builds its own history; a demo case must be replayable from one prompt.
        expect(
          examCase.history,
          `${examCase.id} has history; demo cases must be single-turn`,
        ).toHaveLength(0);

        await page.goto('/');
        await switchTab(page, 'Asistente');
        await clearAgentChatIfNeeded(page);

        const composer = page.getByLabel('Mensaje para el asistente');
        await composer.fill(examCase.prompt);
        await page.getByRole('button', { name: 'Enviar' }).click();

        const aside = page.locator('aside');
        const expectedRouteLabel = ROUTE_LABELS[examCase.expected_route];
        await expect(aside.getByText(expectedRouteLabel, { exact: true })).toBeVisible({
          timeout: 75_000,
        });

        if (examCase.expected_label === 'spam') {
          await expect(page.getByText('SPAM / Phishing detectado')).toBeVisible();
        } else if (examCase.expected_label === 'ham') {
          await expect(page.getByText('Mensaje legítimo (HAM)')).toBeVisible();
        }
      });
    }
  }
});
