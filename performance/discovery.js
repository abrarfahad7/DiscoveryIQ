import http from 'k6/http';
import {check, sleep} from 'k6';
import {Trend} from 'k6/metrics';

const origin = __ENV.BASE_URL || 'http://127.0.0.1:8080';
if (!/^http:\/\/(localhost|127\.0\.0\.1):\d+$/.test(origin)) {
  throw Error('Use a loopback development API');
}
export const options = {
  vus: Number(__ENV.VUS || 4),
  duration: __ENV.DURATION || '30s',
  thresholds: {
    checks: ['rate==1'],
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};
const routes = [
  ['feed', '/users/10001/recommendations?limit=25'],
  ['search', '/movies?title=' + (__ENV.TERM || 'a') + '&size=24'],
  ['similar', '/movies/1/similar'],
  ['detail', '/movies/1'],
];
const times = routes.map(([name]) => new Trend(name + '_ms', true));

export default function () {
  const i = (__VU + __ITER) % routes.length;
  const [name, path] = routes[i];
  const response = http.get(origin + '/api' + path, {tags:{name}, redirects:0});
  times[i].add(response.timings.duration);
  check(response, {
    'valid nonempty response': r => {
      if (r.status !== 200) return false;
      const data = r.json();
      if (name === 'detail') return data.id === 1;
      return (name === 'search' ? data.items : data).length > 0;
    },
  });
  sleep(0.1);
}
