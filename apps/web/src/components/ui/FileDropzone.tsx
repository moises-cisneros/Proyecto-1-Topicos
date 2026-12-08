import * as React from 'react';
import { AlertTriangle, FileText, Upload } from 'lucide-react';
import { Card } from './card';
import { Input } from './input';
import { Label } from './label';
import { cn } from '@/lib/utils';

export interface FileDropzoneProps {
  onFileSelect: (file: File) => void;
  file?: File | null;
  error?: string | null;
  showErrorMessage?: boolean;
  accept?: string;
  label?: string;
}

/** Zona de carga con estados vacio, seleccionado y error (DESIGN.md 5.2). */
export function FileDropzone({
  onFileSelect,
  file,
  error,
  showErrorMessage = true,
  accept = '.csv',
  label = 'Archivo CSV',
}: FileDropzoneProps) {
  const id = React.useId();
  const [dragging, setDragging] = React.useState(false);

  const handleDrop = (event: React.DragEvent) => {
    event.preventDefault();
    setDragging(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) onFileSelect(dropped);
  };

  const state = error ? 'error' : file ? 'selected' : 'empty';

  return (
    <Card
      variant="subtle"
      data-state={state}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        'flex flex-col items-center gap-2 border-dashed p-6 text-center',
        error && 'border-input',
        dragging && 'border-2 border-primary',
      )}
    >
      {state === 'error' ? (
        <AlertTriangle className="h-6 w-6" aria-hidden="true" />
      ) : state === 'selected' ? (
        <FileText className="h-6 w-6" aria-hidden="true" />
      ) : (
        <Upload className="h-6 w-6" aria-hidden="true" />
      )}
      <Label htmlFor={id}>{label}</Label>
      <p className="text-sm text-muted-foreground">
        {state === 'selected' && file ? file.name : 'Arrastra un archivo o selecciónalo'}
      </p>
      {error && showErrorMessage && (
        <p role="alert" className="text-sm">
          {error}
        </p>
      )}
      <Input
        id={id}
        type="file"
        accept={accept}
        className="max-w-xs"
        onChange={(e) => {
          const selected = e.target.files?.[0];
          if (selected) onFileSelect(selected);
        }}
      />
    </Card>
  );
}
