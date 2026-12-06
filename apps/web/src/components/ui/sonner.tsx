import { Toaster as Sonner, toast } from 'sonner';

type ToasterProps = React.ComponentProps<typeof Sonner>;

/** Aviso breve abajo a la derecha; dura 4 s y se puede cerrar (DESIGN.md 4). */
const Toaster = ({ ...props }: ToasterProps) => (
  <Sonner
    position="bottom-right"
    duration={4000}
    closeButton
    toastOptions={{
      classNames: {
        toast: 'border border-input bg-card text-card-foreground rounded-lg',
        description: 'text-muted-foreground',
        actionButton: 'bg-primary text-primary-foreground',
        cancelButton: 'bg-subtle text-foreground',
      },
    }}
    {...props}
  />
);

export { Toaster, toast };
