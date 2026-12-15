import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  stages: [
    { duration: '30s', target: 5 },
    { duration: '1m', target: 5 },
    { duration: '30s', target: 0 },
  ],
};

const TOKEN = __ENV.TOKEN || 'test-token';

export default function () {
  const headers = { Authorization: `Bearer ${TOKEN}` };
  const res = http.get('http://localhost:8000/projects', { headers });
  sleep(1);
}
