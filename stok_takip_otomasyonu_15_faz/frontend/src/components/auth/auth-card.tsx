import type { ReactElement, ReactNode } from "react";

interface AuthCardProps {
  title: string;
  description: string;
  children: ReactNode;
  footer?: ReactNode;
}

export function AuthCard({ title, description, children, footer }: AuthCardProps): ReactElement {
  return (
    <main className="grid min-h-dvh place-items-center bg-sidebar px-4 py-10">
      <div className="w-full max-w-sm">
        <p className="mb-6 font-semibold text-primary">Stok Takip</p>
        <h1 className="font-semibold text-2xl tracking-tight">{title}</h1>
        <p className="mt-1 mb-6 text-muted-foreground text-sm">{description}</p>
        {children}
        {footer && <div className="mt-6 text-sm">{footer}</div>}
      </div>
    </main>
  );
}
