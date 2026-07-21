import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';

const api = __ENV.API_BASE_URL || 'http://localhost:8000';
const token = __ENV.OPEN_CIVIC_TOKEN || 'dev-admin';
const workspace = __ENV.WORKSPACE_ID || '';
const source = __ENV.SOURCE_ID || '';
const auth = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

const functionalFailures = new Rate('functional_failures');
const searchDuration = new Trend('search_duration', true);
const answerDuration = new Trend('answer_duration', true);
const ingestionSubmitted = new Counter('ingestion_submitted');

export const options = {
  scenarios: {
    health: { executor: 'constant-vus', vus: Number(__ENV.HEALTH_VUS || 2), duration: __ENV.DURATION || '45s', exec: 'health' },
    search: { executor: 'constant-arrival-rate', rate: Number(__ENV.SEARCH_RPS || 2), timeUnit: '1s', duration: __ENV.DURATION || '45s', preAllocatedVUs: 4, maxVUs: 20, exec: 'search', startTime: '3s' },
    questions: { executor: 'constant-arrival-rate', rate: Number(__ENV.QUESTION_RPS || 1), timeUnit: '1s', duration: __ENV.DURATION || '45s', preAllocatedVUs: 2, maxVUs: 10, exec: 'question', startTime: '5s' },
    ingestion_submit: { executor: 'shared-iterations', vus: 1, iterations: source && workspace ? 1 : 0, maxDuration: '30s', exec: 'submitIngestion', startTime: '2s' },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<1500'],
    search_duration: ['p(95)<1200'],
    answer_duration: ['p(95)<5000'],
    functional_failures: ['rate<0.01'],
  },
};

function checked(response, name, accepted = [200]) {
  const ok = check(response, { [`${name} accepted`]: (r) => accepted.includes(r.status) });
  functionalFailures.add(!ok);
  return ok;
}

export function health() {
  checked(http.get(`${api}/api/v1/health`), 'health');
  checked(http.get(`${api}/api/v1/ready`), 'ready');
  sleep(0.5);
}

export function search() {
  if (!workspace) return health();
  const response = http.post(`${api}/api/v1/workspaces/${workspace}/search`, JSON.stringify({ query: 'water availability', limit: 10 }), { headers: auth });
  searchDuration.add(response.timings.duration);
  checked(response, 'search');
}

export function question() {
  if (!workspace) return health();
  const response = http.post(`${api}/api/v1/workspaces/${workspace}/questions`, JSON.stringify({ question: 'What evidence is available about water availability?', max_evidence: 8 }), { headers: auth });
  answerDuration.add(response.timings.duration);
  checked(response, 'question', [200, 422]);
}

export function submitIngestion() {
  if (!workspace || !source) return;
  const body = { external_dataset_id: __ENV.EXTERNAL_DATASET_ID || 'performance-fixture', idempotency_key: `k6-${__ENV.RELEASE_ID || 'local'}`, options: {} };
  const response = http.post(`${api}/api/v1/workspaces/${workspace}/sources/${source}/ingestions`, JSON.stringify(body), { headers: auth });
  if (checked(response, 'ingestion submission', [200, 201, 202])) ingestionSubmitted.add(1);
}
