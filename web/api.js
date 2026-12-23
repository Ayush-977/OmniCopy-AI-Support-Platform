// Same-origin client. Demo sessions never send a request to the API.
const state = {
  user: null,
  tickets: [],
  config: {},
  demo: null,
  token: "",
  period: 14,
  page: 1,
  query: "",
  status: "",
  priority: "",
  sort: "updated",
  route: "dashboard",
  tab: "overview",
  thread: null,
};

let controller = new AbortController();
function resetRequests() {
  controller.abort();
  controller = new AbortController();
}
function errorDetail(data) {
  let detail = data?.detail;
  if (Array.isArray(detail))
    return detail.map((x) => x.loc.at(-1) + " — " + x.msg).join("\n");
  return typeof detail === "string"
    ? detail
    : "The server could not complete this request.";
}
async function api(path, method = "GET", body, onEvent) {
  const signal = controller.signal;
  if (state.demo)
    return state.demo.request(path, method, body, onEvent, signal);
  const headers = {};
  if (state.token) headers.Authorization = "Bearer " + state.token;
  if (body && !(body instanceof URLSearchParams)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(path, {
      method,
      headers,
      body,
      signal,
      cache: "no-store",
    });
  } catch (e) {
    if (signal.aborted) throw e;
    throw Error("Cannot reach OmniCopy. Check the connection and try again.");
  }
  if (res.status === 401 && state.token) {
    logout();
    throw Error("Your session ended. Please sign in again.");
  }
  if (!res.ok) throw Error(errorDetail(await res.json().catch(() => null)));
  if (!onEvent) return res.json();
  return readStream(res, onEvent);
}
async function readStream(response, onEvent) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;
      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop();
      for (const block of blocks) {
        const lines = block.split(/\r?\n/);
        const type = lines
          .find((x) => x.startsWith("event:"))
          ?.slice(6)
          .trim();
        if (!type) continue;
        const data = JSON.parse(
          lines
            .filter((x) => x.startsWith("data:"))
            .map((x) => x.slice(5))
            .join("\n"),
        );
        if (type === "error") throw Error(errorDetail(data));
        if (type === "complete") return data;
        onEvent(type, data);
      }
    }
    throw Error("Stream interrupted. Refresh to check for saved results.");
  } finally {
    await reader.cancel().catch(() => {});
  }
}
