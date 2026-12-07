import { Inbox } from 'lucide-react';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import { ConfusionMatrix } from '@/components/ui/ConfusionMatrix';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { EmptyState } from '@/components/ui/EmptyState';
import { FileDropzone } from '@/components/ui/FileDropzone';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { MetricTile } from '@/components/ui/MetricTile';
import { ProbabilityBar } from '@/components/ui/ProbabilityBar';
import { Progress } from '@/components/ui/progress';
import { RiskBadge } from '@/components/ui/RiskBadge';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { Skeleton } from '@/components/ui/skeleton';
import { Toaster } from '@/components/ui/sonner';
import { StepTabs } from '@/components/ui/StepTabs';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Textarea } from '@/components/ui/textarea';
import { ThemeToggle } from '@/components/ui/ThemeToggle';
import { TokenChip } from '@/components/ui/TokenChip';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

/** Pagina de prueba: renderiza todos los componentes del sistema de diseno. */
export function ComponentGallery() {
  return (
    <TooltipProvider>
      <main>
        <ThemeToggle />
        <Toaster />
        <section aria-label="Base">
          {(['primary', 'secondary', 'outline', 'ghost', 'danger'] as const).map((variant) => (
            <Button key={variant} variant={variant}>
              {variant}
            </Button>
          ))}
          <Button variant="icon" aria-label="Icono">
            <Inbox />
          </Button>
          {(['default', 'subtle', 'threat', 'safe'] as const).map((variant) => (
            <Card key={variant} variant={variant}>
              <CardHeader>
                <CardTitle>Tarjeta {variant}</CardTitle>
              </CardHeader>
              <CardContent>Contenido</CardContent>
            </Card>
          ))}
          {(['neutral', 'info', 'threat', 'safe', 'outline'] as const).map((variant) => (
            <Badge key={variant} variant={variant}>
              {variant}
            </Badge>
          ))}
          <Label htmlFor="g-textarea">Mensaje</Label>
          <Textarea id="g-textarea" />
          <Textarea aria-label="Con error" invalid />
          <Input aria-label="Texto" />
          <Tabs defaultValue="a">
            <TabsList>
              <TabsTrigger value="a">A</TabsTrigger>
              <TabsTrigger value="b">B</TabsTrigger>
            </TabsList>
            <TabsContent value="a">Contenido A</TabsContent>
            <TabsContent value="b">Contenido B</TabsContent>
          </Tabs>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Fecha</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell>hoy</TableCell>
              </TableRow>
            </TableBody>
          </Table>
          <Alert>
            <AlertTitle>Aviso</AlertTitle>
            <AlertDescription>Servicio no disponible</AlertDescription>
          </Alert>
          <Alert variant="threat">
            <AlertDescription>Amenaza</AlertDescription>
          </Alert>
          <Dialog>
            <DialogTrigger asChild>
              <Button>Abrir</Button>
            </DialogTrigger>
            <DialogContent size="sm">
              <DialogTitle>Titulo</DialogTitle>
              <DialogDescription>Descripcion</DialogDescription>
            </DialogContent>
          </Dialog>
          <Collapsible>
            <CollapsibleTrigger>Argumentos</CollapsibleTrigger>
            <CollapsibleContent>{'{}'}</CollapsibleContent>
          </Collapsible>
          <Tooltip>
            <TooltipTrigger>Info</TooltipTrigger>
            <TooltipContent>Texto corto</TooltipContent>
          </Tooltip>
          <ScrollArea className="h-20">Lista larga</ScrollArea>
          <Separator />
          <Separator orientation="vertical" />
          <Progress value={40} showLabel />
          <Skeleton className="h-4 w-20" />
        </section>
        <section aria-label="Propios">
          <ProbabilityBar value={0.87} threshold={0.5} />
          <RiskBadge level="BAJO" />
          <RiskBadge level="MEDIO" />
          <RiskBadge level="CRÍTICO" />
          <TokenChip token="TOKEN_URL" />
          <MetricTile label="Exactitud" value="97.8%" note="Conjunto de prueba" />
          <ConfusionMatrix tn={900} fp={10} fn={20} tp={100} />
          <StepTabs steps={[{ id: 'norm', label: 'Normalización', content: 'texto' }]} />
          <FileDropzone onFileSelect={() => {}} />
          <EmptyState icon={<Inbox />} message="Sin registros" />
        </section>
      </main>
    </TooltipProvider>
  );
}
