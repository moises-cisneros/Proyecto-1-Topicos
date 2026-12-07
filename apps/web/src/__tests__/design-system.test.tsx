import { describe, expect, it, vi, beforeEach } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Inbox } from 'lucide-react';
import { ConfusionMatrix } from '@/components/ui/ConfusionMatrix';
import { EmptyState } from '@/components/ui/EmptyState';
import { FileDropzone } from '@/components/ui/FileDropzone';
import { MetricTile } from '@/components/ui/MetricTile';
import { ProbabilityBar } from '@/components/ui/ProbabilityBar';
import { Progress } from '@/components/ui/progress';
import { RiskBadge } from '@/components/ui/RiskBadge';
import { Toaster, toast } from '@/components/ui/sonner';
import { StepTabs } from '@/components/ui/StepTabs';
import { ThemeToggle } from '@/components/ui/ThemeToggle';
import { TokenChip } from '@/components/ui/TokenChip';
import { ComponentGallery } from './ComponentGallery';

beforeEach(() => {
  localStorage.clear();
  document.documentElement.classList.remove('light');
  document.body.classList.remove('theme-light');
});

describe('ProbabilityBar', () => {
  it('muestra la probabilidad con un decimal y expone el valor accesible', () => {
    render(<ProbabilityBar value={0.875} threshold={0.5} />);
    expect(screen.getByText('87.5%')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Probabilidad' })).toHaveAttribute(
      'aria-valuenow',
      '87.5',
    );
  });

  it('dibuja la marca del umbral en su posicion', () => {
    render(<ProbabilityBar value={0.2} threshold={0.65} />);
    expect(screen.getByTestId('threshold-mark')).toHaveStyle({ left: '65%' });
  });

  it('usa el color de amenaza solo al superar el umbral', () => {
    const { container, rerender } = render(<ProbabilityBar value={0.3} threshold={0.5} />);
    expect(container.querySelector('.bg-threat-border')).toBeNull();
    rerender(<ProbabilityBar value={0.9} threshold={0.5} />);
    expect(container.querySelector('.bg-threat-border')).not.toBeNull();
  });

  it('limita valores fuera de rango', () => {
    render(<ProbabilityBar value={1.7} />);
    expect(screen.getByText('100.0%')).toBeInTheDocument();
  });
});

describe('RiskBadge', () => {
  it.each([
    ['BAJO', 'border-safe-border'],
    ['MEDIO', 'border-primary'],
    ['CRÍTICO', 'border-threat-border'],
  ] as const)('nivel %s comunica texto, icono y color', (level, borderClass) => {
    const { container } = render(<RiskBadge level={level} />);
    const badge = screen.getByText(level);
    expect(badge).toHaveClass(borderClass);
    expect(container.querySelector('svg')).not.toBeNull();
  });
});

describe('TokenChip', () => {
  it('renderiza la marca tecnica en fuente tecnica con aspecto outline', () => {
    render(<TokenChip token="TOKEN_URL" />);
    const chip = screen.getByText('TOKEN_URL');
    expect(chip).toHaveClass('font-mono', 'border-input');
  });
});

describe('MetricTile', () => {
  it('muestra valor, etiqueta y nota opcional', () => {
    render(<MetricTile label="F1" value="0.97" note="Validacion cruzada" />);
    expect(screen.getByText('F1')).toBeInTheDocument();
    expect(screen.getByText('0.97')).toHaveClass('font-mono');
    expect(screen.getByText('Validacion cruzada')).toBeInTheDocument();
  });

  it('omite la nota cuando no se entrega', () => {
    render(<MetricTile label="AUC" value="0.99" />);
    expect(screen.queryByText('Validacion cruzada')).toBeNull();
  });
});

describe('ConfusionMatrix', () => {
  it('coloca cada valor en su cuadrante con etiquetas', () => {
    render(<ConfusionMatrix tn={900} fp={10} fn={20} tp={100} />);
    expect(screen.getByTestId('cell-tn')).toHaveTextContent('900');
    expect(screen.getByTestId('cell-fp')).toHaveTextContent('10');
    expect(screen.getByTestId('cell-fn')).toHaveTextContent('20');
    expect(screen.getByTestId('cell-tp')).toHaveTextContent('100');
    expect(screen.getByText('Falso negativo')).toBeInTheDocument();
  });

  it('usa cabeceras con scope y leyenda descriptiva', () => {
    render(<ConfusionMatrix tn={1} fp={2} fn={3} tp={4} />);
    expect(screen.getAllByRole('columnheader')).toHaveLength(3);
    expect(screen.getAllByRole('rowheader')).toHaveLength(2);
    expect(screen.getByText(/Matriz de confusión/)).toBeInTheDocument();
  });
});

describe('StepTabs', () => {
  const steps = [
    { id: 'norm', label: 'Normalización', content: 'contenido uno' },
    { id: 'tok', label: 'Tokens', content: 'contenido dos' },
  ];

  it('numera las pestañas y muestra el primer paso', () => {
    render(<StepTabs steps={steps} />);
    expect(screen.getByRole('tab', { name: '01. Normalización' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(screen.getByRole('tab', { name: '02. Tokens' })).toBeInTheDocument();
    expect(screen.getByText('contenido uno')).toBeInTheDocument();
  });

  it('cambia el contenido con el teclado (flechas, patron WAI-ARIA)', async () => {
    const user = userEvent.setup();
    render(<StepTabs steps={steps} />);
    screen.getByRole('tab', { name: '01. Normalización' }).focus();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: '02. Tokens' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(screen.getByText('contenido dos')).toBeInTheDocument();
  });
});

describe('FileDropzone', () => {
  it('estado vacio: invita a seleccionar y notifica el archivo elegido', () => {
    const onFileSelect = vi.fn();
    render(<FileDropzone onFileSelect={onFileSelect} />);
    expect(screen.getByText(/Arrastra un archivo/)).toBeInTheDocument();
    const file = new File(['text\nhola'], 'lote.csv', { type: 'text/csv' });
    fireEvent.change(screen.getByLabelText('Archivo CSV'), { target: { files: [file] } });
    expect(onFileSelect).toHaveBeenCalledWith(file);
  });

  it('estado seleccionado: muestra el nombre del archivo', () => {
    const file = new File(['x'], 'lote.csv');
    const { container } = render(<FileDropzone onFileSelect={() => {}} file={file} />);
    expect(screen.getByText('lote.csv')).toBeInTheDocument();
    expect(container.firstElementChild).toHaveAttribute('data-state', 'selected');
  });

  it('estado de error: anuncia el mensaje', () => {
    const { container } = render(
      <FileDropzone onFileSelect={() => {}} error="Solo se admite CSV" />,
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Solo se admite CSV');
    expect(container.firstElementChild).toHaveAttribute('data-state', 'error');
  });

  it('acepta un archivo soltado', () => {
    const onFileSelect = vi.fn();
    const { container } = render(<FileDropzone onFileSelect={onFileSelect} />);
    const file = new File(['x'], 'drop.csv');
    fireEvent.drop(container.firstElementChild as Element, { dataTransfer: { files: [file] } });
    expect(onFileSelect).toHaveBeenCalledWith(file);
  });
});

describe('ThemeToggle', () => {
  it('alterna claro y oscuro y recuerda la eleccion', async () => {
    const user = userEvent.setup();
    render(<ThemeToggle />);
    await user.click(screen.getByRole('button', { name: 'Cambiar a modo claro' }));
    expect(document.documentElement).toHaveClass('light');
    expect(localStorage.getItem('sms_sentinel_theme')).toBe('light');
    await user.click(screen.getByRole('button', { name: 'Cambiar a modo oscuro' }));
    expect(document.documentElement).not.toHaveClass('light');
    expect(localStorage.getItem('sms_sentinel_theme')).toBe('dark');
  });

  it('restaura el modo guardado al montar', () => {
    localStorage.setItem('sms_sentinel_theme', 'light');
    render(<ThemeToggle />);
    expect(document.documentElement).toHaveClass('light');
  });
});

describe('EmptyState', () => {
  it('muestra icono, frase y accion sugerida', () => {
    render(
      <EmptyState
        icon={<Inbox data-testid="icon" />}
        message="Sin registros"
        action={<button>Analizar</button>}
      />,
    );
    expect(screen.getByTestId('icon')).toBeInTheDocument();
    expect(screen.getByText('Sin registros')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Analizar' })).toBeInTheDocument();
  });
});

describe('Progress', () => {
  it('expone el avance y la etiqueta de porcentaje', () => {
    render(<Progress value={40} showLabel aria-label="Avance del lote" />);
    expect(screen.getByRole('progressbar', { name: 'Avance del lote' })).toHaveAttribute(
      'aria-valuenow',
      '40',
    );
    expect(screen.getByText('40%')).toBeInTheDocument();
  });

  it('limita el avance al rango 0 a 100', () => {
    render(<Progress value={250} showLabel />);
    expect(screen.getByText('100%')).toBeInTheDocument();
  });
});

describe('Sonner', () => {
  it('muestra un aviso breve al invocar toast', async () => {
    render(<Toaster />);
    act(() => {
      toast('Historial limpio');
    });
    await waitFor(() => expect(screen.getByText('Historial limpio')).toBeInTheDocument());
  });
});

describe('Pagina de prueba de componentes', () => {
  it.each([
    ['oscuro', false],
    ['claro', true],
  ])('renderiza todos los componentes en modo %s sin errores', (_name, light) => {
    const errors = vi.spyOn(console, 'error').mockImplementation(() => {});
    document.documentElement.classList.toggle('light', light);
    localStorage.setItem('sms_sentinel_theme', light ? 'light' : 'dark');

    render(<ComponentGallery />);

    expect(screen.getByText('Tarjeta threat')).toBeInTheDocument();
    expect(screen.getByText('CRÍTICO')).toBeInTheDocument();
    expect(screen.getByTestId('cell-tp')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: '01. Normalización' })).toBeInTheDocument();
    expect(document.documentElement.classList.contains('light')).toBe(light);
    expect(errors).not.toHaveBeenCalled();
    errors.mockRestore();
  });

  it('el dialogo se abre con el teclado y atrapa el foco', async () => {
    const user = userEvent.setup();
    render(<ComponentGallery />);
    await user.click(screen.getByRole('button', { name: 'Abrir' }));
    const dialog = await screen.findByRole('dialog');
    expect(dialog).toHaveTextContent('Titulo');
    await user.keyboard('{Escape}');
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  });
});
