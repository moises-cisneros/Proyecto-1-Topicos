/// <reference types="vite/client" />

declare module '@resources/*.json' {
  // JSON resources have heterogeneous shapes; each consumer narrows the type.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const value: any;
  export default value;
}

declare module '@resources/*.csv?raw' {
  const content: string;
  export default content;
}

declare module '@resources/*.csv' {
  const content: string;
  export default content;
}
