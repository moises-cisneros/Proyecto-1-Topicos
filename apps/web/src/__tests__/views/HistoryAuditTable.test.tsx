import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { HistoryAuditTable } from '@/components/HistoryAuditTable';
import * as api from '@/services/api';

vi.mock('@/services/api', async () => {
  const actual = await vi.importActual<typeof import('@/services/api')>('@/services/api');
  return {
    ...actual,
    getHistory: vi.fn(),
  };
});

describe('HistoryAuditTable', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it('muestra EmptyState cuando no hay registros en el historial', async () => {
    vi.mocked(api.getHistory).mockResolvedValueOnce({
      total: 0,
      limit: 10,
      offset: 0,
      records: [],
    });

    render(<HistoryAuditTable />);

    expect(screen.getByLabelText('Cargando historial de eventos')).toHaveAttribute(
      'aria-busy',
      'true',
    );

    await waitFor(() => {
      expect(
        screen.getByText(/No se han registrado auditorías de inferencia aún/i),
      ).toBeInTheDocument();
    });
  });

  it('renderiza la tabla de historial y dispara onSelectMessage al inspeccionar', async () => {
    const onSelectMessage = vi.fn();
    vi.mocked(api.getHistory).mockResolvedValueOnce({
      total: 2,
      limit: 10,
      offset: 0,
      records: [
        {
          id: 42,
          message_text: 'Banco: clave expirada ingrese en http://mal.test',
          prediction: 'spam',
          probability_spam: 0.964,
          probability_ham: 0.036,
          risk_level: 'CRÍTICO',
          detected_tokens: ['TOKEN_URL'],
          latency_ms: 11.2,
          created_at: '2026-12-06T01:00:00Z',
        },
        {
          id: 41,
          message_text: 'Recordatorio de cita médica a las 10:00',
          prediction: 'ham',
          probability_spam: 0.031,
          probability_ham: 0.969,
          risk_level: 'BAJO',
          detected_tokens: [],
          latency_ms: 6.4,
          created_at: '2026-12-06T00:50:00Z',
        },
      ],
    });

    render(<HistoryAuditTable onSelectMessage={onSelectMessage} />);

    await waitFor(() => {
      expect(screen.getByText('#42')).toBeInTheDocument();
    });

    expect(screen.getByText('SPAM / FRAUDE')).toBeInTheDocument();
    expect(screen.getByText('LEGÍTIMO')).toBeInTheDocument();
    expect(screen.getByText('96.4%')).toBeInTheDocument();
    expect(screen.getByText('TOKEN_URL')).toBeInTheDocument();

    const inspectButtons = screen.getAllByRole('button', { name: 'Inspeccionar en el analizador' });
    fireEvent.click(inspectButtons[0]);
    expect(onSelectMessage).toHaveBeenCalledWith(
      'Banco: clave expirada ingrese en http://mal.test',
    );
  });

  it('muestra error de servicio y permite reintentar', async () => {
    vi.mocked(api.getHistory)
      .mockRejectedValueOnce(new Error('DB offline'))
      .mockResolvedValueOnce({ total: 0, limit: 10, offset: 0, records: [] });

    render(<HistoryAuditTable />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'No se pudo sincronizar el registro de actividad desde el servidor.',
      );
    });

    fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }));

    await waitFor(() => {
      expect(
        screen.getByText(/No se han registrado auditorías de inferencia aún/i),
      ).toBeInTheDocument();
    });
  });
});
