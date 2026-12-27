"use client";

import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleAlert, CircleCheck, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { type ReactElement, useEffect } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { api, unwrap } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import { formatMoment } from "@/lib/dates";
import {
  type Notification,
  notificationsKey,
  notificationsQuery,
  toView,
  unreadQuery,
} from "@/lib/notifications";
import { canEditStock, useMe } from "@/lib/use-session";

function Icon({ item }: { item: Notification }): ReactElement {
  if (item.type === "forecast_completed") {
    return <CircleCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />;
  }
  const Alert = item.is_urgent ? CircleAlert : TriangleAlert;
  return <Alert aria-hidden className="mt-0.5 size-4 shrink-0 text-destructive" />;
}

interface RowProps {
  item: Notification;
  onOpen: () => void;
}

function Row({ item, onOpen }: RowProps): ReactElement {
  const { title, detail, href } = toView(item);
  const unread = item.read_at === null;
  return (
    <li>
      <Link
        href={href}
        onClick={onOpen}
        data-unread={unread}
        className="flex min-h-14 gap-3 border-b px-4 py-3 text-sm hover:bg-muted focus-visible:bg-muted data-[unread=true]:bg-primary/8"
      >
        <Icon item={item} />
        <span className="min-w-0 flex-1">
          <span className={unread ? "block font-medium" : "block"}>
            {unread && <span className="sr-only">Okunmamış: </span>}
            {title}
          </span>
          <span className="block text-muted-foreground text-xs">{detail}</span>
          <time dateTime={item.created_at} className="block text-muted-foreground text-xs">
            {formatMoment(item.created_at)}
          </time>
        </span>
      </Link>
    </li>
  );
}

export function NotificationDrawer({ onClose }: { onClose: () => void }): ReactElement {
  const client = useQueryClient();
  const { data: me } = useMe();
  const { data: unread } = useQuery(unreadQuery);
  const query = useInfiniteQuery(notificationsQuery);
  const items = query.data?.pages.flatMap((page) => page.items);
  const refresh = () => client.invalidateQueries({ queryKey: notificationsKey });

  // Pencere açıkken gelen bildirim listeye de eklenir
  const latest = unread?.items[0]?.id;
  useEffect(() => {
    if (latest) void client.invalidateQueries({ queryKey: notificationsQuery.queryKey });
  }, [client, latest]);

  const read = useMutation({
    mutationFn: (id: string) =>
      unwrap(
        api.POST("/notifications/{notification_id}/read", {
          params: { path: { notification_id: id } },
        }),
      ),
    onSuccess: refresh,
  });
  const readAll = useMutation({
    mutationFn: (until: string) => unwrap(api.POST("/notifications/read-all", { body: { until } })),
    onSuccess: refresh,
    onError: (error) => toast.error(errorMessage(error)),
  });

  const editable = canEditStock(me);
  const newest = items?.[0];
  return (
    <Sheet open onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="w-full gap-0 sm:max-w-sm">
        <SheetHeader className="border-b">
          <SheetTitle>Bildirimler</SheetTitle>
          <SheetDescription>Bir kişi okuyunca firmadaki herkes için okunmuş olur.</SheetDescription>
          {editable && newest && unread && unread.items.length > 0 && (
            <Button
              variant="outline"
              className="mt-2 justify-self-start"
              disabled={readAll.isPending}
              onClick={() => readAll.mutate(newest.created_at)}
            >
              Tümünü okundu işaretle
            </Button>
          )}
        </SheetHeader>
        <div className="relative min-h-0 flex-1 overflow-y-auto">
          {!items && (
            <p role={query.error ? "alert" : "status"} className="p-4 text-sm">
              {query.error ? errorMessage(query.error) : "Yükleniyor…"}
            </p>
          )}
          {items?.length === 0 && (
            <p className="p-4 text-muted-foreground text-sm">Henüz bildirim yok.</p>
          )}
          <ul aria-label="Bildirim listesi">
            {items?.map((item) => (
              <Row
                key={item.id}
                item={item}
                onOpen={() => {
                  if (editable && item.read_at === null) read.mutate(item.id);
                  onClose();
                }}
              />
            ))}
          </ul>
          {query.hasNextPage && (
            <div className="p-4 text-center">
              <Button
                variant="outline"
                disabled={query.isFetchingNextPage}
                onClick={() => void query.fetchNextPage()}
              >
                Daha eski bildirimler
              </Button>
            </div>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}
