"use client";

import { type ComponentProps, type ReactElement, useId } from "react";
import { Input } from "./input";
import { Label } from "./label";

interface FieldProps extends Omit<ComponentProps<typeof Input>, "id"> {
  label: string;
  hint?: string;
  error?: string;
}

/** Etiket, açıklama ve hata mesajını ekran okuyucu için kutuya bağlar. */
export function Field({ label, hint, error, ...input }: FieldProps): ReactElement {
  const id = useId();
  const note = error ?? hint;
  return (
    <div className="grid content-start gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={note ? `${id}-not` : undefined}
        {...input}
      />
      {note && (
        <p
          id={`${id}-not`}
          className={error ? "text-destructive text-xs" : "text-muted-foreground text-xs"}
        >
          {note}
        </p>
      )}
    </div>
  );
}
