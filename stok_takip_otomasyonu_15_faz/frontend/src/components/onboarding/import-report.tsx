import type { ReactElement } from "react";
import type { ImportReport as Report } from "@/lib/imports";

const VISIBLE = 50;
const numbers = new Intl.NumberFormat("tr-TR");

interface IssuesProps {
  title: string;
  issues: Report["errors"];
  count: number;
}

function Issues({ title, issues, count }: IssuesProps): ReactElement | null {
  if (count === 0) return null;
  const shown = issues.slice(0, VISIBLE);
  return (
    <details open className="rounded-lg border">
      <summary className="min-h-11 cursor-pointer px-3 py-2.5 font-medium text-sm">
        {title} ({numbers.format(count)})
      </summary>
      <ul aria-label={title} className="max-h-60 overflow-y-auto border-t text-sm">
        {shown.map((issue) => (
          <li
            key={`${issue.line}-${issue.column}-${issue.message}`}
            className="border-b px-3 py-1.5 last:border-0"
          >
            <span className="font-medium">Satır {issue.line}</span>
            {issue.column && ` · ${issue.column}`}: {issue.message}
          </li>
        ))}
      </ul>
      {count > shown.length && (
        <p className="border-t px-3 py-2 text-muted-foreground text-xs">
          İlk {shown.length} kayıt gösteriliyor.
        </p>
      )}
    </details>
  );
}

export function ImportReport({ report }: { report: Report }): ReactElement {
  const counts: readonly (readonly [string, number])[] = [
    ["Eklenecek", report.created_count],
    ["Güncellenecek", report.updated_count],
    ["Değişmeyen", report.unchanged_count],
    ["Hatalı", report.error_count],
  ];
  return (
    <div className="grid gap-3">
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {counts.map(([label, value]) => (
          <div key={label} className="rounded-lg border px-3 py-2">
            <dt className="text-muted-foreground text-xs">{label}</dt>
            <dd className="font-semibold text-lg tabular-nums">{numbers.format(value)}</dd>
          </div>
        ))}
      </dl>
      <Issues title="Hatalı satırlar" issues={report.errors} count={report.error_count} />
      <Issues title="Uyarılar" issues={report.warnings} count={report.warning_count} />
    </div>
  );
}
