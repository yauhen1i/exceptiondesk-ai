import http from "k6/http";
import { check, sleep } from "k6";

const baseUrl = __ENV.BASE_URL || "http://127.0.0.1:8000";

export const options = {
  scenarios: {
    read_path_budget: {
      executor: "constant-vus",
      vus: 5,
      duration: "10s",
      gracefulStop: "2s",
    },
  },
  thresholds: {
    checks: ["rate>0.99"],
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<250"],
    "http_req_duration{name:case-queue}": ["p(95)<250"],
    "http_req_duration{name:operations}": ["p(95)<250"],
  },
};

export default function () {
  const responses = http.batch([
    ["GET", `${baseUrl}/health`, null, { tags: { name: "health" } }],
    ["GET", `${baseUrl}/api/cases`, null, { tags: { name: "case-queue" } }],
    ["GET", `${baseUrl}/api/operations`, null, { tags: { name: "operations" } }],
  ]);

  check(responses[0], { "health is ready": (response) => response.status === 200 });
  check(responses[1], {
    "case queue returns six records": (response) =>
      response.status === 200 && response.json().length === 6,
  });
  check(responses[2], {
    "operations summary is available": (response) =>
      response.status === 200 && response.json("total_cases") === 6,
  });

  sleep(0.5);
}
