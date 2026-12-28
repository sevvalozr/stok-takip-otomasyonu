// 5.000 açık oturum; her biri ortalama 20 saniyede bir istek gönderir (yaklaşık 250 istek/sn).
// MODE=capacity: sınır bulunana kadar saniyedeki istek artırılır.
import { check } from "k6";
import exec from "k6/execution";
import { SharedArray } from "k6/data";
import http from "k6/http";
import { Counter, Rate, Trend } from "k6/metrics";
import { sleep } from "k6";

const users = new SharedArray("users", () => JSON.parse(open("/data/users.json")));
const BASE = __ENV.BASE_URL;
const RAMP = 60;
const HOLD = 90;
const capacity = __ENV.MODE === "capacity";
const rates = [250, 500, 750, 1000, 1250, 1500];

// Isınma sonrasının ölçümleri
const latency = new Trend("steady_latency", true);
const failures = new Rate("steady_failures");
const requests = new Counter("steady_requests");

// [ağırlık, ad, yöntem, adres]
const MIX = [
  [30, "ürün listesi", "GET", () => "/products?limit=50"],
  [15, "arama", "GET", () => `/products?limit=50&q=${10 + Math.floor(Math.random() * 190)}`],
  [15, "panel", "GET", () => "/dashboard/summary"],
  [5, "en çok satanlar", "GET", () => "/dashboard/top-products"],
  [20, "bildirimler", "GET", () => "/notifications?unread=true&limit=100"],
  [7, "öneriler", "GET", () => "/recommendations"],
  [8, "stok hareketi", "POST", (user) => `/products/${pick(user.products)}/movements`],
];

export const options = {
  insecureSkipTLSVerify: true,
  discardResponseBodies: true,
  summaryTrendStats: ["med", "p(95)", "p(99)", "max"],
  scenarios: capacity
    ? {
        capacity: {
          executor: "ramping-arrival-rate",
          startRate: rates[0],
          timeUnit: "1s",
          preAllocatedVUs: 800,
          stages: rates.flatMap((target) => [
            { target, duration: "1s" },
            { target, duration: "14s" },
          ]),
        },
      }
    : {
        users: {
          executor: "ramping-vus",
          stages: [
            { target: 5000, duration: `${RAMP}s` },
            { target: 5000, duration: `${HOLD}s` },
          ],
          gracefulRampDown: "0s",
          gracefulStop: "5s",
        },
      },
  thresholds: capacity
    ? Object.fromEntries(rates.map((rate) => [`steady_latency{rate:${rate}}`, ["p(95)>=0"]]))
    : {
        steady_latency: ["p(95)<200"],
        steady_failures: ["rate<0.01"],
        ...Object.fromEntries(MIX.map(([, name]) => [`steady_latency{name:${name}}`, ["p(95)>=0"]])),
      },
};

function pick(items) {
  return items[Math.floor(Math.random() * items.length)];
}

function choose() {
  let point = Math.random() * MIX.reduce((sum, [weight]) => sum + weight, 0);
  return MIX.find(([weight]) => (point -= weight) < 0) ?? MIX[0];
}

export default function () {
  const user = capacity ? pick(users) : users[(exec.vu.idInTest - 1) % users.length];
  // Kullanıcılar aynı anda başlamasın
  if (!capacity && exec.vu.iterationInScenario === 0) sleep(Math.random() * 20);
  const [, name, method, path] = choose();
  const body = method === "POST" ? JSON.stringify({ movement_type: "GİRİŞ", quantity: 1 }) : null;
  const response = http.request(method, BASE + path(user), body, {
    headers: { Authorization: `Bearer ${user.token}`, "Content-Type": "application/json" },
    tags: { name },
    timeout: "10s",
  });
  const ok = check(response, { başarılı: (r) => r.status === 200 || r.status === 201 });
  const elapsed = exec.instance.currentTestRunDuration / 1000;
  if (capacity || elapsed > RAMP + 5) {
    const step = Math.min(rates.length - 1, Math.floor(elapsed / 15));
    const tags = capacity ? { rate: String(rates[step]) } : { name };
    latency.add(response.timings.duration, tags);
    failures.add(!ok, tags);
    requests.add(1, tags);
  }
  if (!capacity) sleep(10 + Math.random() * 20);
}
