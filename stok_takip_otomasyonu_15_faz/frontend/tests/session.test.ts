import { afterEach, beforeEach, expect, test, vi } from "vitest";

type Handler = (url: string, token: string | null) => Response | Promise<Response>;
const json = (status: number, body: unknown): Response => Response.json(body, { status });
let calls: string[];

/** Modül durumu testler arasında paylaşılmaz. */
async function load(handler: Handler) {
  vi.resetModules();
  calls = [];
  vi.stubGlobal("fetch", async (input: Request | string) => {
    const url = new URL(typeof input === "string" ? input : input.url).pathname;
    const token = typeof input === "string" ? null : input.headers.get("Authorization");
    calls.push(url);
    return await handler(url, token);
  });
  const session = await import("@/lib/api/session");
  const client = await import("@/lib/api/client");
  const me = () => client.unwrap(client.api.GET("/auth/me"));
  return { ...session, ...client, me };
}

const refreshes = (): number => calls.filter((url) => url === "/auth/refresh").length;

beforeEach(() => vi.stubGlobal("BroadcastChannel", undefined));
afterEach(() => vi.unstubAllGlobals());

test("süresi dolan anahtar bir kez yenilenir ve istekler yinelenir", async () => {
  const app = await load((url, token) => {
    if (url === "/auth/refresh") return json(200, { access_token: "yeni" });
    return token === "Bearer yeni" ? json(200, { email: "a" }) : json(401, { detail: "bitti" });
  });
  app.signIn("eski");
  const results = await Promise.all(Array.from({ length: 10 }, () => app.me()));
  expect(results).toHaveLength(10);
  expect(refreshes()).toBe(1);
  expect(app.getAccessToken()).toBe("yeni");
});

test("yenilenemeyen oturum kapanır", async () => {
  const app = await load(() => json(401, { detail: "Oturum geçersiz." }));
  app.signIn("eski");
  await expect(app.me()).rejects.toMatchObject({ status: 401 });
  expect(app.getStatus()).toBe("signed-out");
  expect(refreshes()).toBe(1);
});

test("yenilenen anahtar da reddedilirse döngüye girilmez", async () => {
  const app = await load((url) =>
    url === "/auth/refresh" ? json(200, { access_token: "yeni" }) : json(401, { detail: "x" }),
  );
  app.signIn("eski");
  await expect(app.me()).rejects.toMatchObject({ status: 401 });
  expect(calls).toEqual(["/auth/me", "/auth/refresh", "/auth/me"]);
});

test("bağlantı kopması oturumu kapatmaz", async () => {
  const app = await load(() => Promise.reject(new TypeError("Failed to fetch")));
  await expect(app.refreshSession()).rejects.toMatchObject({ status: 0 });
  expect(app.getStatus()).toBe("unknown");
});

test("yinelenen istek gövdesini korur", async () => {
  const bodies: string[] = [];
  const app = await load(() => json(200, {}));
  vi.stubGlobal("fetch", async (input: Request | string) => {
    if (typeof input === "string") return json(200, { access_token: "yeni" });
    bodies.push(await input.text());
    return bodies.length === 1 ? json(401, {}) : json(201, {});
  });
  app.signIn("eski");
  await app.unwrap(app.api.POST("/products", { body: { sku: "A", name: "B" } as never }));
  expect(bodies).toEqual(['{"sku":"A","name":"B"}', '{"sku":"A","name":"B"}']);
});

test("doğrulama hatası alan adlarını taşır", async () => {
  const app = await load(() =>
    json(422, { detail: [{ loc: ["body", "sku"], msg: "English", type: "x" }] }),
  );
  app.signIn("t");
  await expect(app.me()).rejects.toMatchObject({ fields: ["sku"], message: /geçersiz/ });
});
