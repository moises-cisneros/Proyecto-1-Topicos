import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MessageAnalyzer } from '@/components/MessageAnalyzer';
import * as api from '@/services/api';

vi.mock('@/services/api', async () => {
  const actual = await vi.importActual<typeof import('@/services/api')>('@/services/api');
  return {
    ...actual,
    predictMessage: vi.fn(),
  };
});

describe('MessageAnalyzer', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it('muestra el estado inicial con campo vacío, ejemplos rápidos y veredicto en espera', () => {
    render(<MessageAnalyzer />);

    expect(screen.getByLabelText('Mensaje SMS a Examinar:')).toHaveValue('');
    expect(screen.getByRole('button', { name: 'Cargar Legítimo' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Cargar Amenaza' })).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Ejecutar Diagnóstico de Amenaza' }),
    ).toBeInTheDocument();
    expect(screen.getByText('A LA ESPERA')).toBeInTheDocument();
  });

  it('muestra alerta de validación si se intenta analizar un mensaje vacío', () => {
    render(<MessageAnalyzer />);

    fireEvent.click(screen.getByRole('button', { name: 'Ejecutar Diagnóstico de Amenaza' }));

    expect(screen.getByRole('alert')).toHaveTextContent(
      'Por favor, ingrese un mensaje de texto para ejecutar el análisis.',
    );
    expect(screen.getByLabelText('Mensaje SMS a Examinar:')).toHaveAttribute(
      'aria-invalid',
      'true',
    );
  });

  it('analiza un mensaje y muestra el veredicto de amenaza, probabilidad, riesgo y tokens', async () => {
    const onAnalyzeSuccess = vi.fn();
    vi.mocked(api.predictMessage).mockResolvedValueOnce({
      label: 'spam',
      spam_probability: 0.942,
      ham_probability: 0.058,
      risk_level: 'CRÍTICO',
      latency_ms: 14.2,
      detected_tokens: ['TOKEN_URL', 'TOKEN_TEL'],
    });

    render(<MessageAnalyzer onAnalyzeSuccess={onAnalyzeSuccess} />);

    fireEvent.change(screen.getByLabelText('Mensaje SMS a Examinar:'), {
      target: { value: 'URGENTE: su cuenta fue bloqueada, ingrese a http://phish.test' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Ejecutar Diagnóstico de Amenaza' }));

    await waitFor(() => {
      expect(screen.getByText('AMENAZA CONFIRMADA')).toBeInTheDocument();
    });

    expect(screen.getByText('94.2%')).toBeInTheDocument();
    expect(screen.getByText('CRÍTICO')).toBeInTheDocument();
    expect(screen.getByText('TOKEN_URL')).toBeInTheDocument();
    expect(screen.getByText('TOKEN_TEL')).toBeInTheDocument();
    expect(screen.getByText('Latencia: 14.2 ms')).toBeInTheDocument();
    expect(onAnalyzeSuccess).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: 'Es Correcto' }));
    expect(screen.getByText('✓ Veredicto Confirmado')).toBeInTheDocument();
  });

  it('muestra estado de error de servicio cuando falla la petición', async () => {
    vi.mocked(api.predictMessage).mockRejectedValueOnce(new Error('Servicio no disponible'));

    render(<MessageAnalyzer />);

    fireEvent.change(screen.getByLabelText('Mensaje SMS a Examinar:'), {
      target: { value: 'Hola, confirmamos tu cita mañana.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Ejecutar Diagnóstico de Amenaza' }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Servicio no disponible');
    });
  });
});
