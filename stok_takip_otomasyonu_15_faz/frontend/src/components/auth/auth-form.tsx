"use client";

import { useMutation } from "@tanstack/react-query";
import type { ReactElement, ReactNode, SubmitEvent } from "react";
import { Button } from "@/components/ui/button";
import { ApiError, errorMessage } from "@/lib/api/errors";

interface AuthFormProps {
  submitLabel: string;
  onSubmit: (data: FormData) => Promise<void>;
  children: (invalid: (field: string) => string | undefined) => ReactNode;
}

/** Boş ve kısa alanları tarayıcı, kalanını sunucu denetler. */
export function AuthForm({ submitLabel, onSubmit, children }: AuthFormProps): ReactElement {
  const { mutate, isPending, error } = useMutation({ mutationFn: onSubmit });
  const fields = error instanceof ApiError ? error.fields : [];

  function submit(event: SubmitEvent<HTMLFormElement>): void {
    event.preventDefault();
    mutate(new FormData(event.currentTarget));
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      {children((field) => (fields.includes(field) ? "Bu alan geçersiz" : undefined))}
      {error && (
        <p role="alert" className="rounded-lg bg-destructive/10 px-3 py-2 text-destructive text-sm">
          {errorMessage(error)}
        </p>
      )}
      <Button type="submit" size="lg" disabled={isPending}>
        {isPending ? "Bekleyin…" : submitLabel}
      </Button>
    </form>
  );
}

export function text(data: FormData, name: string): string {
  const value = data.get(name);
  return typeof value === "string" ? value : "";
}
