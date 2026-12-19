// Redirect load at a fixed arrival rate. Open model: k6 keeps sending even if the service slows down,
// so queueing shows up as latency, like real users.
// Run: k6 run -e MODE=hot -e RATE=1000 -e DURATION=2m k6/redirect.js
import http from 'k6/http';
import { check } from 'k6';
import { SharedArray } from 'k6/data';
import { Rate, Counter } from 'k6/metrics';

const BASE = __ENV.BASE_URL || 'http://localhost:8080';   // the k3d entry point
const HOST = __ENV.HOST_HEADER || 'go.localhost';          // Traefik routes by hostname
const RATE = Number(__ENV.RATE || 1000);
const DURATION = __ENV.DURATION || '2m';
const WARMUP = __ENV.WARMUP || '30s';   // time at a quarter of the rate, to warm up the JVM and fill the cache
const MODE = __ENV.MODE || 'hot';   // hot = popular links (cache hits), cold = random links (cache misses)

const codes = new SharedArray('codes', () => open('../codes.txt').split('\n').filter(Boolean));
const failed = new Rate('redirect_failed');
const statuses = new Counter('redirect_status');   // how many responses of each status code, 0 means no response

// Popular links get most of the traffic: index = N^u for u in [0,1)
function hotCode() { return codes[Math.floor(Math.pow(codes.length, Math.random())) - 1]; }
function coldCode() { return codes[Math.floor(Math.random() * codes.length)]; }

export const options = {
  scenarios: {
    warmup: { executor: 'constant-arrival-rate', rate: Math.round(RATE / 4), timeUnit: '1s', duration: WARMUP,
              preAllocatedVUs: 50, maxVUs: 500, exec: 'redirect', tags: { phase: 'warmup' } },
    measure: { executor: 'constant-arrival-rate', rate: RATE, timeUnit: '1s', duration: DURATION, startTime: WARMUP,
               preAllocatedVUs: 100, maxVUs: 2000, exec: 'redirect', tags: { phase: 'measure' } },
  },
  thresholds: {
    http_req_failed: ['rate<0.001'],
    redirect_failed: ['rate<0.001'],
    'http_req_duration{phase:measure}': ['p(99)<50'],   // the goal. A failed threshold is a result, not a bug
  },
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'p(99.9)', 'max'],
};

export function redirect() {
  const code = MODE === 'cold' ? coldCode() : hotCode();
  const res = http.get(`${BASE}/${code}`, { redirects: 0, headers: { Host: HOST }, tags: { name: 'redirect' } });   // one name for every code, so k6 keeps one metric series
  statuses.add(1, { status: String(res.status) });
  failed.add(!check(res, { 'is 302': (r) => r.status === 302 }));
}
