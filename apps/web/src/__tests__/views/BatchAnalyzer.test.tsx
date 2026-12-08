import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { BatchAnalyzer } from '@/components/BatchAnalyzer';
import * as api from '@/services/api';

vi.mock('@/services/api', async () => {
  const actual = await vi.importActual<typeof import('@/services/api')>('@/services/api');
  return {
    ...actual,
    predictBatchCsv: vi.fn(),
  };
});

describe('BatchAnalyzer', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  it('muestra la zona de carga CSV inicial y el botón de clasificar deshabilitado', () => {
    render(<BatchAnalyzer />);

    expect(screen.getByText('Ingesta Masiva de Datasets y Archivos CSV')).toBeInTheDocument();
    expect(screen.getByLabelText('Archivo CSV')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ejecutar Clasificación de Lote' })).toBeDisabled();
  });

  it('procesa un lote de muestra, muestra los KPIs, la tabla y permite filtrar e inspeccionar', async () => {
    const onInspectMessage = vi.fn();
    vi.mocked(api.predictBatchCsv).mockResolvedValueOnce({
      summary: {
        total: 2,
        spam_count: 1,
        ham_count: 1,
        spam_percentage: 50,
        avg_latency_ms: 8.5,
      },
      total_latency_ms: 17.0,
      predictions: [
        {
          text: 'Premio ganado reclama en http://fake.link',
          label: 'spam',
          spam_probability: 0.91,
          ham_probability: 0.09,
          risk_level: 'CRÍTICO',
          latency_ms: 9.0,
          detected_tokens: ['TOKEN_URL'],
        },
        {
          text: 'Nos vemos a las 5 en la oficina',
          label: 'ham',
          spam_probability: 0.04,
          ham_probability: 0.96,
          risk_level: 'BAJO',
          latency_ms: 8.0,
          detected_tokens: [],
        },
      ],
    });

    render(<BatchAnalyzer onInspectMessage={onInspectMessage} />);

    fireEvent.click(screen.getByRole('button', { name: 'Cargar Lote de Muestra (10 SMS)' }));
    const runBtn = screen.getByRole('button', { name: 'Ejecutar Clasificación de Lote' });
    expect(runBtn).toBeEnabled();

    fireEvent.click(runBtn);

    await waitFor(() => {
      expect(screen.getByText('Total Evaluados')).toBeInTheDocument();
    });

    expect(screen.getByText('1 (50%)')).toBeInTheDocument();
    expect(screen.getByText('8.50 ms')).toBeInTheDocument();
    expect(screen.getByText('Premio ganado reclama en http://fake.link')).toBeInTheDocument();
    expect(screen.getByText('Nos vemos a las 5 en la oficina')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Descargar CSV' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Descargar JSON' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Spam (1)' }));
    expect(screen.getByText('Premio ganado reclama en http://fake.link')).toBeInTheDocument();
    expect(screen.queryByText('Nos vemos a las 5 en la oficina')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Forense' }));
    expect(onInspectMessage).toHaveBeenCalledWith('Premio ganado reclama en http://fake.link');
  });

  it('muestra alerta de error si falla el procesamiento del lote', async () => {
    vi.mocked(api.predictBatchCsv).mockRejectedValueOnce(new Error('Fallo de red en lote'));

    render(<BatchAnalyzer />);

    fireEvent.click(screen.getByRole('button', { name: 'Cargar Lote de Muestra (10 SMS)' }));
    fireEvent.click(screen.getByRole('button', { name: 'Ejecutar Clasificación de Lote' }));

    await waitFor(() => {
      const alerts = screen.getAllByRole('alert');
      expect(alerts).toHaveLength(1);
      expect(alerts[0]).toHaveTextContent('Fallo de red en lote');
    });
  });

  it('anuncia exactamente una alerta al seleccionar un archivo que no es CSV', () => {
    render(<BatchAnalyzer />);

    const invalidFile = new File(['contenido'], 'payload.txt', { type: 'text/plain' });
    fireEvent.change(screen.getByLabelText('Archivo CSV'), {
      target: { files: [invalidFile] },
    });

    const alerts = screen.getAllByRole('alert');
    expect(alerts).toHaveLength(1);
    expect(alerts[0]).toHaveTextContent('El archivo seleccionado debe tener extensión .csv');
  });
});
