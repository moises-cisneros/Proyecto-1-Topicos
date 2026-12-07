import { Card } from './card';
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from './table';

export interface ConfusionMatrixProps {
  /** Verdaderos negativos (legitimo predicho legitimo). */
  tn: number;
  /** Falsos positivos (legitimo predicho spam). */
  fp: number;
  /** Falsos negativos (spam predicho legitimo). */
  fn: number;
  /** Verdaderos positivos (spam predicho spam). */
  tp: number;
}

/** Cuadricula de 2 x 2 con valores y etiquetas de cada cuadrante (DESIGN.md 5.2). */
export function ConfusionMatrix({ tn, fp, fn, tp }: ConfusionMatrixProps) {
  return (
    <Card className="p-4">
      <Table>
        <TableCaption>Matriz de confusión: filas reales, columnas predichas</TableCaption>
        <TableHeader>
          <TableRow>
            <TableHead scope="col">Real \ Predicho</TableHead>
            <TableHead scope="col">Legítimo</TableHead>
            <TableHead scope="col">Spam</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          <TableRow>
            <TableHead scope="row">Legítimo</TableHead>
            <TableCell data-testid="cell-tn" className="font-mono">
              {tn}
              <span className="ml-2 text-xs text-muted-foreground">Verdadero negativo</span>
            </TableCell>
            <TableCell data-testid="cell-fp" className="font-mono">
              {fp}
              <span className="ml-2 text-xs text-muted-foreground">Falso positivo</span>
            </TableCell>
          </TableRow>
          <TableRow>
            <TableHead scope="row">Spam</TableHead>
            <TableCell data-testid="cell-fn" className="font-mono">
              {fn}
              <span className="ml-2 text-xs text-muted-foreground">Falso negativo</span>
            </TableCell>
            <TableCell data-testid="cell-tp" className="font-mono">
              {tp}
              <span className="ml-2 text-xs text-muted-foreground">Verdadero positivo</span>
            </TableCell>
          </TableRow>
        </TableBody>
      </Table>
    </Card>
  );
}
