import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { NLPStepViewer } from '@/components/NLPStepViewer';
import * as api from '@/services/api';

vi.mock('@/services/api', async () => {
  const actual = await vi.importActual<typeof import('@/services/api')>('@/services/api');
  return {
    ...actual,
    debugNLP: vi.fn(),
  };
});

const MOCK_DEBUG: api.NLPDebugResponse = {
  original: 'URGENTE ingrese a http://phish.test',
  normalized: 'urgente ingrese a TOKEN_URL',
  tokens: ['urgente', 'ingrese', 'a', 'TOKEN_URL'],
  no_stopwords: ['urgente', 'ingrese', 'TOKEN_URL'],
  stemmed_or_lemmatized: ['urgent', 'ingres', 'TOKEN_URL'],
  tfidf_top_features: [{ feature: 'TOKEN_URL', weight: 0.85 }],
};

describe('NLPStepViewer', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it('muestra EmptyState inicial con botón para cargar muestra forense', () => {
    render(<NLPStepViewer />);

    expect(screen.getByText(/Inspector Forense de Señales Lingüísticas/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Cargar Muestra Forense' })).toBeInTheDocument();
  });

  it('carga la traza forense y permite navegar por las 5 pestañas de StepTabs', async () => {
    vi.mocked(api.debugNLP).mockResolvedValueOnce(MOCK_DEBUG);

    render(<NLPStepViewer currentText="URGENTE ingrese a http://phish.test" />);

    await waitFor(() => {
      expect(screen.getByText('urgente ingrese a TOKEN_URL')).toBeInTheDocument();
    });

    expect(screen.getByRole('tab', { name: '01. Normalización' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: '02. Tokens' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: '03. Léxico Activo' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: '04. Morfología' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: '05. Pesos TF-IDF' })).toBeInTheDocument();

    const weightsTab = screen.getByRole('tab', { name: '05. Pesos TF-IDF' });
    fireEvent.mouseDown(weightsTab);
    fireEvent.click(weightsTab);

    expect(screen.getByText('0.8500')).toBeInTheDocument();
  });

  it('muestra alerta de error si falla debugNLP', async () => {
    vi.mocked(api.debugNLP).mockRejectedValueOnce(new Error('Error NLP'));

    render(<NLPStepViewer currentText="Mensaje de prueba" />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'No fue posible obtener la traza forense del mensaje analizado.',
      );
    });
  });
});
